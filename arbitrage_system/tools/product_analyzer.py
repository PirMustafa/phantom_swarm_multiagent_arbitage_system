"""
Comprehensive product analysis across marketplaces and social media.

This module provides on-demand product evaluation using 5 advanced strategies:
1. Competition Saturation - Avoid oversaturated markets
2. Liquidity Score - Find fast-moving products
3. Margin Sustainability - Predict margin erosion
4. Hidden Gem Detection - Find low-competition opportunities
5. Fast Cash Formula - Quick turnover optimization
"""

import asyncio
from typing import Optional, List
from dataclasses import dataclass
from datetime import datetime

from models import AmazonProduct, EbayListing, MarketplaceConfig
from utils.logger import get_logger
from playwright.async_api import Page

logger = get_logger(__name__)


# ==================== Data Models ====================

@dataclass
class SocialTrendData:
    """Social media trend analysis for a product."""
    platform: str  #"twitter", "reddit", "tiktok", "youtube"
    mention_count: int
    positive_mentions: int
    negative_mentions: int
    sentiment_score: float  # 0-100
    purchase_intent_signals: int  # "where to buy", "link in bio"
    viral_indicators: List[str]  # hashtags, view counts
    trend_direction: str  # "Rising", "Stable", "Falling"


@dataclass
class CompetitionAnalysis:
    """Competition saturation metrics."""
    total_sellers: int
    top_10_sellers_share: float  # % of sales by top 10
    price_variance: float  # std dev
    saturation_score: int  # 0-100 (lower = better)
    verdict: str  # "Good Entry", "Moderate", "Avoid"
    reason: str


@dataclass
class LiquidityMetrics:
    """Speed to cash metrics."""
    avg_listing_duration_days: float
    weekly_turnover_rate: float  #% of inventory sold weekly
    liquidity_score: int  # 0-100 (higher = faster)
    estimated_days_to_sell: int


@dataclass
class MarginSustainability:
    """Margin erosion prediction."""
    current_margin_percent: float
    price_trend_30d: float  # % change
    sustainability_score: int  # 0-100
    verdict: str  # "Sustainable", "At Risk"
    warnings: List[str]


@dataclass
class ProductAnalysis:
    """Complete product analysis report."""
    product_name: str
    timestamp: datetime
    
    # Marketplace data
    amazon_data: Optional[AmazonProduct]
    ebay_data: Optional[EbayListing]
    walmart_price: Optional[float]
    
    # Social media trends
    twitter_trends: Optional[SocialTrendData]
    reddit_trends: Optional[SocialTrendData]
    tiktok_trends: Optional[SocialTrendData]
    youtube_trends: Optional[SocialTrendData]
    
    # Advanced metrics
    competition_analysis: CompetitionAnalysis
    liquidity_metrics: LiquidityMetrics
    margin_sustainability: MarginSustainability
    
    # Composite scores
    demand_score: int  # 0-100 (marketplace-based)
    profit_potential: int  # 0-100
    social_trend_score: int  # 0-100
    quality_score: int  # 0-100
    composite_score: int  # 0-100 (weighted)
    
    # Recommendation
    is_hidden_gem: bool
    is_fast_cash: bool
    recommendation: str  # "Strong Buy", "Good", "Neutral", "Avoid"
    reasoning: str
    weekly_profit_potential: float
    estimated_margin_per_unit: float


# ==================== Strategy 1: Competition Saturation ====================

