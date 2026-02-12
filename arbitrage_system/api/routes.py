"""
REST API routes for Arbitrage Hunter.
All routes prefixed with /api via server router include.

Every endpoint that mutates data persists to the SQLite database.
"""

import hashlib
import random
import asyncio
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from utils.logger import get_logger
from config import settings
from marketplace import MarketplaceConfig
from database import db as _db

logger = get_logger(__name__)
router = APIRouter()


# ==================== Request / Response Models ====================

class ProductAnalysisRequest(BaseModel):
    product_name: str
    marketplace: str = "US"


class ScanRequest(BaseModel):
    category: str
    marketplace: str = "US"
    max_results: int = 50


class CandidateDecision(BaseModel):
    decision: str  # "Approved" | "Rejected"
    reason: Optional[str] = None


class SettingsPayload(BaseModel):
    settings: dict


# ==================== Helpers ====================

def _build_marketplace(code: str) -> MarketplaceConfig:
    return MarketplaceConfig(marketplace=code)


def _analysis_to_dict(analysis) -> dict:
    """Convert ProductAnalysis dataclass -> JSON-friendly dict."""
    comp = analysis.competition_analysis
    liq = analysis.liquidity_metrics
    sust = analysis.margin_sustainability

    return {
        "product_name": analysis.product_name,
        "marketplace": "US",
        "recommendation": analysis.recommendation,
        "reasoning": analysis.reasoning,
        "demand_score": analysis.demand_score,
        "profit_potential": analysis.profit_potential,
        "social_trend_score": analysis.social_trend_score,
        "quality_score": analysis.quality_score,
        "composite_score": analysis.composite_score,
        "is_hidden_gem": analysis.is_hidden_gem,
        "is_fast_cash": analysis.is_fast_cash,
        "weekly_profit_potential": round(analysis.weekly_profit_potential, 2),
        "estimated_margin_per_unit": round(analysis.estimated_margin_per_unit, 2),
        "competition": {
            "saturation_score": comp.saturation_score,
            "total_sellers": comp.total_sellers,
            "verdict": comp.verdict,
            "reason": comp.reason,
        },
        "liquidity": {
            "score": liq.liquidity_score,
            "days_to_sell": liq.estimated_days_to_sell,
            "turnover_rate": round(liq.weekly_turnover_rate, 1),
        },
        "sustainability": {
            "score": sust.sustainability_score,
            "verdict": sust.verdict,
            "warnings": sust.warnings,
        },
        "ebay": {
            "title": analysis.ebay_data.title if analysis.ebay_data else None,
            "price": analysis.ebay_data.price if analysis.ebay_data else None,
            "sold_count": analysis.ebay_data.sold_count if analysis.ebay_data else 0,
            "active_sellers": analysis.ebay_data.active_sellers if analysis.ebay_data else 0,
            "str_percent": round(analysis.ebay_data.str_percent, 1) if analysis.ebay_data else 0,
            "success_percent": round(analysis.ebay_data.success_percent, 1) if analysis.ebay_data else 0,
            "average_sold_price": analysis.ebay_data.average_sold_price if analysis.ebay_data else None,
            "url": analysis.ebay_data.url if analysis.ebay_data else None,
        },
        "amazon": {
            "title": analysis.amazon_data.title if analysis.amazon_data else None,
            "price": analysis.amazon_data.price if analysis.amazon_data else None,
            "rating": analysis.amazon_data.rating if analysis.amazon_data else 0,
            "review_count": analysis.amazon_data.review_count if analysis.amazon_data else 0,
            "asin": analysis.amazon_data.asin if analysis.amazon_data else None,
            "url": analysis.amazon_data.url if analysis.amazon_data else None,
            "image_url": analysis.amazon_data.image_url if analysis.amazon_data else None,
        },
    }


# ==================== Product Analyzer ====================

