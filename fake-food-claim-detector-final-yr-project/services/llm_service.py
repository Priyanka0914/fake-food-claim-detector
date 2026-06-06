from google import genai
import os
import json
from dotenv import load_dotenv
import logging

logger = logging.getLogger(__name__)

load_dotenv()

# Initialize Gemini API
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    print("WARNING: GEMINI_API_KEY environment variable not set.")

def get_gemini_client():
    return genai.Client(api_key='AIzaSyCtMwmBgbGNmIUBJq-jA7sJbnjV2cUvviw')

def clean_and_extract_claims(ocr_text: str) -> list[str]:
    """
    Uses Gemini to extract marketing claims from front packet OCR text.
    """
    client = get_gemini_client()
    prompt = f"""
    You are an expert food label analyst. Below is the OCR text extracted from the front packet of a food product.
    Your task is to identify and extract any marketing or nutritional claims (e.g., "No Added Preservatives", "Low Fat", "100% Natural").
    
    OCR Text:
    {ocr_text}
    
    Return a valid JSON array of strings containing the claims. If no claims are found, return an empty array [].
    Do not return any markdown formatting outside of the JSON array. Output ONLY the JSON array.
    """
    try:
        logger.info("Calling Gemini for claim extraction...")
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        text_response = response.text.replace('```json', '').replace('```', '').strip()
        claims = json.loads(text_response)
        
        if isinstance(claims, list):
            logger.info("Gemini claim extraction completed.")
            return claims
            
        logger.warning(f"Unexpected response type from Gemini: {type(claims)}")
        return []
    except Exception as e:
        logger.error(f"Error extracting claims: {e}", exc_info=True)
        return []

def clean_and_reconstruct_ingredients(ocr_text: str, product_name: str = None, brand_name: str = None) -> list[str]:
    """
    Uses Gemini to reconstruct a structured ingredient list from noisy back packet OCR text.
    """
    client = get_gemini_client()
    context = ""
    if product_name or brand_name:
        context = f"Product Context: {product_name or ''} by {brand_name or ''}\n"

    prompt = f"""
    You are an expert food label analyst. Below is the OCR text extracted from the back packet of a food product.
    This text might be noisy, incomplete, or mixed with other text.
    {context}
    
    Your task is to identify the "Ingredients" list, clean the text, and reconstruct it into a structured array of individual ingredients.
    
    OCR Text:
    {ocr_text}
    
    Return a valid JSON array of strings. Each string should be a single ingredient.
    Do not return any markdown formatting outside of the JSON array. Output ONLY the JSON array.
    """
    try:
        logger.info("Calling Gemini for ingredient reconstruction...")
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        text_response = response.text.replace('```json', '').replace('```', '').strip()
        ingredients = json.loads(text_response)
        if isinstance(ingredients, list):
            logger.info("Gemini ingredient reconstruction completed.")
            return ingredients
            
        logger.warning(f"Unexpected response type from Gemini: {type(ingredients)}")
        return []
    except Exception as e:
        logger.error(f"Error reconstructing ingredients: {e}", exc_info=True)
        return []

def simplify_ingredients(ingredients: list[str]) -> list[dict]:
    """
    Uses Gemini to simplify ingredients, providing simple explanations and risk levels.
    """
    client = get_gemini_client()
    ingredients_str = json.dumps(ingredients)
    
    prompt = f"""
    You are an expert food scientist and nutritionist. I have a list of ingredients from a food product.
    For each ingredient, I need:
    1. The common name or chemical name.
    2. A simple English explanation of its purpose (max 1 sentence).
    3. A risk level associated with its consumption: "Low", "Moderate", or "High".
    
    Ingredients:
    {ingredients_str}
    
    Return a valid JSON array of objects, where each object has the keys: "ingredient", "simplified_explanation", "risk_level".
    Do not return any markdown formatting outside of the JSON array. Output ONLY the JSON array.
    """
    try:
        logger.info("Calling Gemini to simplify ingredients...")
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        text_response = response.text.replace('```json', '').replace('```', '').strip()
        simplified = json.loads(text_response)
        if isinstance(simplified, list):
            logger.info("Gemini ingredient simplification completed.")
            return simplified
            
        logger.warning(f"Unexpected response type from Gemini: {type(simplified)}")
        return []
    except Exception as e:
        logger.error(f"Error simplifying ingredients: {e}", exc_info=True)
        return []

def extract_nutrition_values(ocr_text: str) -> dict:
    """
    Uses Gemini to extract standard nutrition values based on back packet OCR text.
    """
    client = get_gemini_client()
    
    prompt = f"""
    You are an expert food label analyst. Extract nutritional values from the following OCR text from a food package's back label.
    Extract values for common nutrients like Energy, Protein, Carbohydrates, Total Sugars, Added Sugars, Total Fat, Saturated Fat, Trans Fat, Sodium, etc., along with their units (e.g., "10g", "50kcal").
    
    OCR Text:
    {ocr_text}
    
    Return a valid JSON object where keys are the nutrient names (e.g., "Total Sugars") and values are the amounts as strings (e.g., "15g").
    If no nutritional table is found, return an empty JSON object {{}}.
    Do not return any markdown formatting outside of the JSON object. Output ONLY the JSON object.
    """
    try:
        logger.info("Calling Gemini to extract nutritional values...")
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        text_response = response.text.replace('```json', '').replace('```', '').strip()
        nutrition = json.loads(text_response)
        if isinstance(nutrition, dict):
            logger.info("Gemini nutritional extraction completed.")
            return nutrition
            
        logger.warning(f"Unexpected response type from Gemini: {type(nutrition)}")
        return {}
    except Exception as e:
        logger.error(f"Error extracting nutrition: {e}", exc_info=True)
        return {}