def calculate_competition_saturation(
    total_sellers: int,
    top_10_sellers_share: float = 50.0,
    price_variance: float = 0.15
) -> CompetitionAnalysis:
    """
    Saturation Score (0-100, lower = better for new sellers):
    - 0-30: LOW COMPETITION (good entry point)
    - 31-60: MODERATE (winnable with good pricing)
    - 61-100: HIGH SATURATION (avoid - price war)
    """
    # Base saturation from seller count
    if total_sellers < 10:
        base_score = 10
    elif total_sellers < 50:
        base_score = 30
    elif total_sellers < 200:
        base_score = 60
    else:
        base_score = 90
    
    # Adjust for market concentration
    if top_10_sellers_share > 80:
        base_score += 20  # Monopolized
    elif top_10_sellers_share < 40:
        base_score -= 15  # Fragmented - opportunity
    
    # Price variance indicator
    if price_variance > 0.25:
        base_score -= 10  # Differentiation possible
    
    saturation_score = min(100, max(0, base_score))
    
    # Verdict
    if saturation_score < 30:
        verdict = "Good Entry"
        reason = "🟢 Low competition - early market entry opportunity"
    elif saturation_score < 60:
        verdict = "Moderate"
        reason = "🟡 Moderate competition - winnable with good strategy"
    else:
        verdict = "Avoid"
        reason = "🔴 Oversaturated - price war likely, avoid"
    
    return CompetitionAnalysis(
        total_sellers=total_sellers,
        top_10_sellers_share=top_10_sellers_share,
        price_variance=price_variance,
        saturation_score=saturation_score,
        verdict=verdict,
        reason=reason
    )


# ==================== Strategy 2: Liquidity Score ====================

def calculate_liquidity_score(
    ebay_sold_last_7d: int,
    ebay_active_listings: int,
    amazon_stock_status: str = "in stock"
) -> LiquidityMetrics:
    """
    Liquidity Score (0-100, higher = faster cash):
    - 80-100: Sells in 1-3 days (EXCELLENT)
    - 60-79: Sells in 4-7 days (GOOD)
    - 40-59: Sells in 8-14 days (SLOW)
    - 0-39: Sells in 15+ days (AVOID)
    """
    # Calculate turnover rate
    weekly_turnover_rate = (ebay_sold_last_7d / ebay_active_listings * 100) if ebay_active_listings > 0 else 0
    
    # Score based on turnover
    if weekly_turnover_rate > 50:  # 50%+ inventory moves weekly
        score = 90
        days_to_sell = 2
    elif weekly_turnover_rate > 25:
        score = 70
        days_to_sell = 5
    elif weekly_turnover_rate > 10:
        score = 50
        days_to_sell = 10
    else:
        score = 20
        days_to_sell = 20
    
    # Bonus for Amazon low stock
    if amazon_stock_status == "low stock":
        score += 10
    
    return LiquidityMetrics(
        avg_listing_duration_days=days_to_sell,
        weekly_turnover_rate=weekly_turnover_rate,
        liquidity_score=min(100, score),
        estimated_days_to_sell=days_to_sell
    )


# ==================== Strategy 3: Margin Sustainability ====================

def calculate_margin_sustainability(
    current_margin_percent: float,
    price_trend_30d: float = 0.0,
    barrier_to_entry: str = "medium",
    has_differentiation: bool = False
) -> MarginSustainability:
    """
    Predicts if current margins will hold.
    
    Red Flags:
    - Falling prices (-10%+ last month)
    - Low barrier to entry
    - Commodity product (no differentiation)
    """
    sustainability_score = 100
    warnings = []
    
    # Price erosion check
    if price_trend_30d < -10:
        sustainability_score -= 40
        warnings.append("⚠️ Prices falling -10%+ (race to bottom)")
    elif price_trend_30d < -5:
        sustainability_score -= 20
        warnings.append("⚠️ Prices declining")
    
    # Barrier to entry
    if barrier_to_entry == "low":
        sustainability_score -= 20
        warnings.append("⚠️ Easy for competitors to enter")
    
    # Differentiation
    if not has_differentiation:
        sustainability_score -= 15
        warnings.append("⚠️ Commodity product - no moat")
    
    # Current margin buffer
    if current_margin_percent < 20:
        sustainability_score -= 25
        warnings.append("⚠️ Thin margins - no cushion")
    
    verdict = "Sustainable" if sustainability_score > 60 else "At Risk"
    
    return MarginSustainability(
        current_margin_percent=current_margin_percent,
        price_trend_30d=price_trend_30d,
        sustainability_score=max(0, sustainability_score),
        verdict=verdict,
        warnings=warnings
    )


# ==================== Strategy 4: Hidden Gem Detection ====================

