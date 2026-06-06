import json
from models import ClaimVerification, NutritionInsights, ComplianceCheck
from services.llm_service import get_gemini_client
import logging

logger = logging.getLogger(__name__)

def verify_claims_with_llm(claims: list[str], simplified_ingredients: list[dict], nutrition: dict) -> list[ClaimVerification]:
    """
    Uses Gemini LLM directly with rule-based thinking (WHO/FSSAI principles) to verify claims against
    the parsed ingredients and nutritional data. This allows for intelligent contradiction detection.
    """
    if not claims:
        return []

    client = get_gemini_client()
    
    ingredients_str = json.dumps(simplified_ingredients)
    nutrition_str = json.dumps(nutrition)
    claims_str = json.dumps(claims)

    prompt = f"""
    You are an expert food regulator (like FSSAI or WHO). Verify each product claim against the ingredient list and nutrition values.
    Look for contradictions.
    For example: 
    - Claim "No Preservatives" but ingredient contains "Sodium Benzoate (E211)" = Contradiction.
    - Claim "Low Fat" but Fat in nutrition table > standard threshold = Misleading.
    - No contradiction found = Verified.

    Context Data:
    - Claims to check: {claims_str}
    - Ingredients: {ingredients_str}
    - Nutrition Values: {nutrition_str}

    Return a valid JSON array of objects. Each object must have these keys:
    - "claim": exact claim string.
    - "status": "Contradiction Detected", "Misleading", or "Verified".
    - "reason": A short 1-2 line explanation.

    Do not return any markdown formatting outside of the JSON array. Output ONLY the JSON array.
    """
    try:
        logger.info(f"Calling Gemini to verify {len(claims)} claims...")
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        text_response = response.text.replace('```json', '').replace('```', '').strip()
        results = json.loads(text_response)
        
        validations = []
        for r in results:
            validations.append(ClaimVerification(**r))
            
        logger.info("Gemini claim verification completed.")
        return validations
    except Exception as e:
        logger.error(f"Error during claim verification: {e}", exc_info=True)
        return []

def generate_nutritional_insights(nutrition: dict) -> NutritionInsights:
    """
    Provides insights based on parsed nutrition table values using LLM or rule-based heuristics.
    For robustness on variable strings ("10g", "15 %"), we use an LLM approach to normalize and evaluate thresholds.
    """
    client = get_gemini_client()
    nutrition_str = json.dumps(nutrition)

    prompt = f"""
    You are an expert nutritionist. Analyze these nutrition values from a food label and generate insights based on WHO/FSSAI general guidelines.
    Determine if the product is High Sugar, High Sodium, or High Fat (relative to standard serving sizes or per 100g, if deducible).
    Determine if there is a healthy product indication.

    Nutrition Data:
    {nutrition_str}

    Return a valid JSON object with these exact bool keys (set to true or false depending on analysis):
    - "high_sugar_warning"
    - "high_sodium_warning"
    - "high_fat_warning"
    - "healthy_product_indication"
    And a string key:
    - "insight_text": A 1-2 sentence overall summary (e.g. "This product is high in added sugars and may not be suitable for daily consumption.")

    Do not return any markdown formatting outside of the JSON object. Output ONLY the JSON object.
    """
    try:
        logger.info("Calling Gemini to generate nutritional insights...")
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        text_response = response.text.replace('```json', '').replace('```', '').strip()
        data = json.loads(text_response)
        logger.info("Gemini nutritional insights generation completed.")
        return NutritionInsights(**data)
    except Exception as e:
        logger.error(f"Error generating insights: {e}", exc_info=True)
        return NutritionInsights(insight_text="Unable to generate accurate insights from the provided nutrition data.")

def check_regulatory_compliance(ingredients: list[dict], nutrition: dict, claims: list[str]) -> list[ComplianceCheck]:
    """
    Evaluates the product against general FSSAI and WHO guidelines.
    """
    client = get_gemini_client()
    ingredients_str = json.dumps(ingredients)
    nutrition_str = json.dumps(nutrition)
    claims_str = json.dumps(claims)

    prompt = f"""
    You are an expert food regulator evaluating a product based on World Health Organization (WHO) and Food Safety and Standards Authority of India (FSSAI) guidelines.
    
    Product Data:
    - Claims: {claims_str}
    - Ingredients: {ingredients_str}
    - Nutrition Table: {nutrition_str}
    
    Evaluate the product and provide two distinct assessments: one for FSSAI and one for WHO.
    Consider thresholds for daily sugar, sodium limits, safe food additives, E-numbers, and mandatory warning labels relative to standard 100g/serving sizes.
    
    Return a valid JSON array exactly like this format:
    [
        {{
            "authority": "FSSAI",
            "is_compliant": true/false,
            "status": "Warning",
            "explanation": "A concise explanation of why it passes or fails FSSAI rules."
        }},
        {{
            "authority": "WHO",
            "is_compliant": true/false,
            "status": "Non-Compliant",
            "explanation": "A concise explanation of why it passes or fails WHO guidelines."
        }}
    ]
    
    "status" can be exactly one of: "Compliant", "Non-Compliant", or "Warning".
    Do not return any markdown formatting outside of the JSON array. Output ONLY the JSON array.
    """
    try:
        logger.info("Calling Gemini for FSSAI and WHO Compliance Check...")
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        text_response = response.text.replace('```json', '').replace('```', '').strip()
        results = json.loads(text_response)
        
        compliances = []
        for r in results:
            compliances.append(ComplianceCheck(**r))
            
        logger.info("Gemini Regulatory Compliance Check completed.")
        return compliances
    except Exception as e:
        logger.error(f"Error during compliance check: {e}", exc_info=True)
        return []

def calculate_overall_risk_score(simplified_ingredients: list[dict], verifications: list[ClaimVerification], insights: NutritionInsights) -> tuple[str, str]:
    """
    Calculates an 'Overall Risk Score' (Low, Moderate, High) based on all extracted data.
    Also returns a short final summary.
    """
    risk = "Low"
    issues = []

    # Check high risk ingredients
    high_risk_ingredients = [i['ingredient'] for i in simplified_ingredients if i.get('risk_level', '').lower() == 'high']
    if high_risk_ingredients:
        risk = "High"
        issues.append("Contains high-risk ingredients.")

    # Check contradictions
    contradictions = [v.claim for v in verifications if "contradiction" in v.status.lower() or "misleading" in v.status.lower()]
    if contradictions:
        risk = "High"
        issues.append("Contains misleading or contradictory claims.")

    # Check nutrition warnings
    if getattr(insights, 'high_sugar_warning', False) or getattr(insights, 'high_sodium_warning', False) or getattr(insights, 'high_fat_warning', False):
        if risk != "High":
            risk = "Moderate"
        issues.append("High levels of sugar, sodium, or fat.")

    if not issues:
        summary = "This product appears to be generally aligned with its claims and has a relatively clean ingredient profile."
    else:
        summary = f"Exercise caution: {', '.join(issues)}"
    
    return risk, summary

