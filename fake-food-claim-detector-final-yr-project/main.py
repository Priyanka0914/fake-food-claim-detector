from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
import io
import logging

# Setup Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s")
logger = logging.getLogger(__name__)

from models import AnalysisResponse, AnalyzeRequest
from services.ocr_service import extract_text_from_image
from services.llm_service import (
    clean_and_extract_claims,
    clean_and_reconstruct_ingredients,
    simplify_ingredients,
    extract_nutrition_values
)
from services.verification_service import (
    verify_claims_with_llm,
    generate_nutritional_insights,
    check_regulatory_compliance,
    calculate_overall_risk_score
)

app = FastAPI(title="Fake Food Claim Detector API")

# Setup CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust this in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount the frontend directory to serve static files (CSS, JS)
app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/")
async def serve_frontend():
    return FileResponse("frontend/index.html")

@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_food_label(
    front_image: UploadFile = File(...),
    back_image: UploadFile = File(...),
    product_name: str = Form(None),
    brand_name: str = Form(None)
):
    try:
        logger.info("=== Starting New Analysis Request ===")
        if product_name or brand_name:
            logger.info(f"Target: {brand_name or 'Unknown Brand'} - {product_name or 'Unknown Product'}")
            
        # Load images
        logger.info("Reading image files into memory...")
        front_img_bytes = await front_image.read()
        back_img_bytes = await back_image.read()
        
        front_img = Image.open(io.BytesIO(front_img_bytes))
        back_img = Image.open(io.BytesIO(back_img_bytes))
        
        # 1. OCR Extraction
        logger.info("Step 1/7: Extracting OCR text from images...")
        front_ocr_text = extract_text_from_image(front_img)
        back_ocr_text = extract_text_from_image(back_img)
        
        if not front_ocr_text and not back_ocr_text:
            logger.error("OCR Failed: No text extracted from either image.")
            raise HTTPException(status_code=400, detail="Could not extract any text from the provided images.")
        
        logger.info(f"OCR extracted {len(front_ocr_text)} chars from front, {len(back_ocr_text)} chars from back.")
        
        # 2. Extract Claims from Front
        logger.info("Step 2/7: Extracting marketing claims from front text via LLM...")
        claims = clean_and_extract_claims(front_ocr_text)
        logger.info(f"Found {len(claims)} marketing claims.")
        
        # 3. Extract and Simplify Ingredients from Back
        logger.info("Step 3/7: Reconstructing and simplifying ingredients from back text via LLM...")
        raw_ingredients = clean_and_reconstruct_ingredients(back_ocr_text, product_name, brand_name)
        simplified_ingredients = simplify_ingredients(raw_ingredients)
        logger.info(f"Reconstructed {len(raw_ingredients)} raw ingredients, simplified to {len(simplified_ingredients)} items.")
        
        # 4. Extract Nutrition Values
        logger.info("Step 4/7: Extracting nutritional values from back text via LLM...")
        nutrition_values = extract_nutrition_values(back_ocr_text)
        logger.info(f"Extracted {len(nutrition_values.keys())} nutritional data points.")
        
        # 5. Verify Claims
        logger.info("Step 5/7: Verifying claims against ingredients and nutrition...")
        claim_verifications = verify_claims_with_llm(claims, simplified_ingredients, nutrition_values)
        
        # 6. Generate Nutritional Insights
        logger.info("Step 6/7: Generating nutritional insights...")
        insights = generate_nutritional_insights(nutrition_values)
        
        # 6.5 FSSAI & WHO Compliance Check
        logger.info("Step 6.5/7: Evaluating FSSAI and WHO Compliance...")
        compliance = check_regulatory_compliance(simplified_ingredients, nutrition_values, claims)
        
        # 7. Calculate Risk and Summary
        logger.info("Step 7/7: Calculating overall product risk score...")
        risk, summary = calculate_overall_risk_score(simplified_ingredients, claim_verifications, insights)
        logger.info(f"Final Risk Designation: {risk}")
        
        # Build Response
        logger.info("=== Analysis Completed Successfully ===")
        response = AnalysisResponse(
            product_name=product_name,
            brand_name=brand_name,
            claims_detected=claims,
            claim_verification=claim_verifications,
            ingredients_raw=raw_ingredients,
            ingredients_simplified=simplified_ingredients,
            nutrition_values=nutrition_values,
            nutritional_insights=insights.insight_text,
            compliance_checks=compliance,
            overall_risk_score=risk,
            summary=summary
        )
        
        return response

    except HTTPException as http_exc:
        # Re-raise HTTP exceptions (like 400 Bad Request) directly so they aren't masked as 500s
        logger.warning(f"HTTP Exception raised: {http_exc.detail}")
        raise http_exc
    except Exception as e:
        logger.error(f"Error processing pipeline: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred while processing the images.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