def detect_hidden_gem(
    demand_score: int,
    competition_saturation: int,
    social_trend_score: int,
    quality_score: int,
    liquidity_score: int
) -> bool:
    """
    Hidden Gem = High demand + Low competition + Not trending
    
    Perfect Profile:
    - Demand 60-80 (good but not crazy)
    - Saturation < 40 (few sellers)
    - Social < 60 (not viral = not crowded)
    - Quality > 70 (reliable product)
    - Liquidity > 60 (sells fast)
    """
    return (
        60 <= demand_score <= 80 and
        competition_saturation < 40 and
        social_trend_score < 60 and
        quality_score > 70 and
        liquidity_score > 60
    )


# ==================== Strategy 5: Fast Cash Formula ====================

def calculate_fast_cash_score(
    liquidity_score: int,
    margin_dollars: float,
    competition_saturation: int,
    estimated_sales_per_week: int
) -> tuple[bool, float]:
    """
    Fast Cash = Velocity × Margin × Low Competition
    
    Criteria:
    - Sell in <7 days (liquidity >= 60)
    - Net $8+ per unit
    - Can sell 5+ units/week
    - Competition < 50
    """
    meets_liquidity = liquidity_score >= 60
    meets_margin = margin_dollars >= 8
    meets_volume = estimated_sales_per_week >= 5
    meets_competition = competition_saturation < 50
    
    is_fast_cash = meets_liquidity and meets_margin and meets_volume and meets_competition
    weekly_potential = margin_dollars * estimated_sales_per_week if is_fast_cash else 0
    
    return is_fast_cash, weekly_potential


# ==================== Composite Evaluation ====================

def generate_final_recommendation(
    analysis: ProductAnalysis
) -> tuple[str, str]:
    """
    Multi-strategy recommendation engine.
    
    Priority:
    1. Hidden Gem (best)
    2. Fast Cash
    3. Low saturation + good liquidity
    4. Sustainable margins
    5. High saturation (avoid)
    6. Slow liquidity (avoid)
    """
    comp = analysis.competition_analysis
    liq = analysis.liquidity_metrics
    margin_sust = analysis.margin_sustainability
    
    # 1. Hidden Gem (BEST)
    if analysis.is_hidden_gem:
        return "💎 STRONG BUY", "Hidden Gem: strong fundamentals, low competition, fast sales"
    
    # 2. Fast Cash
    if analysis.is_fast_cash:
        return "💰 GOOD BUY", f"Fast Cash: ${analysis.weekly_profit_potential:.0f}/week potential"
    
    # 3. Low saturation + good liquidity
    if comp.saturation_score < 40 and liq.liquidity_score > 60:
        return "✅ GOOD", "Low competition, sells quickly"
    
    # 4. Sustainable margins
    if margin_sust.sustainability_score > 70 and liq.liquidity_score > 50:
        return "✅ GOOD", "Sustainable margins, decent velocity"
    
    # 5. High saturation (AVOID)
    if comp.saturation_score > 70:
        return "❌ AVOID", "Oversaturated market - price war risk"
    
    # 6. Slow liquidity (AVOID)
    if liq.liquidity_score < 40:
        return "❌ AVOID", "Takes too long to sell - capital trap"
    
    # 7. Margin erosion
    if margin_sust.sustainability_score < 40:
        return "⚠️ RISKY", "Margins declining, competition increasing"
    
    return "🟡 NEUTRAL", "Test with small batch"


# ==================== Main Analysis Function ====================

