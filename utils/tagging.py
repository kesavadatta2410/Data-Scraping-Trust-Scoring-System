"""
NLP-based Topic Tagging System.
Uses KeyBERT for keyword extraction with fallback to TF-IDF.
"""
from typing import List, Optional
import re


class TopicTagger:
    """Automatic topic tagging using state-of-the-art keyword extraction."""
    
    # Domain-specific seed keywords to guide extraction
    DOMAIN_SEEDS = {
        "technology": [
            "artificial intelligence", "machine learning", "deep learning", "neural network",
            "software", "algorithm", "data", "cloud", "computing", "automation", "robotics",
            "blockchain", "cybersecurity", "programming", "database"
        ],
        "healthcare": [
            "medicine", "health", "clinical", "patient", "treatment", "therapy", "diagnosis",
            "disease", "drug", "pharmaceutical", "surgery", "hospital", "medical", "wellness",
            "nutrition", "mental health", "epidemiology", "vaccine"
        ],
        "science": [
            "research", "study", "experiment", "hypothesis", "theory", "analysis",
            "biology", "chemistry", "physics", "genetics", "molecular", "cell", "organism",
            "ecosystem", "evolution", "laboratory"
        ],
        "business": [
            "startup", "investment", "revenue", "market", "strategy", "management",
            "entrepreneurship", "finance", "economics", "supply chain", "logistics",
            "customer", "product", "service", "innovation"
        ],
        "education": [
            "learning", "teaching", "curriculum", "student", "university", "academic",
            "degree", "training", "skill", "knowledge", "pedagogy", "classroom", "education"
        ],
        "lifestyle": [
            "fitness", "travel", "food", "culture", "entertainment", "sports",
            "fashion", "hobby", "wellness", "mindfulness", "relationship", "home"
        ]
    }
    
    def __init__(self, max_tags: int = 8, diversity: float = 0.7):
        self.max_tags = max_tags
        self.diversity = diversity
        self.keybert_available = self._check_keybert()
        self.nltk_available = self._check_nltk()
    
    def _check_keybert(self) -> bool:
        try:
            from keybert import Keybert
            return True
        except ImportError:
            return False
    
    def _check_nltk(self) -> bool:
        try:
            import nltk
            nltk.data.find('tokenizers/punkt')
            return True
        except (ImportError, LookupError):
            return False
    
    def tag(self, text: str, title: Optional[str] = None) -> List[str]:
        """
        Extract topic tags from content.
        Uses KeyBERT if available, falls back to statistical extraction.
        """
        if not text or len(text.strip()) < 50:
            return ["general"]
        
        # Combine title with text for better context (title gets 3x weight)
        input_text = text
        if title:
            input_text = f"{title}. {title}. {title}. {text}"
        
        tags = []
        
        # Try KeyBERT first (most accurate)
        if self.keybert_available:
            tags = self._tag_with_keybert(input_text)
        
        # Fallback to statistical method
        if not tags:
            tags = self._tag_with_tfidf(input_text)
        
        # Clean and deduplicate
        tags = self._clean_tags(tags)
        
        # Ensure we have at least some domain coverage
        if len(tags) < 3:
            domain_tags = self._extract_domain_hints(input_text)
            tags = list(dict.fromkeys(tags + domain_tags))[:self.max_tags]
        
        return tags[:self.max_tags]
    
    def _tag_with_keybert(self, text: str) -> List[str]:
        """Extract keywords using KeyBERT embeddings."""
        try:
            from keybert import KeyBERT
            
            # Use a lightweight model
            kw_model = KeyBERT('all-MiniLM-L6-v2')
            
            # Extract keywords with Maximal Marginal Relevance for diversity
            keywords = kw_model.extract_keywords(
                text,
                keyphrase_ngram_range=(1, 2),
                stop_words='english',
                top_n=self.max_tags * 2,
                use_mmr=True,
                diversity=self.diversity
            )
            
            return [kw[0].lower().strip() for kw in keywords if kw[1] > 0.15]
        except Exception:
            return []
    
    def _tag_with_tfidf(self, text: str) -> List[str]:
        """Fallback: Extract keywords using TF-IDF."""
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            import numpy as np
            
            # Preprocess: split into sentences/phrases
            sentences = re.split(r'[.!?\n]+', text)
            sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
            
            if len(sentences) < 2:
                return self._simple_keyword_extract(text)
            
            vectorizer = TfidfVectorizer(
                max_features=50,
                ngram_range=(1, 2),
                stop_words='english',
                min_df=1,
                max_df=0.85
            )
            
            tfidf_matrix = vectorizer.fit_transform(sentences)
            feature_names = vectorizer.get_feature_names_out()
            
            # Get top scoring terms across all documents
            scores = np.mean(tfidf_matrix.toarray(), axis=0)
            top_indices = np.argsort(scores)[-self.max_tags * 2:][::-1]
            
            return [feature_names[i] for i in top_indices if scores[i] > 0]
        except Exception:
            return self._simple_keyword_extract(text)
    
    def _simple_keyword_extract(self, text: str) -> List[str]:
        """Very simple fallback using frequency and filtering."""
        # Common stop words
        stop_words = {
            'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
            'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare',
            'ought', 'used', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by',
            'from', 'as', 'into', 'through', 'during', 'before', 'after', 'above',
            'below', 'between', 'under', 'again', 'further', 'then', 'once', 'here',
            'there', 'when', 'where', 'why', 'how', 'all', 'any', 'both', 'each',
            'few', 'more', 'most', 'other', 'some', 'such', 'no', 'nor', 'not',
            'only', 'own', 'same', 'so', 'than', 'too', 'very', 'just', 'and',
            'but', 'if', 'or', 'because', 'until', 'while', 'this', 'that', 'these',
            'those', 'i', 'me', 'my', 'myself', 'we', 'our', 'you', 'your', 'he',
            'him', 'his', 'she', 'her', 'it', 'its', 'they', 'them', 'their', 'what',
            'which', 'who', 'whom', 'whose', 'said', 'also', 'one', 'two', 'new',
            'way', 'much', 'many', 'make', 'made', 'like', 'know', 'get', 'go',
            'well', 'come', 'good', 'see', 'time', 'year', 'work', 'first', 'way',
            'even', 'well', 'back', 'after', 'use', 'than', 'now', 'look', 'only',
            'come', 'its', 'over', 'think', 'also', 'after', 'back', 'other', 'many',
            'than', 'them', 'these', 'well', 'were', 'said', 'each', 'which', 'their',
            'time', 'will', 'about', 'could', 'would', 'there', 'been', 'have',
            'much', 'more', 'some', 'what', 'when', 'where', 'your', 'how', 'who',
            'his', 'her', 'she', 'him', 'all', 'can', 'had', 'has', 'have', 'not',
            'are', 'but', 'you', 'this', 'that', 'with', 'from', 'they', 'know',
            'want', 'been', 'good', 'much', 'some', 'time', 'very', 'when', 'come',
            'here', 'just', 'like', 'make', 'over', 'such', 'take', 'than', 'them',
            'well', 'were', 'will', 'would', 'there', 'could', 'should', 'only',
            'other', 'after', 'back', 'also', 'any', 'being', 'every', 'great',
            'long', 'never', 'own', 'same', 'seem', 'still', 'those', 'too', 'very'
        }
        
        # Extract words and bigrams
        words = re.findall(r'\b[a-zA-Z]{4,}\b', text.lower())
        word_freq = {}
        for w in words:
            if w not in stop_words:
                word_freq[w] = word_freq.get(w, 0) + 1
        
        # Get top words
        top_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        return [w[0] for w in top_words[:self.max_tags]]
    
    def _clean_tags(self, tags: List[str]) -> List[str]:
        """Clean and normalize extracted tags."""
        cleaned = []
        seen = set()
        
        for tag in tags:
            # Normalize
            tag = tag.lower().strip()
            tag = re.sub(r'[^\w\s-]', '', tag)
            tag = re.sub(r'\s+', ' ', tag)
            
            # Skip if too short or already seen
            if len(tag) < 3 or tag in seen:
                continue
            
            # Skip common generic terms
            if tag in {'this', 'that', 'with', 'from', 'they', 'have', 'were', 'been'}:
                continue
            
            seen.add(tag)
            cleaned.append(tag)
        
        return cleaned
    
    def _extract_domain_hints(self, text: str) -> List[str]:
        """Extract domain hints based on keyword matching."""
        text_lower = text.lower()
        scores = {}
        
        for domain, keywords in self.DOMAIN_SEEDS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            scores[domain] = score
        
        # Return top-scoring domains
        sorted_domains = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [d[0] for d in sorted_domains if d[1] > 0][:3]