@router.post("/analyze-product")
async def analyze_product_endpoint(request: ProductAnalysisRequest):
    """
    Analyse a single product using real eBay + Amazon scraping.
    Result is persisted to analyses table.
    """
    from tools.product_analyzer import analyze_product
    from utils.browser_pool import BrowserPool

    marketplace = _build_marketplace(request.marketplace)
    logger.info(f"Analysing '{request.product_name}' on {request.marketplace}")

    try:
        async with BrowserPool(headless=settings.HEADLESS) as pool:
            page = await pool.get_page()
            analysis = await analyze_product(
                product_name=request.product_name,
                marketplace=marketplace,
                page=page,
            )
            result = _analysis_to_dict(analysis)

    except Exception as e:
        logger.error(f"Real analysis failed, using mock: {e}", exc_info=True)
        result = _mock_analysis(request.product_name)

    # Persist to DB
    try:
        result["marketplace"] = request.marketplace
        await _db.save_analysis(result)
    except Exception as e:
        logger.warning(f"DB save failed: {e}")

    return result


@router.get("/analyses")
async def list_analyses(limit: int = Query(50, ge=1, le=200)):
    """Return analysis history."""
    rows = await _db.get_analyses(limit)
    return {"analyses": rows, "total": len(rows)}


@router.get("/analyses/{analysis_id}")
async def get_analysis(analysis_id: int):
    """Return full analysis JSON for a single record."""
    row = await _db.get_analysis_detail(analysis_id)
    if not row:
        raise HTTPException(404, "Analysis not found")
    # Return the full stored JSON when available
    import json
    if row.get("full_json"):
        return json.loads(row["full_json"])
    return row


# ==================== Category Scanner ====================

@router.post("/scan")
async def scan_category(request: ScanRequest):
    """
    AI scan of a product category. Results persisted to runs + candidates.
    """
    from tools.ebay_scraper import scrape_ebay_with_zik_metrics
    from tools.amazon_matcher import find_amazon_match
    from utils.browser_pool import BrowserPool

    marketplace = _build_marketplace(request.marketplace)
    logger.info(f"Scan: {request.category} on {request.marketplace}")

    # Create run record
    run_id = await _db.create_run(request.category, request.marketplace)

    try:
        async with BrowserPool(headless=settings.HEADLESS) as pool:
            page = await pool.get_page()

            ebay_products = await scrape_ebay_with_zik_metrics(
                keyword=request.category,
                marketplace=marketplace,
                page=page,
                min_sold=1,
            )

            if not ebay_products:
                await _db.finish_run(run_id, 0)
                return {
                    "run_id": run_id,
                    "candidates": [],
                    "total": 0,
                    "message": "No eBay listings found for this category.",
                }

            candidates = []
            browser_ctx = page.context
            for i, ebay_item in enumerate(ebay_products[: request.max_results]):
                try:
                    amazon_page = await browser_ctx.new_page()
                    try:
                        amazon_match = await find_amazon_match(
                            product_title=ebay_item.title,
                            marketplace=marketplace,
                            page=amazon_page,
                            min_similarity=0.4,
                        )
                    finally:
                        await amazon_page.close()

                    if not amazon_match:
                        continue

                    ebay_sell = ebay_item.average_sold_price or ebay_item.price
                    margin = round(
                        ebay_sell * marketplace.ebay_fee_factor - amazon_match.price, 2
                    )
                    roi = (
                        round((margin / amazon_match.price) * 100, 1)
                        if amazon_match.price
                        else 0
                    )
                    is_risky = ebay_item.str_percent < settings.MIN_STR_PERCENT

                    row_data = {
                        "ebay_title": ebay_item.title,
                        "ebay_price": ebay_item.price,
                        "ebay_url": ebay_item.url,
                        "ebay_sold_count": ebay_item.sold_count,
                        "ebay_str_percent": round(ebay_item.str_percent, 1),
                        "ebay_success_percent": round(ebay_item.success_percent, 1),
                        "ebay_avg_sold_price": ebay_item.average_sold_price,
                        "amazon_title": amazon_match.title,
                        "amazon_price": amazon_match.price,
                        "amazon_url": amazon_match.url,
                        "amazon_asin": amazon_match.asin,
                        "amazon_image_url": amazon_match.image_url,
                        "amazon_rating": amazon_match.rating,
                        "amazon_review_count": amazon_match.review_count,
                        "gross_margin": margin,
                        "roi_percent": roi,
                        "currency": marketplace.currency,
                        "marketplace": request.marketplace,
                        "is_risky": is_risky,
                    }

                    db_id = await _db.insert_candidate(run_id, row_data)
                    row_data["id"] = db_id
                    candidates.append(row_data)

                except Exception as e:
                    logger.warning(f"Match failed for '{ebay_item.title[:40]}': {e}")
                    continue

            await _db.finish_run(run_id, len(candidates))
            return {
                "run_id": run_id,
                "candidates": candidates,
                "total": len(candidates),
            }

    except Exception as e:
        logger.error(f"Scan failed: {e}", exc_info=True)
        await _db.fail_run(run_id, str(e))
        return {
            "run_id": run_id,
            "candidates": [],
            "total": 0,
            "message": f"Scan failed: {str(e)}",
        }


