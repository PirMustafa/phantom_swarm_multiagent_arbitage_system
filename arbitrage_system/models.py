"""Pydantic data models for the arbitrage system."""
from datetime import datetime
from typing import Optional, List, Dict, TypedDict, Any
from pydantic import BaseModel, Field
from marketplace import MarketplaceConfig


# ===== Product Models =====

class AmazonProduct(BaseModel):
    """Amazon product information."""
    title: str
    price: float
    currency: str
    rating: float
    review_count: int
    url: str
    shipping_cost: float = 0.0
    asin: str
    image_url: str
    availability: str = "In Stock"
    marketplace: str
    created_at: datetime = Field(default_factory=datetime.now)


class EbayListing(BaseModel):
    """eBay listing information with demand metrics."""
    title: str
    price: float
    currency: str
    
    # Demand Metrics
    sold_count: int  # Total sold in last 30 days
    active_sellers: int  # Total active listings
    listings_with_sales: int  # Sellers who made >= 1 sale
    average_sold_price: float  # Avg price from completed listings
    str_percent: float  # Sell-Through Rate: (sold / active) * 100
    success_percent: float  # (listings_with_sales / active_sellers) * 100
    
    url: str
    shipping_cost: float = 0.0
    condition: str = "New"
    listing_type: str = "Buy It Now"
    marketplace: str
    created_at: datetime = Field(default_factory=datetime.now)


# ===== Sentiment Models (Simplified for Risk Detection) =====

class SentimentSnippet(BaseModel):
    """Individual search snippet with sentiment."""
    source: str  # "reddit", "twitter", "web", "duckduckgo"
    text: str
    language: str = "en"
    sentiment_label: str = "neutral"  # "positive", "negative", "neutral"
    confidence: float = 0.0
    url: str = ""


class RiskAnalysis(BaseModel):
    """Simplified risk-focused sentiment analysis."""
    snippets: List[SentimentSnippet] = []
    red_flags: List[str] = []  # e.g., ["scam mentions", "defect reports"]
    scam_mentions: int = 0
    defect_mentions: int = 0
    refund_complaints: int = 0
    is_risky: bool = False  # True if red_flags > 2


class SentimentResult(BaseModel):
    """Full sentiment analysis result (legacy, for backward compatibility)."""
    snippets: List[SentimentSnippet] = []
    social_score: int = -1  # 0-100, -1 means unknown
    positive_ratio: float = 0.0
    concern_flags: List[str] = []
    key_positives: List[str] = []
    key_concerns: List[str] = []
    purchase_intent_signals: int = 0
    defect_signals: int = 0
    trending: bool = False


# ===== Candidate Product =====

class CandidateProduct(BaseModel):
    """Complete candidate for arbitrage with all enriched data."""
    id: Optional[int] = None
    
    # eBay-first strategy: eBay is source, Amazon is target
    ebay: EbayListing
    amazon: AmazonProduct
    
    gross_margin: float
    roi_percent: float
    currency: str
    marketplace: str
    
    # Risk validation (Agent B - Hybrid)
    risk_analysis: Optional[RiskAnalysis] = None
    
    # Legacy sentiment (optional)
    sentiment: Optional[SentimentResult] = None
    
    human_decision: Optional[str] = None  # "Approved", "Rejected", None
    rejection_reason: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    
    def to_db_row(self) -> dict:
        """Convert to database row format."""
        return {
            "id": self.id,
            # eBay (source)
            "ebay_title": self.ebay.title,
            "ebay_price": self.ebay.price,
            "ebay_url": self.ebay.url,
            "ebay_sold_count": self.ebay.sold_count,
            "ebay_str_percent": self.ebay.str_percent,
            "ebay_success_percent": self.ebay.success_percent,
            # Amazon (target)
            "amazon_title": self.amazon.title,
            "amazon_price": self.amazon.price,
            "amazon_url": self.amazon.url,
            "amazon_asin": self.amazon.asin,
            "amazon_image_url": self.amazon.image_url,
            "amazon_rating": self.amazon.rating,
            # Metrics
            "gross_margin": self.gross_margin,
            "roi_percent": self.roi_percent,
            "currency": self.currency,
            "marketplace": self.marketplace,
            # Risk flags
            "risk_flags": ",".join(self.risk_analysis.red_flags) if self.risk_analysis else "",
            "is_risky": self.risk_analysis.is_risky if self.risk_analysis else False,
            # Human decision
            "human_decision": self.human_decision,
            "rejection_reason": self.rejection_reason,
            "created_at": self.created_at.isoformat()
        }


# ===== Filter Configuration =====

class FilterThresholds(BaseModel):
    """Configurable filter thresholds."""
    # Demand-based thresholds
    min_str_percent: float = 300.0  # Sell-Through Rate > 300%
    min_success_percent: float = 50.0  # Success ratio > 50%
    min_price_advantage: float = 0.30  # Amazon must be 30% cheaper
    min_sold_30_days: int = 10  # Minimum demand signal
    
    # Legacy (may still be useful)
    min_rating: float = 4.0
    max_risk_flags: int = 2  # Reject if > 2 red flags


# ===== Health Monitoring =====

class HealthStatus(BaseModel):
    """Health status for a specific tool."""
    tool_name: str
    status: str  # "healthy", "degraded", "circuit_open"
    failures: int = 0
    last_error: Optional[str] = None
    products_affected: int = 0
    last_success: Optional[datetime] = None
    last_failure: Optional[datetime] = None


# ===== Optimization Report =====

class OptimizationPattern(BaseModel):
    """Pattern identified by the analyst agent."""
    observation: str
    confidence: float
    affected_field: str


class OptimizationReport(BaseModel):
    """Agent C output with learning insights."""
    run_id: str
    approved_count: int
    rejected_count: int
    patterns: List[OptimizationPattern] = []
    suggested_rules: Dict[str, Any] = {}
    summary: str = ""
    confidence: float = 0.0
    created_at: datetime = Field(default_factory=datetime.now)
    
    def to_db_row(self) -> dict:
        """Convert to database row format."""
        return {
            "run_id": self.run_id,
            "approved_count": self.approved_count,
            "rejected_count": self.rejected_count,
            "patterns": str(self.patterns),
            "suggested_rules": str(self.suggested_rules),
            "summary": self.summary,
            "confidence": self.confidence,
            "created_at": self.created_at.isoformat()
        }


# ===== LangGraph State =====

class ArbitrageState(TypedDict):
    """State passed through the LangGraph pipeline."""
    run_id: str
    category: str
    marketplace: MarketplaceConfig
    thresholds: FilterThresholds
    candidates: List[CandidateProduct]
    health_statuses: List[HealthStatus]
    report: Optional[OptimizationReport]
    errors: List[str]


# ===== Scraping Configuration =====

class ScrapingConfig(BaseModel):
    """Per-source scraping configuration."""
    max_pages: int = 3
    min_rating: float = 4.0
    delay_min: float = 1.5
    delay_max: float = 4.5
    timeout_seconds: int = 30
