from pypdf import PdfReader
from io import BytesIO
from backend.src.utils.logger import logger

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """
    Extracts text from a PDF file provided as bytes.
    """
    text = ""
    try:
        reader = PdfReader(BytesIO(file_bytes))
        for page in reader.pages:
            text += page.extract_text() + "\n"
    except Exception as e:
        logger.error(f"Error extracting PDF text: {e}")
        return ""
    return text.strip()
