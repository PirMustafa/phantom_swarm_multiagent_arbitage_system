"""API schemas."""
from pydantic import BaseModel
from typing import Optional, List


class CandidateResponse(BaseModel):
    id: int
    amazon_title: str
    amazon_price: float
    amazon_url: str
    ebay_title: str
    ebay_price: float
    ebay_url: str
    gross_margin: float
    roi_percent: float
    currency: str
    social_score: int
    human_decision: Optional[str] = None
