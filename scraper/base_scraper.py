"""
Base scraper class with common functionality.
"""
import json
import hashlib
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from datetime import datetime

from utils.chunking import ContentChunker
from utils.tagging import TopicTagger
from utils.language_detector import LanguageDetector


class BaseScraper(ABC):
    """Abstract base class for all scrapers."""
    
    def __init__(self):
        self.chunker = ContentChunker(max_chunk_size=1500, min_chunk_size=200)
        self.tagger = TopicTagger(max_tags=8)
        self.lang_detector = LanguageDetector()
    
    @abstractmethod
    def scrape(self, url: str) -> Dict[str, Any]:
        """Scrape a single source and return structured data."""
        pass
    
    def _create_base_record(self, url: str, source_type: str) -> Dict[str, Any]:
        """Create a base record with empty fields."""
        return {
            "source_url": url,
            "source_type": source_type,
            "author": "",
            "published_date": "",
            "language": "",
            "region": "",
            "topic_tags": [],
            "trust_score": "",
            "content_chunks": []
        }
    
    def _enrich_metadata(self, record: Dict[str, Any], content: str, title: Optional[str] = None) -> Dict[str, Any]:
        """Enrich record with auto-detected metadata."""
        # Detect language
        if not record.get("language"):
            lang, region = self.lang_detector.detect(content)
            record["language"] = lang
            if not record.get("region"):
                record["region"] = region or "Unknown"
        
        # Auto-tag topics
        if not record.get("topic_tags"):
            record["topic_tags"] = self.tagger.tag(content, title=title)
        
        # Chunk content
        if content and not record.get("content_chunks"):
            record["content_chunks"] = [chunk["text"] for chunk in self.chunker.chunk_with_metadata(content, record["source_type"])]
        
        return record
    
    def _standardize_date(self, date_str: str) -> str:
        """Convert various date formats to ISO 8601."""
        if not date_str:
            return ""
        
        try:
            from dateutil import parser
            dt = parser.parse(date_str)
            return dt.strftime("%Y-%m-%d")
        except Exception:
            return date_str
    
    def save(self, records: Any, filepath: str):
        """Save records to JSON file."""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(records, f, indent=2, ensure_ascii=False)
