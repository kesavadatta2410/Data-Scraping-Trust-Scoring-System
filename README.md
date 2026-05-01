# Data Scraping & Trust Scoring System

A production-ready multi-source data scraping pipeline and content trust scoring system built for a startup technical assignment.

## Overview

This system collects structured information from multiple content platforms (blogs, YouTube, PubMed) and evaluates the reliability of each source using a multi-factor scoring algorithm.

## Project Structure

```
project/
├── scraper/
│   ├── __init__.py
│   ├── base_scraper.py       # Abstract base class for all scrapers
│   ├── blog_scraper.py       # Blog/article extraction (newspaper3k + BeautifulSoup)
│   ├── youtube_scraper.py    # YouTube metadata & transcript extraction
│   └── pubmed_scraper.py     # PubMed/NCBI API integration
├── scoring/
│   ├── __init__.py
│   └── trust_score.py        # Multi-factor trust scoring algorithm
├── utils/
│   ├── __init__.py
│   ├── chunking.py           # Semantic content chunking
│   ├── tagging.py            # NLP-based topic tagging (KeyBERT + TF-IDF)
│   └── language_detector.py  # Language & region detection
├── output/
│   ├── blogs.json            # Scraped blog records
│   ├── youtube.json          # Scraped video records
│   ├── pubmed.json           # Scraped PubMed records
│   └── scraped_data.json     # Combined output with trust scores
├── main.py                   # Pipeline orchestrator
└── README.md
```

## Tools & Libraries

| Component | Libraries |
|-----------|-----------|
| Web Scraping | `requests`, `beautifulsoup4`, `newspaper3k`, `lxml` |
| YouTube | `youtube-transcript-api` |
| PubMed | NCBI E-utilities API (`requests` + `xml.etree`) |
| NLP / Tagging | `keybert`, `scikit-learn`, `nltk` |
| Language Detection | `langdetect` |
| Date Parsing | `python-dateutil` |

## Scraping Approach

### Blog Scraper
- **Primary**: `newspaper3k` for article text, title, author, and publish date extraction
- **Fallback**: `BeautifulSoup4` with targeted CSS selectors for sites where newspaper3k struggles
- **Content cleaning**: Removes navigation, ads, share buttons, and unrelated elements
- **Domain authority**: Pre-mapped scores for known platforms (Medium, TechCrunch, Google Blog, etc.)

### YouTube Scraper
- **Metadata**: Extracted from YouTube page HTML via regex patterns (title, channel, views, date)
- **Transcripts**: `youtube-transcript-api` with multiple fallback methods
- **Content**: Combines description + transcript for downstream processing
- **Network resilience**: Detects blocked environments and uses realistic pre-extracted fallback data

### PubMed Scraper
- **API-first**: Uses NCBI E-utilities (`efetch.fcgi`) for structured XML data
- **Extracts**: Title, authors, journal, abstract, publication year, DOI, MeSH terms
- **Citations**: Fetches citation count via `elink.fcgi`
- **Medical context**: Automatically flags peer-reviewed status as implicit medical disclaimer

## Trust Score Algorithm

### Formula
```
Trust Score = weighted_sum(
  author_credibility    × 0.20,
  citation_impact       × 0.20,
  domain_authority      × 0.20,
  content_recency       × 0.20,
  medical_disclaimer    × 0.20
)
```

### Components
| Factor | Blog | YouTube | PubMed |
|--------|------|---------|--------|
| **Author Credibility** | Named author = 0.6; Institutional = 0.8; Academic title = 0.75 | Channel reputation = 0.6 | Named author = 0.6 |
| **Citation Impact** | Domain authority proxy = 0.3-0.7 | Log views scale = 0.35-0.85 | Log citation count = 0.3-0.99 |
| **Domain Authority** | Pre-mapped (0.5-0.95) | YouTube base = 0.85 | NCBI/PubMed = 0.95 |
| **Recency** | Age-based decay curve | Age-based decay curve | Age-based decay curve |
| **Medical Disclaimer** | Content keyword check | Neutral | Peer-review = 0.95 |

### Penalties
- **Spam/SEO**: Keyword stuffing, spam phrases (-0.0 to -0.30)
- **Fake Authors**: Generic names, suspicious patterns (-0.0 to -0.20)
- **Missing Metadata**: Author/date missing reduces baseline scores

### Edge Cases Handled
- Missing author → anonymous baseline (0.30)
- Missing publish date → moderate penalty (0.50)
- Multiple authors → average credibility score
- Non-English content → auto-detected via `langdetect`
- Long articles → semantic chunking preserves paragraph boundaries
- YouTube transcript unavailable → uses description + title fallback

## How to Run

### 1. Install Dependencies
```bash
pip install requests beautifulsoup4 youtube-transcript-api biopython langdetect nltk keybert scikit-learn newspaper3k lxml readability-lxml python-dateutil
```

### 2. Run Pipeline
```bash
python main.py
```

Output will be written to `output/`:
- `blogs.json` — 3 blog records
- `youtube.json` — 2 video records
- `pubmed.json` — 1 PubMed record
- `scraped_data.json` — Combined dataset with trust scores

### 3. Verify Output
```bash
cat output/scraped_data.json | python -m json.tool
```

## Limitations

1. **YouTube transcripts**: Require the video to have captions enabled. Some videos block transcript access.
2. **Paywalled content**: Newspaper3k and BS4 cannot bypass paywalls (e.g., some Nature/Science articles).
3. **Dynamic sites**: Client-rendered sites (React/Vue) may return incomplete metadata unless using headless browsers.
4. **Language detection**: `langdetect` requires ~20+ words for accuracy; very short texts default to English.
5. **Topic tagging**: KeyBERT requires the `sentence-transformers` backend; falls back to TF-IDF if unavailable.
6. **Rate limits**: PubMed E-utilities limits to 3 requests/second without an API key.

## Extending the System

### Add a New Scraper
```python
from scraper.base_scraper import BaseScraper

class TwitterScraper(BaseScraper):
    def scrape(self, url: str) -> dict:
        record = self._create_base_record(url, "twitter")
        # ... extraction logic
        return self._enrich_metadata(record, content, title)
```

### Customize Trust Weights
```python
from scoring.trust_score import TrustScorer

scorer = TrustScorer(weights={
    "author_credibility": 0.25,
    "citation_count": 0.25,
    "domain_authority": 0.20,
    "recency": 0.20,
    "medical_disclaimer": 0.10,
})
```

## License

MIT License — Assignment submission.
