"""
Smart content chunking utility.
Splits text into semantically meaningful chunks.
"""
import re
from typing import List


class ContentChunker:
    """Chunk content into digestible sections while preserving semantic boundaries."""
    
    def __init__(self, max_chunk_size: int = 1500, min_chunk_size: int = 200):
        self.max_chunk_size = max_chunk_size
        self.min_chunk_size = min_chunk_size
    
    def chunk(self, text: str) -> List[str]:
        """
        Split text into chunks by paragraphs first, then by sentences if needed.
        Preserves semantic coherence by respecting paragraph boundaries.
        """
        if not text or not text.strip():
            return []
        
        # Clean up whitespace
        text = re.sub(r'\n\s*\n', '\n\n', text.strip())
        
        # Split into paragraphs
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        
        chunks = []
        current_chunk = []
        current_length = 0
        
        for paragraph in paragraphs:
            para_length = len(paragraph)
            
            # If a single paragraph exceeds max size, split by sentences
            if para_length > self.max_chunk_size:
                # Flush current chunk first
                if current_chunk:
                    chunks.append(' '.join(current_chunk))
                    current_chunk = []
                    current_length = 0
                
                # Split oversized paragraph by sentences
                sentences = re.split(r'(?<=[.!?])\s+', paragraph)
                sentence_buffer = []
                buffer_length = 0
                
                for sentence in sentences:
                    sent_len = len(sentence)
                    if buffer_length + sent_len > self.max_chunk_size and sentence_buffer:
                        chunks.append(' '.join(sentence_buffer))
                        sentence_buffer = [sentence]
                        buffer_length = sent_len
                    else:
                        sentence_buffer.append(sentence)
                        buffer_length += sent_len
                
                if sentence_buffer:
                    chunks.append(' '.join(sentence_buffer))
            
            # If adding this paragraph exceeds max size, start new chunk
            elif current_length + para_length > self.max_chunk_size and current_chunk:
                chunks.append('\n\n'.join(current_chunk))
                current_chunk = [paragraph]
                current_length = para_length
            else:
                current_chunk.append(paragraph)
                current_length += para_length
        
        # Don't forget the last chunk
        if current_chunk:
            chunks.append('\n\n'.join(current_chunk))
        
        # Merge tiny chunks with neighbors
        return self._merge_small_chunks(chunks)
    
    def _merge_small_chunks(self, chunks: List[str]) -> List[str]:
        """Merge chunks smaller than min_chunk_size with neighbors."""
        if not chunks:
            return chunks
        
        merged = []
        i = 0
        while i < len(chunks):
            current = chunks[i]
            if len(current) < self.min_chunk_size and i + 1 < len(chunks):
                # Merge with next chunk
                merged.append(current + '\n\n' + chunks[i + 1])
                i += 2
            elif len(current) < self.min_chunk_size and merged:
                # Merge with previous
                merged[-1] = merged[-1] + '\n\n' + current
                i += 1
            else:
                merged.append(current)
                i += 1
        
        return merged
    
    def chunk_with_metadata(self, text: str, source_type: str) -> List[dict]:
        """Return chunks with position metadata for traceability."""
        chunks = self.chunk(text)
        return [
            {
                "index": i,
                "text": chunk,
                "char_count": len(chunk),
                "word_count": len(chunk.split()),
                "source_type": source_type
            }
            for i, chunk in enumerate(chunks)
        ]
