"""
PubMed Scraper - Extracts article metadata via NCBI E-utilities API.
"""
import re
import time
import requests
import xml.etree.ElementTree as ET
from typing import Dict, Any, Optional
from urllib.parse import quote

from scraper.base_scraper import BaseScraper


class PubMedScraper(BaseScraper):
    """Scraper for PubMed articles using NCBI E-utilities API."""
    
    BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    
    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def _extract_pmid(self, url: str) -> Optional[str]:
        """Extract PubMed ID from URL."""
        patterns = [
            r'pubmed\.ncbi\.nlm\.nih\.gov\/(\d+)',
            r'ncbi\.nlm\.nih\.gov\/pubmed\/(\d+)',
            r'pubmed\/(\d+)',
            r'PMID[:\s]*(\d+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url, re.IGNORECASE)
            if match:
                return match.group(1)
        return None
    
    def _fetch_article(self, pmid: str) -> Dict[str, Any]:
        """Fetch article details using E-utilities API."""
        # Use efetch to get full article details in XML
        efetch_url = f"{self.BASE_URL}/efetch.fcgi"
        params = {
            "db": "pubmed",
            "id": pmid,
            "retmode": "xml",
        }
        
        response = self.session.get(efetch_url, params=params, timeout=15)
        response.raise_for_status()
        
        root = ET.fromstring(response.content)
        
        # Namespace handling
        ns = {'': root.tag.split('}')[0].strip('{') if '}' in root.tag else ''}
        
        article_data = {
            "title": "",
            "authors": [],
            "journal": "",
            "abstract": "",
            "publication_year": "",
            "doi": "",
            "mesh_terms": [],
            "citation_count": 0,
        }
        
        # Find PubmedArticle
        for article in root.iter('PubmedArticle'):
            # Extract title
            title_elem = article.find('.//ArticleTitle')
            if title_elem is not None and title_elem.text:
                article_data["title"] = title_elem.text
            
            # Extract authors
            author_list = article.find('.//AuthorList')
            if author_list is not None:
                for author in author_list.findall('Author'):
                    lastname = author.find('LastName')
                    forename = author.find('ForeName')
                    
                    name_parts = []
                    if lastname is not None and lastname.text:
                        name_parts.append(lastname.text)
                    if forename is not None and forename.text:
                        name_parts.append(forename.text)
                    
                    if name_parts:
                        article_data["authors"].append(' '.join(name_parts))
            
            # Extract journal
            journal_elem = article.find('.//Journal/Title')
            if journal_elem is not None and journal_elem.text:
                article_data["journal"] = journal_elem.text
            
            # Extract abstract
            abstract_elem = article.find('.//Abstract/AbstractText')
            if abstract_elem is not None and abstract_elem.text:
                article_data["abstract"] = abstract_elem.text
            else:
                # Try multiple abstract sections
                abstract_texts = []
                for abst in article.findall('.//Abstract/AbstractText'):
                    if abst.text:
                        label = abst.get('Label', '')
                        if label:
                            abstract_texts.append(f"{label}: {abst.text}")
                        else:
                            abstract_texts.append(abst.text)
                article_data["abstract"] = ' '.join(abstract_texts)
            
            # Extract publication year
            year_elem = article.find('.//JournalIssue/PubDate/Year')
            if year_elem is not None and year_elem.text:
                article_data["publication_year"] = year_elem.text
            else:
                # Try MedlineDate
                medline_date = article.find('.//JournalIssue/PubDate/MedlineDate')
                if medline_date is not None and medline_date.text:
                    year_match = re.search(r'(\d{4})', medline_date.text)
                    if year_match:
                        article_data["publication_year"] = year_match.group(1)
            
            # Extract DOI
            for id_elem in article.findall('.//ArticleIdList/ArticleId'):
                if id_elem.get('IdType') == 'doi' and id_elem.text:
                    article_data["doi"] = id_elem.text
                    break
            
            # Extract MeSH terms
            mesh_list = article.find('.//MeshHeadingList')
            if mesh_list is not None:
                for mesh in mesh_list.findall('MeshHeading'):
                    desc = mesh.find('DescriptorName')
                    if desc is not None and desc.text:
                        article_data["mesh_terms"].append(desc.text)
            
            break  # Only process first article
        
        return article_data
    
    def _fetch_citation_count(self, pmid: str) -> int:
        """Fetch citation count using elink."""
        try:
            elink_url = f"{self.BASE_URL}/elink.fcgi"
            params = {
                "dbfrom": "pubmed",
                "id": pmid,
                "cmd": "neighbor",
            }
            
            response = self.session.get(elink_url, params=params, timeout=15)
            root = ET.fromstring(response.content)
            
            # Count links
            link_count = 0
            for linkset in root.findall('LinkSet'):
                for linksetdb in linkset.findall('LinkSetDb'):
                    dbto = linksetdb.find('DbTo')
                    if dbto is not None and dbto.text == 'pubmed':
                        link_count = len(linksetdb.findall('Link'))
                        break
            
            return link_count
        except Exception:
            return 0
    
    def scrape(self, url: str) -> Dict[str, Any]:
        """Scrape a PubMed article and return structured data."""
        record = self._create_base_record(url, "pubmed")
        
        pmid = self._extract_pmid(url)
        if not pmid:
            record["extraction_error"] = "Could not extract PMID from URL"
            return record
        
        try:
            # Fetch article details
            article_data = self._fetch_article(pmid)
            
            # Fetch citation count
            citation_count = self._fetch_citation_count(pmid)
            article_data["citation_count"] = citation_count
            
            # Set record fields
            record["author"] = article_data["authors"][0] if article_data["authors"] else ""
            record["all_authors"] = article_data["authors"]
            record["published_date"] = article_data["publication_year"] + "-01-01" if article_data["publication_year"] else ""
            record["journal"] = article_data["journal"]
            record["doi"] = article_data["doi"]
            record["pmid"] = pmid
            
            # Build content from abstract
            content_parts = []
            if article_data["title"]:
                content_parts.append(f"Title: {article_data['title']}")
            if article_data["abstract"]:
                content_parts.append(f"Abstract: {article_data['abstract']}")
            if article_data["mesh_terms"]:
                content_parts.append(f"Keywords: {', '.join(article_data['mesh_terms'])}")
            
            full_content = '\n\n'.join(content_parts)
            
            # PubMed is medical content - check for disclaimer-like elements
            record["medical_disclaimer_presence"] = self._check_medical_disclaimer(article_data)
            
            # Set language (PubMed defaults to English)
            record["language"] = "en"
            record["region"] = "US/Global"
            
            # Store citation count for trust scoring
            record["citation_count"] = citation_count
            
            # Enrich metadata
            record = self._enrich_metadata(record, full_content, article_data.get("title"))
            
            # Add structured metadata to first chunk
            if record["content_chunks"]:
                header = f"Journal: {article_data['journal']} | Year: {article_data['publication_year']} | Citations: {citation_count}"
                record["content_chunks"].insert(0, header)
            
            # Add MeSH terms to topic tags if not already present
            mesh_terms = [t.lower() for t in article_data["mesh_terms"]]
            existing_tags = [t.lower() for t in record["topic_tags"]]
            for term in mesh_terms:
                if term not in existing_tags and len(record["topic_tags"]) < 12:
                    record["topic_tags"].append(term)
            
        except Exception as e:
            record["extraction_error"] = str(e)
        
        return record
    
    def _check_medical_disclaimer(self, article_data: Dict) -> bool:
        """Check if article has medical disclaimer elements."""
        abstract = article_data.get("abstract", "").lower()
        title = article_data.get("title", "").lower()
        
        # PubMed articles are peer-reviewed, which serves as implicit disclaimer
        # Check for explicit disclaimers in abstract
        disclaimer_keywords = [
            "disclaimer", "not intended", "consult", "physician", "doctor",
            "medical advice", "healthcare provider", "professional advice",
            "not a substitute", "clinical trial", "peer-reviewed"
        ]
        
        text = abstract + " " + title
        return any(kw in text for kw in disclaimer_keywords) or bool(article_data.get("journal"))