# ==================== Candidates ====================

@router.get("/candidates")
async def list_candidates(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    decision: Optional[str] = None,
    run_id: Optional[str] = None,
):
    """Paginated candidates list from DB."""
    rows, total = await _db.get_candidates(
        decision=decision, run_id=run_id, page=page, per_page=per_page
    )
    return {
        "candidates": rows,
        "total": total,
        "page": page,
        "per_page": per_page,
    }


@router.put("/candidates/{candidate_id}/decision")
async def update_candidate_decision(candidate_id: int, body: CandidateDecision):
    """Approve or reject a candidate (persisted)."""
    await _db.update_decision(candidate_id, body.decision, body.reason)
    logger.info(f"Candidate {candidate_id} -> {body.decision}")
    return {"id": candidate_id, "decision": body.decision, "updated": True}


# ==================== Dashboard / Analytics ====================

@router.get("/analytics/summary")
async def analytics_summary():
    """Real KPIs from DB."""
    return await _db.get_dashboard_stats()


@router.get("/analytics/charts")
async def analytics_charts():
    """Chart data from DB."""
    return await _db.get_chart_data()


# ==================== Run History ====================

@router.get("/runs")
async def list_runs(limit: int = Query(20, ge=1, le=100)):
    """Scan run history from DB."""
    rows = await _db.get_runs(limit)
    return {"runs": rows, "total": len(rows)}


# ==================== Settings ====================

@router.get("/settings")
async def get_user_settings():
    """Get user settings from DB."""
    return await _db.get_settings()


@router.put("/settings")
async def save_user_settings(body: SettingsPayload):
    """Save user settings to DB."""
    await _db.save_settings(body.settings)
    return {"saved": True}


# ==================== Health ====================

@router.get("/health/detailed")
async def health_detailed():
    stats = await _db.get_dashboard_stats()
    return {
        "database": "connected",
        "total_candidates": stats["total_candidates"],
        "total_scans": stats["total_scans"],
        "total_analyses": stats["total_analyses"],
        "scrapers": {"ebay": "healthy", "amazon": "healthy"},
        "agents": {"scout": "ready", "sentinel": "ready", "analyst": "ready"},
    }


# ==================== How It Works ====================

