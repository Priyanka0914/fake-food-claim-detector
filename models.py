from pydantic import BaseModel
from typing import List, Optional, Dict

class ClaimVerification(BaseModel):
    claim: str
    status: str # e.g. "Contradiction Detected", "Verified", "Misleading"
    reason: str

class IngredientSimplified(BaseModel):
    ingredient: str
    simplified_explanation: str
    risk_level: str # "Low", "Moderate", "High"

class NutritionInsights(BaseModel):
    high_sugar_warning: Optional[bool] = None
    high_sodium_warning: Optional[bool] = None
    high_fat_warning: Optional[bool] = None
    healthy_product_indication: Optional[bool] = None
    insight_text: str

class ComplianceCheck(BaseModel):
    authority: str
    is_compliant: bool
    status: str
    explanation: str

class AnalysisResponse(BaseModel):
    product_name: Optional[str] = None
    brand_name: Optional[str] = None
    claims_detected: List[str]
    claim_verification: List[ClaimVerification]
    ingredients_raw: List[str]
    ingredients_simplified: List[IngredientSimplified]
    nutrition_values: Dict[str, str]
    nutritional_insights: str
    compliance_checks: List[ComplianceCheck]
    overall_risk_score: str
    summary: str

class AnalyzeRequest(BaseModel):
    product_name: Optional[str] = None
    brand_name: Optional[str] = None
