"""
Language and Region Detection Utility.
"""
from typing import Optional, Tuple


class LanguageDetector:
    """Detect language and infer region from text content."""
    
    # Language to likely region mapping
    LANG_REGION_MAP = {
        "en": "US/UK/Global",
        "zh": "China/Taiwan",
        "es": "Spain/Latin America",
        "fr": "France/Canada",
        "de": "Germany/Austria",
        "ja": "Japan",
        "ko": "South Korea",
        "pt": "Portugal/Brazil",
        "it": "Italy",
        "ru": "Russia",
        "ar": "Middle East/North Africa",
        "hi": "India",
        "nl": "Netherlands/Belgium",
        "sv": "Sweden/Norway/Denmark",
        "pl": "Poland",
        "tr": "Turkey",
        "vi": "Vietnam",
        "th": "Thailand",
        "id": "Indonesia",
    }
    
    def detect(self, text: str) -> Tuple[str, Optional[str]]:
        """
        Detect language and return (language_code, region).
        Returns ('unknown', None) if detection fails.
        """
        if not text or len(text.strip()) < 20:
            return ("unknown", None)
        
        try:
            from langdetect import detect, DetectorFactory
            DetectorFactory.seed = 0  # Reproducible results
            lang = detect(text)
            region = self.LANG_REGION_MAP.get(lang, "Unknown")
            return (lang, region)
        except Exception:
            # Fallback: simple heuristic
            return self._fallback_detect(text)
    
    def _fallback_detect(self, text: str) -> Tuple[str, Optional[str]]:
        """Simple fallback using character ranges."""
        text = text.strip()
        
        # Check for Chinese characters
        if any('\u4e00' <= ch <= '\u9fff' for ch in text):
            return ("zh", "China/Taiwan")
        
        # Check for Japanese hiragana/katakana
        if any('\u3040' <= ch <= '\u30ff' for ch in text):
            return ("ja", "Japan")
        
        # Check for Korean
        if any('\uac00' <= ch <= '\ud7af' for ch in text):
            return ("ko", "South Korea")
        
        # Check for Cyrillic
        if any('\u0400' <= ch <= '\u04ff' for ch in text):
            return ("ru", "Russia")
        
        # Check for Arabic
        if any('\u0600' <= ch <= '\u06ff' for ch in text):
            return ("ar", "Middle East/North Africa")
        
        # Default to English if Latin script
        if any('a' <= ch.lower() <= 'z' for ch in text):
            return ("en", "US/UK/Global")
        
        return ("unknown", None)
