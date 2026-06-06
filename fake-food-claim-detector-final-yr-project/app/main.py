from fastapi import FastAPI, File, UploadFile, Form
import pytesseract
import cv2
import numpy as np
import re
import requests

app = FastAPI()


# ==================================================
# IMAGE PREPROCESSING
# ==================================================

def preprocess_image(contents):

    nparr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    # Resize for better OCR
    image = cv2.resize(image, None, fx=2, fy=2)

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)

    _, thresh = cv2.threshold(
        gray, 0, 255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    text = pytesseract.image_to_string(thresh, config="--oem 3 --psm 4")

    # Clean OCR noise
    text = re.sub(r'[^a-zA-Z0-9,%.\n ]+', ' ', text)
    text = re.sub(r'\s+', ' ', text)

    return text.strip()


# ==================================================
# CLAIM EXTRACTION
# ==================================================

def extract_claims(text):

    lower = text.lower()

    strict_claims = [
        "no added preservatives",
        "no added artificial flavours",
        "no added artificial flavors",
        "rich in vitamin c",
        "rich in calcium",
        "rich in iron",
        "high in protein",
        "low fat",
        "free from preservatives"
    ]

    claims = []

    for phrase in strict_claims:
        if phrase in lower:
            claims.append(phrase.title())

    return list(dict.fromkeys(claims))


# ==================================================
# SMART INGREDIENT EXTRACTION
# ==================================================

def extract_ingredients(text):

    lower = text.lower()
    ingredients = []

    # Common spice/food keywords
    spice_keywords = [
        "turmeric", "chilli", "chili", "coriander",
        "cumin", "mustard", "fenugreek",
        "pepper", "salt", "dal", "garlic",
        "ginger", "onion", "tamarind",
        "cardamom", "clove", "cinnamon"
    ]

    # Remove obvious instruction words
    noise_words = [
        "curry", "preparing", "energy",
        "rda", "dietary", "kcal", "content"
    ]

    # Remove numbers
    cleaned_text = re.sub(r'\d+', '', lower)

    # Split by comma
    parts = cleaned_text.split(",")

    for part in parts:
        item = part.strip()

        if len(item) < 3:
            continue

        # Remove noise words
        if any(noise in item for noise in noise_words):
            continue

        # Keep only if contains spice keyword
        if any(keyword in item for keyword in spice_keywords):

            # Limit phrase length (avoid merged OCR garbage)
            words = item.split()
            if 1 <= len(words) <= 4:
                ingredients.append(item.title())

    return list(dict.fromkeys(ingredients))

# ==================================================
# NUTRITION EXTRACTION
# ==================================================

def extract_nutrition(text):

    nutrition = {}

    patterns = {
        "Energy": r'energy[^0-9]{0,10}(\d+\.?\d*)',
        "Protein": r'protein[^0-9]{0,10}(\d+\.?\d*)',
        "Fat": r'fat[^0-9]{0,10}(\d+\.?\d*)',
        "Sugars": r'sugar[s]?[^0-9]{0,10}(\d+\.?\d*)',
        "Carbohydrate": r'carbohydrate[s]?[^0-9]{0,10}(\d+\.?\d*)',
        "Trans Fat": r'trans fat[^0-9]{0,10}(\d+\.?\d*)'
    }

    lower = text.lower()

    for key, pattern in patterns.items():
        match = re.search(pattern, lower)
        if match:
            nutrition[key] = match.group(1)

    return nutrition


# ==================================================
# LLM FALLBACK (LOCAL OLLAMA)
# ==================================================

def complete_ingredients_with_llm(product_name, brand_name):

    prompt = f"""
    Provide official ingredient list for {brand_name} {product_name} sold in India.
    Return only comma separated ingredient list.
    No explanation.
    """

    try:
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "mistral",
                "prompt": prompt,
                "stream": False
            },
            timeout=60
        )

        result = response.json().get("response", "")

        ingredients = [
            item.strip().title()
            for item in result.split(",")
            if len(item.strip()) > 2
        ]

        return list(dict.fromkeys(ingredients))

    except Exception:
        return []


# ==================================================
# ROUTES
# ==================================================

@app.get("/")
def root():
    return {"message": "Food Claim Detector API Running"}


@app.post("/analyze-front/")
async def analyze_front(file: UploadFile = File(...)):

    contents = await file.read()
    text = preprocess_image(contents)

    claims = extract_claims(text)

    return {
        "cleaned_text": text,
        "extraction": {
            "claims": claims
        }
    }


@app.post("/analyze-back/")
async def analyze_back(
    file: UploadFile = File(...),
    product_name: str = Form(""),
    brand_name: str = Form("")
):

    contents = await file.read()
    text = preprocess_image(contents)

    ingredients = extract_ingredients(text)
    nutrition = extract_nutrition(text)

    source = "OCR"

    # LLM fallback if too few ingredients
    if len(ingredients) < 5 and product_name and brand_name:
        llm_ingredients = complete_ingredients_with_llm(product_name, brand_name)

        if llm_ingredients:
            ingredients = llm_ingredients
            source = "LLM Completed"

    return {
        "cleaned_text": text,
        "extraction": {
            "ingredients": ingredients,
            "nutrition": nutrition,
            "source": source
        }
    }
