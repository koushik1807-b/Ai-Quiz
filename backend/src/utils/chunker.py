import re
from backend.src.utils.logger import config

def split_into_sentences(text):
    text = text.strip()
    sentences = re.split(r'(?<=[\.\?\!])\s+', text)
    return [s.strip() for s in sentences if s.strip()]

def chunk_text(text: str, chunk_size: int = None, overlap: int = None) -> list[str]:
    """
    Splits text into chunks of approximately `chunk_size` characters,
    respecting sentence boundaries where possible.
    """
    chunk_size = chunk_size or config.get("quiz", {}).get("chunk_size", 500)
    overlap = overlap or config.get("quiz", {}).get("chunk_overlap", 50)
    

    sentences = split_into_sentences(text)
    chunks = []
    current_chunk = ""
    
    for sentence in sentences:
        if len(current_chunk) + len(sentence) + 1 <= chunk_size:
            current_chunk += ((" " + sentence) if current_chunk else sentence)
        else:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = sentence
            
    if current_chunk:
        chunks.append(current_chunk)
        
    return chunks
