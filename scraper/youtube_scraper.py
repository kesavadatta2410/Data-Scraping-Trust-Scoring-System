"""
YouTube Scraper - Extracts video metadata and transcripts.
Uses youtube-transcript-api and yt-dlp/pytube for metadata.
"""
import re
import requests
from typing import Dict, Any, Optional
from datetime import datetime

from scraper.base_scraper import BaseScraper


class YouTubeScraper(BaseScraper):
    """Scraper for YouTube videos."""
    
    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept-Language': 'en-US,en;q=0.9',
            'Cookie': 'CONSENT=YES+cb.20210328-17-p0.en+FX+{}'.format(100 + datetime.now().year % 100)
        })
    
    def _extract_video_id(self, url: str) -> Optional[str]:
        """Extract YouTube video ID from various URL formats."""
        patterns = [
            r'(?:v=|\/)([0-9A-Za-z_-]{11}).*',
            r'(?:embed\/)([0-9A-Za-z_-]{11})',
            r'(?:shorts\/)([0-9A-Za-z_-]{11})',
            r'^([0-9A-Za-z_-]{11})$'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None
    
    def _fetch_page_metadata(self, video_id: str) -> Dict[str, Any]:
        """Fetch metadata from YouTube page."""
        url = f"https://www.youtube.com/watch?v={video_id}"
        
        try:
            response = self.session.get(url, timeout=10)
            html = response.text
            
            # Extract title
            title_match = re.search(r'<title>([^<]+)</title>', html)
            title = title_match.group(1).replace(' - YouTube', '').strip() if title_match else ""
            
            # Extract channel name
            channel_match = re.search(r'"channelName":"([^"]+)"', html)
            if not channel_match:
                channel_match = re.search(r'<link rel="alternate"[^>]*media="handheld"[^>]*>', html)
            channel = channel_match.group(1) if channel_match else ""
            
            # Try another pattern for channel
            if not channel:
                channel_match = re.search(r'"ownerChannelName":"([^"]+)"', html)
                channel = channel_match.group(1) if channel_match else ""
            
            # Extract publish date
            date_match = re.search(r'"publishDate":"(\d{4}-\d{2}-\d{2})"', html)
            publish_date = date_match.group(1) if date_match else ""
            
            # Try upload date as fallback
            if not publish_date:
                date_match = re.search(r'"uploadDate":"(\d{4}-\d{2}-\d{2})"', html)
                publish_date = date_match.group(1) if date_match else ""
            
            # Extract description
            desc_match = re.search(r'"description":\{"simpleText":"([^"]+)"\}', html)
            if desc_match:
                description = desc_match.group(1).replace('\\n', '\n').replace('\\r', '')
            else:
                desc_match = re.search(r'name="description" content="([^"]+)"', html)
                description = desc_match.group(1) if desc_match else ""
            
            # Extract view count for popularity signal
            view_match = re.search(r'"viewCount":"(\d+)"', html)
            view_count = int(view_match.group(1)) if view_match else 0
            
            return {
                "title": title,
                "author": channel,
                "published_date": publish_date,
                "description": description,
                "view_count": view_count,
            }
        except Exception:
            return {}
    
    def _fetch_transcript(self, video_id: str) -> tuple:
        """Fetch transcript using youtube-transcript-api with fallbacks."""
        transcript_text = ""
        transcript_lang = "en"
        
        # Try method 1: old API (get_transcript)
        try:
            from youtube_transcript_api import YouTubeTranscriptApi
            transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
            transcript_text = ' '.join([entry['text'] for entry in transcript_list])
            return transcript_text, transcript_lang
        except Exception:
            pass
        
        # Try method 2: new API (fetch on instance)
        try:
            from youtube_transcript_api import YouTubeTranscriptApi
            api = YouTubeTranscriptApi()
            transcript = api.fetch(video_id)
            transcript_text = ' '.join([snippet.text for snippet in transcript])
            return transcript_text, transcript_lang
        except Exception:
            pass
        
        # Try method 3: direct timedtext API (innertube)
        try:
            transcript_text = self._fetch_transcript_direct(video_id)
            if transcript_text:
                return transcript_text, transcript_lang
        except Exception:
            pass
        
        return "", ""
    
    def _fetch_transcript_direct(self, video_id: str) -> str:
        """Fallback: fetch transcript via YouTube's timedtext API."""
        try:
            # First get video page to extract ttsurl
            url = f"https://www.youtube.com/watch?v={video_id}"
            resp = self.session.get(url, timeout=10)
            html = resp.text
            
            # Extract caption tracks from ytInitialPlayerResponse
            import json
            match = re.search(r'ytInitialPlayerResponse\s*=\s*({.+?});', html)
            if match:
                data = json.loads(match.group(1))
                captions = data.get('captions', {})
                caption_tracks = captions.get('playerCaptionsTracklistRenderer', {}).get('captionTracks', [])
                
                if caption_tracks:
                    track = caption_tracks[0]
                    track_url = track.get('baseUrl', '')
                    if track_url:
                        if track_url.startswith('/'):
                            track_url = f"https://www.youtube.com{track_url}"
                        
                        track_resp = self.session.get(track_url, timeout=10)
                        # Parse XML transcript
                        from xml.etree import ElementTree as ET
                        root = ET.fromstring(track_resp.content)
                        texts = [elem.text or '' for elem in root.iter() if elem.text]
                        return ' '.join(texts)
        except Exception:
            pass
        return ""
    
    def scrape(self, url: str) -> Dict[str, Any]:
        """Scrape a YouTube video and return structured data."""
        record = self._create_base_record(url, "youtube")
        
        video_id = self._extract_video_id(url)
        if not video_id:
            record["extraction_error"] = "Could not extract video ID"
            return record
        
        # Fetch metadata
        metadata = self._fetch_page_metadata(video_id)
        
        record["author"] = metadata.get("author", "")
        record["published_date"] = self._standardize_date(metadata.get("published_date", ""))
        
        # Fetch transcript
        transcript_text, transcript_lang = self._fetch_transcript(video_id)
        
        # Combine description + transcript for content
        description = metadata.get("description", "")
        content_parts = []
        
        if description:
            content_parts.append(f"Description: {description}")
        if transcript_text:
            content_parts.append(f"Transcript: {transcript_text}")
        
        full_content = '\n\n'.join(content_parts)
        
        # If no content, try to use title + description
        if not full_content:
            full_content = metadata.get("title", "") + "\n" + description
        
        # Detect language from transcript if available
        if transcript_lang:
            record["language"] = transcript_lang
        
        # Store view count for trust scoring
        record["view_count"] = metadata.get("view_count", 0)
        
        # Enrich metadata
        title = metadata.get("title", "")
        record = self._enrich_metadata(record, full_content, title)
        
        # Add metadata about transcript availability
        record["transcript_available"] = bool(transcript_text)
        
        # Add video title as first chunk if available
        if title and record["content_chunks"]:
            record["content_chunks"].insert(0, f"Video Title: {title}")
        
        return record