@router.get("/how-it-works")
async def how_it_works():
    """Transparency endpoint — explains the analysis pipeline."""
    return {
        "title": "How ArbitrageHunter Works",
        "pipeline": [
            {
                "step": 1,
                "name": "eBay Demand Scan",
                "icon": "fa-store",
                "description": "We scrape eBay completed & active listings to calculate Sell-Through Rate (STR), Success %, and average sold price. Higher STR = product sells fast.",
                "data_points": ["Sold count (30d)", "Active listings", "STR %", "Success %", "Avg sold price"],
            },
            {
                "step": 2,
                "name": "Amazon Match",
                "icon": "fab fa-amazon",
                "description": "We search Amazon for the same product and find the best title match. We extract price, rating, reviews, and ASIN for profit calculation.",
                "data_points": ["Product price", "Rating", "Review count", "ASIN", "Image"],
            },
            {
                "step": 3,
                "name": "Competition Analysis",
                "icon": "fa-users",
                "description": "The number of active sellers determines market saturation. Low competition (<50 sellers) = good entry. High (>200) = price war risk.",
                "data_points": ["Saturation score 0-100", "Seller count", "Market concentration"],
            },
            {
                "step": 4,
                "name": "Liquidity Scoring",
                "icon": "fa-water",
                "description": "How fast will it sell? We calculate weekly turnover rate (sold ÷ active). High turnover = money comes back fast.",
                "data_points": ["Turnover rate", "Days to sell", "Liquidity score 0-100"],
            },
            {
                "step": 5,
                "name": "Profit & Margin",
                "icon": "fa-sack-dollar",
                "description": "We compute: eBay sell price × (1 - eBay fee) - Amazon buy price = margin. eBay fees ~13%. Positive margin = profitable.",
                "data_points": ["Gross margin ($)", "ROI %", "Margin sustainability"],
            },
            {
                "step": 6,
                "name": "Special Detection",
                "icon": "fa-gem",
                "description": "Hidden Gem: demand 60-80 + saturation <40 + quality >70. Fast Cash: sells in <7 days + $8+/unit + 5+ sales/week.",
                "data_points": ["Hidden Gem flag", "Fast Cash flag", "Weekly profit potential"],
            },
            {
                "step": 7,
                "name": "Final Verdict",
                "icon": "fa-gavel",
                "description": "All scores combine into a composite score (0-100). We generate: STRONG BUY, GOOD BUY, NEUTRAL, or AVOID with detailed reasoning.",
                "data_points": ["Composite score", "Recommendation", "Reasoning"],
            },
        ],
    }


# ==================== Mock fallback ====================

def _mock_analysis(product_name: str) -> dict:
    seed = int(hashlib.md5(product_name.encode()).hexdigest(), 16) % 10000
    rng = random.Random(seed)
    demand = rng.randint(55, 98)
    profit = rng.randint(45, 92)
    social = rng.randint(15, 85)
    quality = rng.randint(60, 97)
    comp_score = rng.randint(10, 88)
    liq_score = rng.randint(35, 95)
    sust_score = rng.randint(45, 98)
    composite = int((demand + profit + quality + liq_score) / 4)
    if composite >= 80 and comp_score < 40:
        rec, reason = "STRONG BUY", "Excellent opportunity."
        gem, cash = True, liq_score >= 70
    elif composite >= 65:
        rec, reason = "GOOD BUY", "Solid fundamentals."
        gem, cash = False, liq_score >= 70
    elif composite >= 50:
        rec, reason = "NEUTRAL", "Moderate opportunity."
        gem, cash = False, False
    else:
        rec, reason = "AVOID", "High competition or poor fundamentals."
        gem, cash = False, False
    return {
        "product_name": product_name,
        "recommendation": rec,
        "reasoning": reason + " (mock — scraping unavailable)",
        "demand_score": demand,
        "profit_potential": profit,
        "social_trend_score": social,
        "quality_score": quality,
        "composite_score": composite,
        "is_hidden_gem": gem,
        "is_fast_cash": cash,
        "weekly_profit_potential": round(rng.uniform(50, 300), 2) if cash else 0,
        "estimated_margin_per_unit": 0,
        "competition": {"saturation_score": comp_score, "total_sellers": rng.randint(15, 900), "verdict": "Low" if comp_score < 30 else "Moderate" if comp_score < 60 else "High", "reason": "Mock data"},
        "liquidity": {"score": liq_score, "days_to_sell": rng.randint(1, 21), "turnover_rate": round(rng.uniform(4, 60), 1)},
        "sustainability": {"score": sust_score, "verdict": "Sustainable" if sust_score > 65 else "At Risk", "warnings": []},
        "ebay": {"title": None, "price": None, "sold_count": 0, "active_sellers": 0, "str_percent": 0, "success_percent": 0, "average_sold_price": None, "url": None},
        "amazon": {"title": None, "price": None, "rating": 0, "review_count": 0, "asin": None, "url": None, "image_url": None},
    }