async def analyze_product(
    product_name: str,
    marketplace: MarketplaceConfig,
    page: Page
) -> ProductAnalysis:
    """
    Comprehensive product analysis using REAL marketplace data.

    Steps:
    1. Search eBay for sold / active listings  → demand metrics
    2. Search Amazon for the same product      → price + rating
    3. Compute competition, liquidity, margin sustainability
    4. Detect Hidden Gem / Fast Cash patterns
    5. Generate final recommendation
    """
    from tools.ebay_scraper import scrape_ebay_with_zik_metrics
    from tools.amazon_matcher import find_amazon_match

    logger.info(f"Analyzing product: {product_name}")

    # ---------- 1. eBay demand data ----------
    ebay_data: Optional[EbayListing] = None
    try:
        ebay_results = await scrape_ebay_with_zik_metrics(
            keyword=product_name,
            marketplace=marketplace,
            page=page,
            min_sold=1,  # low threshold so we still get data
        )
        if ebay_results:
            ebay_data = ebay_results[0]  # best match
            logger.info(f"eBay data: STR={ebay_data.str_percent:.1f}%, sold={ebay_data.sold_count}")
    except Exception as e:
        logger.warning(f"eBay scrape failed: {e}")

    # ---------- 2. Amazon match ----------
    amazon_data: Optional[AmazonProduct] = None
    try:
        # Create a fresh page for Amazon to avoid eBay cookie contamination
        browser_ctx = page.context
        amazon_page = await browser_ctx.new_page()
        try:
            amazon_data = await find_amazon_match(
                product_title=product_name,
                marketplace=marketplace,
                page=amazon_page,
                min_similarity=0.4,
            )
            if amazon_data:
                logger.info(f"Amazon match: {amazon_data.title[:50]} @ ${amazon_data.price}")
        finally:
            await amazon_page.close()
    except Exception as e:
        logger.warning(f"Amazon match failed: {e}")

    # ---------- 3. Derive scores from real data ----------

    # Demand score  (0-100) based on sell-through rate
    if ebay_data and ebay_data.str_percent > 0:
        demand_score = min(100, int(ebay_data.str_percent / 5))  # 500% STR → 100
    else:
        demand_score = 30  # unknown

    # Quality score from Amazon rating
    if amazon_data and amazon_data.rating > 0:
        quality_score = int(amazon_data.rating * 20)  # 5.0 → 100
    else:
        quality_score = 50

    # Profit potential
    if amazon_data and ebay_data:
        ebay_sell_price = ebay_data.average_sold_price or ebay_data.price
        margin_pct = ((ebay_sell_price - amazon_data.price) / amazon_data.price * 100) if amazon_data.price else 0
        profit_potential = min(100, max(0, int(margin_pct * 1.5)))
        margin_dollars = ebay_sell_price * marketplace.ebay_fee_factor - amazon_data.price
    else:
        profit_potential = 40
        margin_dollars = 0.0
        margin_pct = 0.0

    # Social trend score — placeholder (no API key yet)
    social_trend_score = 50

    # Competition
    total_sellers = ebay_data.active_sellers if ebay_data else 100
    competition = calculate_competition_saturation(total_sellers)

    # Liquidity
    sold_7d = int(ebay_data.sold_count / 4) if ebay_data else 5  # rough weekly estimate
    active_count = ebay_data.active_sellers if ebay_data else 100
    liquidity = calculate_liquidity_score(sold_7d, active_count)

    # Margin sustainability
    margin_sust = calculate_margin_sustainability(
        current_margin_percent=margin_pct if margin_pct else 20.0,
        price_trend_30d=0.0,  # need historical data for real trend
    )

    # Composite
    composite_score = int((demand_score + profit_potential + quality_score + liquidity.liquidity_score) / 4)

    # Hidden Gem detection
    is_hidden_gem = detect_hidden_gem(
        demand_score, competition.saturation_score,
        social_trend_score, quality_score, liquidity.liquidity_score,
    )

    # Fast Cash
    estimated_weekly_sales = max(1, sold_7d)
    is_fast_cash, weekly_profit = calculate_fast_cash_score(
        liquidity.liquidity_score, margin_dollars,
        competition.saturation_score, estimated_weekly_sales,
    )

    # Build analysis
    analysis = ProductAnalysis(
        product_name=product_name,
        timestamp=datetime.now(),
        amazon_data=amazon_data,
        ebay_data=ebay_data,
        walmart_price=None,
        twitter_trends=None,
        reddit_trends=None,
        tiktok_trends=None,
        youtube_trends=None,
        competition_analysis=competition,
        liquidity_metrics=liquidity,
        margin_sustainability=margin_sust,
        demand_score=demand_score,
        profit_potential=profit_potential,
        social_trend_score=social_trend_score,
        quality_score=quality_score,
        composite_score=composite_score,
        is_hidden_gem=is_hidden_gem,
        is_fast_cash=is_fast_cash,
        recommendation="",
        reasoning="",
        weekly_profit_potential=weekly_profit,
        estimated_margin_per_unit=margin_dollars,
    )

    analysis.recommendation, analysis.reasoning = generate_final_recommendation(analysis)

    logger.info(f"Analysis complete: {analysis.recommendation}")
    return analysis
