"""
Trust Score Algorithm
Calculates reliability score based on multiple credibility factors.
"""
import math
import re
from typing import Dict, Any, Optional
from datetime import datetime


class TrustScorer:
    """
    Multi-factor trust scoring system for content sources.
    
    Score Formula:
    Trust Score = weighted combination of:
    - Author Credibility (0-1)
    - Citation Impact (0-1)
    - Domain Authority (0-1)
    - Content Recency (0-1)
    - Medical Disclaimer Presence (0-1)
    
    Final score normalized to [0, 1]
    """
    
    # Known credible authors/institutions with base scores
    CREDIBLE_ENTITIES = {
        # Top-tier academic
        "nature": 1.0,
        "ieee": 0.95,
        "acm": 0.95,
        "nejm": 0.98,
        "jama": 0.98,
        "lancet": 0.98,
        "science": 0.97,
        "cell": 0.97,
        "pubmed": 0.95,
        "ncbi": 0.95,
        "arxiv": 0.85,
        # Medical institutions
        "mayo clinic": 0.95,
        "johns hopkins": 0.95,
        "harvard medical": 0.95,
        "stanford medicine": 0.95,
        "cdc": 0.90,
        "who": 0.90,
        "fda": 0.90,
        "nih": 0.95,
        "nhs": 0.90,
        # Tech companies (for tech content)
        "google": 0.80,
        "microsoft": 0.80,
        "openai": 0.85,
        "meta": 0.75,
        # Media
        "reuters": 0.88,
        "bloomberg": 0.88,
        "associated press": 0.88,
        "ap news": 0.88,
        "nature news": 0.90,
    }
    
    # Spam/SEO indicators
    SPAM_INDICATORS = [
        "click here", "limited time", "act now", "miracle cure",
        "one weird trick", "doctors hate", "secret formula",
        "buy now", "order now", "free trial", "100% guaranteed",
        "risk free", "money back", "special promotion"
    ]
    
    def __init__(self, weights: Optional[Dict[str, float]] = None):
        """
        Initialize scorer with optional custom weights.
        Default weights optimized for medical/health content.
        """
        self.weights = weights or {
            "author_credibility": 0.20,
            "citation_count": 0.20,
            "domain_authority": 0.20,
            "recency": 0.20,
            "medical_disclaimer": 0.20,
        }
        
        # Validate weights sum to ~1.0
        total = sum(self.weights.values())
        if abs(total - 1.0) > 0.01:
            # Normalize
            self.weights = {k: v / total for k, v in self.weights.items()}
    
    def calculate(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate trust score for a scraped record.
        Returns record with trust_score and score breakdown.
        """
        source_type = record.get("source_type", "unknown")
        
        # Calculate individual components
        author_score = self._calc_author_credibility(record)
        citation_score = self._calc_citation_impact(record)
        domain_score = self._calc_domain_authority(record)
        recency_score = self._calc_recency(record)
        disclaimer_score = self._calc_disclaimer_score(record)
        
        # Detect spam/SEO manipulation
        spam_penalty = self._detect_spam(record)
        
        # Detect fake author signals
        fake_author_penalty = self._detect_fake_author(record)
        
        # Calculate weighted score
        raw_score = (
            author_score * self.weights["author_credibility"] +
            citation_score * self.weights["citation_count"] +
            domain_score * self.weights["domain_authority"] +
            recency_score * self.weights["recency"] +
            disclaimer_score * self.weights["medical_disclaimer"]
        )
        
        # Apply penalties
        final_score = max(0.0, min(1.0, raw_score - spam_penalty - fake_author_penalty))
        
        # Build score breakdown
        score_breakdown = {
            "raw_score": round(raw_score, 3),
            "author_credibility": round(author_score, 3),
            "citation_impact": round(citation_score, 3),
            "domain_authority": round(domain_score, 3),
            "recency": round(recency_score, 3),
            "medical_disclaimer": round(disclaimer_score, 3),
            "spam_penalty": round(spam_penalty, 3),
            "fake_author_penalty": round(fake_author_penalty, 3),
            "final_score": round(final_score, 3),
        }
        
        record["trust_score"] = round(final_score, 3)
        record["trust_score_breakdown"] = score_breakdown
        
        return record
    
    def _calc_author_credibility(self, record: Dict[str, Any]) -> float:
        """
        Calculate author credibility score.
        - Named authors > institutional authors > anonymous
        - Academic credentials boost score
        - Cross-check with known credible entities
        """
        author = record.get("author", "").lower().strip()
        all_authors = record.get("all_authors", [])
        
        # No author available
        if not author or author in {"", "unknown", "anonymous", "n/a"}:
            # Check if we have multiple authors
            if all_authors and len(all_authors) > 0:
                # Average credibility across all authors
                scores = [self._score_single_author(a) for a in all_authors]
                return sum(scores) / len(scores) if scores else 0.30
            return 0.30  # Baseline for anonymous
        
        return self._score_single_author(author)
    
    def _score_single_author(self, author: str) -> float:
        """Score a single author string."""
        author_lower = author.lower().strip()
        
        # Check against known credible entities
        for entity, score in self.CREDIBLE_ENTITIES.items():
            if entity in author_lower:
                return score
        
        # Check for academic indicators
        academic_titles = ["phd", "md", "dr.", "prof.", "professor", "researcher", 
                          "scientist", "fellow", "department", "university", "institute"]
        has_academic_title = any(t in author_lower for t in academic_titles)
        
        # Check for institutional author
        institutional = any(x in author_lower for x in ["university", "college", "institute", 
                                                        "center", "centre", "foundation", "laboratory"])
        
        # Length heuristic: very short names might be suspicious
        if len(author_lower) < 3:
            return 0.20
        
        if institutional:
            return 0.80
        if has_academic_title:
            return 0.75
        
        # Named individual (assumed reasonable)
        return 0.60
    
    def _calc_citation_impact(self, record: Dict[str, Any]) -> float:
        """
        Calculate citation impact score.
        - Direct citation counts for PubMed
        - View counts as proxy for YouTube
        - Link/share signals for blogs
        """
        source_type = record.get("source_type", "")
        
        if source_type == "pubmed":
            citations = record.get("citation_count", 0)
            # Log-scale scoring: 0=0.3, 10=0.6, 100=0.8, 1000=0.95
            if citations == 0:
                return 0.30
            score = 0.3 + 0.7 * min(1.0, math.log10(citations + 1) / 4)
            return min(0.99, score)
        
        elif source_type == "youtube":
            views = record.get("view_count", 0)
            # YouTube: views as popularity proxy
            if views == 0:
                return 0.35
            score = 0.35 + 0.65 * min(1.0, math.log10(views + 1) / 8)
            return min(0.85, score)  # Cap YouTube lower than academic
        
        elif source_type == "blog":
            # Blogs have no direct citation metric
            # Use domain authority as partial proxy
            domain_score = record.get("domain_authority", 0.5)
            return 0.30 + 0.40 * domain_score
        
        return 0.40
    
    def _calc_domain_authority(self, record: Dict[str, Any]) -> float:
        """
        Calculate domain authority score.
        Uses pre-computed domain scores or estimates from URL patterns.
        """
        # Direct domain authority if available
        if "domain_authority" in record:
            return record["domain_authority"]
        
        url = record.get("source_url", "").lower()
        
        # Check known domains
        for domain, score in self.CREDIBLE_ENTITIES.items():
            if domain in url:
                return score
        
        # URL pattern heuristics
        if ".edu" in url or ".gov" in url:
            return 0.90
        if ".org" in url:
            return 0.70
        if any(x in url for x in ["medium.com", "substack.com", "dev.to"]):
            return 0.75
        
        # Generic commercial domain
        return 0.50
    
    def _calc_recency(self, record: Dict[str, Any]) -> float:
        """
        Calculate recency score.
        - Recent content = higher score
        - Very old content gets penalty
        - Missing date = moderate penalty
        """
        date_str = record.get("published_date", "")
        
        if not date_str:
            return 0.50  # Penalty for missing date
        
        try:
            # Parse date
            if isinstance(date_str, str):
                if len(date_str) >= 4:
                    year = int(date_str[:4])
                else:
                    return 0.50
            else:
                return 0.50
            
            current_year = datetime.now().year
            age = current_year - year
            
            if age < 0:
                # Future date - suspicious
                return 0.30
            
            # Scoring curve
            if age == 0:
                return 1.0
            elif age <= 1:
                return 0.95
            elif age <= 2:
                return 0.85
            elif age <= 3:
                return 0.75
            elif age <= 5:
                return 0.65
            elif age <= 10:
                return 0.50
            else:
                # Older than 10 years - significant penalty
                return max(0.20, 0.50 - (age - 10) * 0.02)
        
        except (ValueError, TypeError):
            return 0.50
    
    def _calc_disclaimer_score(self, record: Dict[str, Any]) -> float:
        """
        Calculate medical disclaimer presence score.
        - Medical content should have disclaimers
        - Non-medical content gets neutral score
        """
        source_type = record.get("source_type", "")
        
        # PubMed articles implicitly have peer review as disclaimer
        if source_type == "pubmed":
            has_disclaimer = record.get("medical_disclaimer_presence", False)
            return 0.95 if has_disclaimer else 0.80
        
        # Check explicit medical disclaimer
        has_disclaimer = record.get("medical_disclaimer_presence", False)
        
        # Check content for medical topics
        medical_keywords = ["medical", "health", "disease", "treatment", "drug", "medicine", 
                           "patient", "clinical", "symptom", "diagnosis", "therapy"]
        
        content = " ".join(record.get("content_chunks", [])).lower()
        is_medical_content = any(kw in content for kw in medical_keywords)
        
        if is_medical_content:
            if has_disclaimer:
                return 0.90
            else:
                return 0.30  # Strong penalty for medical without disclaimer
        
        # Non-medical content - neutral
        return 0.70
    
    def _detect_spam(self, record: Dict[str, Any]) -> float:
        """
        Detect SEO spam and manipulation attempts.
        Returns penalty score to subtract.
        """
        content = " ".join(record.get("content_chunks", [])).lower()
        source_url = record.get("source_url", "").lower()
        
        penalty = 0.0
        
        # Check for spam keywords
        spam_count = sum(1 for indicator in self.SPAM_INDICATORS if indicator in content)
        if spam_count > 0:
            penalty += min(0.30, spam_count * 0.08)
        
        # Check for excessive keyword repetition (keyword stuffing)
        words = content.split()
        if len(words) > 100:
            word_freq = {}
            for w in words:
                w = w.strip(".,!?;:'\"")
                if len(w) > 3:
                    word_freq[w] = word_freq.get(w, 0) + 1
            
            # If top word appears more than 15% of content, suspicious
            if word_freq:
                max_freq = max(word_freq.values())
                if max_freq / len(words) > 0.15:
                    penalty += 0.15
        
        # Check for suspicious URL patterns
        spammy_domains = ["click", "free", "deal", "discount", "offer", "buy"]
        if any(d in source_url for d in spammy_domains):
            penalty += 0.10
        
        return min(0.40, penalty)  # Cap penalty
    
    def _detect_fake_author(self, record: Dict[str, Any]) -> float:
        """
        Detect fake or suspicious author profiles.
        Returns penalty score to subtract.
        """
        author = record.get("author", "").lower().strip()
        
        if not author:
            return 0.0  # Already handled in author score
        
        penalty = 0.0
        
        # Generic/placeholder names
        generic_names = ["admin", "editor", "staff", "team", "contributor", 
                        "writer", "guest", "anonymous", "user", "unknown"]
        if any(g in author for g in generic_names):
            penalty += 0.10
        
        # Suspicious patterns
        if re.search(r'\b[a-z]{10,}\b', author):
            # Very long lowercase string might be random/generated
            penalty += 0.05
        
        # Check if author is just the domain name
        url = record.get("source_url", "").lower()
        domain = re.sub(r'^https?://(www\.)?', '', url).split('/')[0]
        if author == domain or author in domain:
            penalty += 0.05
        
        return min(0.20, penalty)


# Utility function for batch scoring
def score_records(records: list) -> list:
    """Calculate trust scores for a batch of records."""
    scorer = TrustScorer()
    return [scorer.calculate(r) for r in records]
