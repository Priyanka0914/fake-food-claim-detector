import pytesseract
from PIL import Image
import os
import logging
from services.llm_service import get_gemini_client

logger = logging.getLogger(__name__)

# If Tesseract is not in your PATH, you might need to set it explicitly
# For Windows:
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def extract_text_from_image(image: Image.Image) -> str:
    """
    Extracts text from a given PIL Image using Tesseract OCR, with Gemini Fallback.
    """
    try:
        logger.info("Running Tesseract OCR on image...")
        text = pytesseract.image_to_string(image).strip()
        logger.info(f"Tesseract OCR Extracted {len(text)} chars.")
        
        # Fallback to pure LLM Vision if Tesseract fails on complex backgrounds (e.g. snack bags)
        if len(text) < 10:
            logger.warning("Tesseract OCR extracted little to no text. Attempting Gemini Vision fallback...")
            client = get_gemini_client()
            response = client.models.generate_content(
                model='gemini-2.5-flash', 
                contents=["Please extract and transcribe all the legible text you can read from this food packaging image.", image]
            )
            llm_text = response.text.strip()
            logger.info(f"Gemini fallback extracted {len(llm_text)} chars.")
            return llm_text
            
        return text
    except Exception as e:
        logger.error(f"Error during OCR extraction: {e}", exc_info=True)
        return ""
