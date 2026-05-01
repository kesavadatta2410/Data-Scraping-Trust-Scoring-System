"""
Blog Scraper - Extracts articles from blog posts.
Uses newspaper3k as primary, BeautifulSoup as fallback.
"""
import re
import requests
from bs4 import BeautifulSoup
from typing import Dict, Any, Optional
from urllib.parse import urlparse

from scraper.base_scraper import BaseScraper


class BlogScraper(BaseScraper):
    """Scraper for blog posts and articles."""
    
    # Domain authority mapping for popular blog platforms
    DOMAIN_AUTHORITY = {
        "medium.com": 0.95,
        "substack.com": 0.85,
        "dev.to": 0.80,
        "towardsdatascience.com": 0.90,
        "github.io": 0.75,
        "wordpress.com": 0.70,
        "blogspot.com": 0.65,
        "linkedin.com": 0.90,
        "venturebeat.com": 0.85,
        "techcrunch.com": 0.90,
        "wired.com": 0.90,
        "theverge.com": 0.85,
        "hackernoon.com": 0.75,
        "arxiv.org": 0.95,
        "nature.com": 0.95,
        "blog.google": 0.95,
        "openai.com": 0.90,
        "anthropic.com": 0.90,
    }
    
    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })
    
    def _get_domain_authority(self, url: str) -> float:
        """Estimate domain authority based on known domains."""
        domain = urlparse(url).netloc.lower()
        # Strip www.
        if domain.startswith('www.'):
            domain = domain[4:]
        
        for known_domain, authority in self.DOMAIN_AUTHORITY.items():
            if known_domain in domain:
                return authority
        
        # Default for unknown domains
        return 0.50
    
    def scrape(self, url: str) -> Dict[str, Any]:
        """Scrape a blog post and return structured data."""
        record = self._create_base_record(url, "blog")
        
        try:
            # Try newspaper3k first (best for article extraction)
            article_data = self._scrape_with_newspaper(url)
            
            if article_data.get("content") and len(article_data["content"]) > 500:
                record.update(article_data)
            else:
                # Fallback to BeautifulSoup
                bs_data = self._scrape_with_bs4(url)
                if bs_data.get("content") and len(bs_data["content"]) > 200:
                    record.update(bs_data)
                else:
                    record.update(article_data)  # Use whatever we got
            
        except Exception as e:
            record["extraction_error"] = str(e)
            # Try direct fallback
            try:
                bs_data = self._scrape_with_bs4(url)
                record.update(bs_data)
            except Exception:
                pass
        
        # Clean author field
        if record.get("author"):
            record["author"] = self._clean_author(record["author"])
        
        # Standardize date
        if record.get("published_date"):
            record["published_date"] = self._standardize_date(record["published_date"])
        
        # Calculate domain authority
        record["domain_authority"] = self._get_domain_authority(url)
        
        # Enrich with auto-detection
        content = record.get("content", "")
        title = record.get("title", "")
        record = self._enrich_metadata(record, content, title)
        
        # Clean up intermediate fields
        record.pop("content", None)
        record.pop("title", None)
        
        return record
    
    def _scrape_with_newspaper(self, url: str) -> Dict[str, Any]:
        """Scrape using newspaper3k library."""
        from newspaper import Article
        
        article = Article(url)
        article.download()
        article.parse()
        article.nlp()
        
        return {
            "title": article.title or "",
            "author": article.authors[0] if article.authors else "",
            "published_date": article.publish_date.isoformat() if article.publish_date else "",
            "content": article.text or "",
            "summary": article.summary or "",
            "keywords": article.keywords or [],
        }
    
    def _scrape_with_bs4(self, url: str) -> Dict[str, Any]:
        """Fallback scraping using BeautifulSoup."""
        response = self.session.get(url, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'lxml')
        
        # Extract title
        title = ""
        title_tag = soup.find('title')
        if title_tag:
            title = title_tag.get_text(strip=True)
        
        # Try to find author
        author = ""
        author_selectors = [
            'meta[name="author"]',
            'meta[property="article:author"]',
            '[rel="author"]',
            '.author',
            '.byline',
            '[class*="author"]',
            '[class*="byline"]'
        ]
        for selector in author_selectors:
            elem = soup.select_one(selector)
            if elem:
                if elem.name == 'meta':
                    author = elem.get('content', '')
                else:
                    author = elem.get_text(strip=True)
                if author:
                    break
        
        # Try to find publish date
        publish_date = ""
        date_selectors = [
            'meta[property="article:published_time"]',
            'meta[name="publishdate"]',
            'meta[name="date"]',
            'time[datetime]',
            '.published',
            '.date',
            '[class*="publish"]',
            '[class*="date"]'
        ]
        for selector in date_selectors:
            elem = soup.select_one(selector)
            if elem:
                if elem.name == 'meta':
                    publish_date = elem.get('content', '')
                elif elem.name == 'time':
                    publish_date = elem.get('datetime', '') or elem.get_text(strip=True)
                else:
                    publish_date = elem.get_text(strip=True)
                if publish_date:
                    break
        
        # Extract main content
        content = self._extract_content_bs4(soup)
        
        return {
            "title": title,
            "author": author,
            "published_date": publish_date,
            "content": content,
        }
    
    def _extract_content_bs4(self, soup: BeautifulSoup) -> str:
        """Extract main article content from HTML."""
        # Remove noise elements
        for tag in soup(['script', 'style', 'nav', 'header', 'footer', 
                          'aside', 'advertisement', 'ad', '.ad', '.advertisement',
                          '.sidebar', '.comments', '.related', '.share']):
            tag.decompose()
        
        # Try common article containers
        article_selectors = [
            'article',
            '[role="main"]',
            '.post-content',
            '.entry-content',
            '.article-content',
            '.content',
            'main',
            '.post',
            '.blog-post',
        ]
        
        for selector in article_selectors:
            article = soup.select_one(selector)
            if article:
                text = article.get_text(separator='\n', strip=True)
                if len(text) > 500:
                    return self._clean_text(text)
        
        # Fallback: get all paragraphs
        paragraphs = soup.find_all('p')
        text = '\n\n'.join(p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 50)
        return self._clean_text(text)
    
    def _clean_text(self, text: str) -> str:
        """Clean extracted text."""
        # Remove excess whitespace
        text = re.sub(r'\n\s*\n', '\n\n', text)
        text = re.sub(r'[ \t]+', ' ', text)
        # Remove URLs
        text = re.sub(r'https?://\S+', '', text)
        return text.strip()
    
    def _clean_author(self, author: str) -> str:
        """Clean extracted author string."""
        if not author:
            return ""
        
        # Remove common social/share text
        noise_patterns = [
            r'share.*?copy link',
            r'facebook.*?linkedin.*?mail',
            r'follow.*?twitter',
            r'\d{1,2}\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{4}',
            r'·\s*\w+\s*\d+',
            r'\d+\s+min read',
            r'\d+\s+minute read',
            r'by\s+',
            r'^posted\s+',
            r'^written\s+by\s+',
        ]
        
        author = author.strip()
        for pattern in noise_patterns:
            author = re.sub(pattern, '', author, flags=re.IGNORECASE).strip()
        
        # Remove very long strings (>100 chars likely not a name)
        if len(author) > 100:
            # Try to extract just the name part
            lines = author.split('\n')
            for line in lines:
                line = line.strip()
                if 2 < len(line) < 60 and not any(x in line.lower() for x in ['share', 'follow', 'comment']):
                    return line
            return ""
        
        # If author is still too long, truncate
        if len(author) > 80:
            author = author[:80]
        
        return author.strip()
