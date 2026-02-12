"""Agent A: Market Scout/Analyst (Reverse Engineering Strategy)."""
import asyncio
from typing import List

from models import ArbitrageState, CandidateProduct, FilterThresholds
from tools.ebay_scraper import scrape_ebay_with_zik_metrics
from tools.amazon_matcher import find_amazon_match
from tools.browser_pool import BrowserPool
from health import HealthMonitor
from utils.logger import get_logger
from config import settings

logger = get_logger(__name__)


async def run_scout(state: ArbitrageState, health_monitor: HealthMonitor) -> ArbitrageState:
    """
    Reverse Engineering Strategy (eBay → Amazon):
    
    1. Search eBay for high-demand products (sold > 10 in 30 days)
    2. Apply STR filter (> 300%) — TRENDING DETECTION
    3. Apply Success% filter (> 50%)
    4. Find exact Amazon matches
    5. Verify 30% price advantage
    
    Args:
        state: Current pipeline state
        health_monitor: Health monitoring instance
    
    Returns:
       Updated state with candidates
    """
    logger.info("====== Agent A: Market Scout (Reverse Engineering) ======")
    
    category = state['category']
    marketplace = state['marketplace']
    thresholds = state['thresholds']
    
    # Check health
    if not health_monitor.can_proceed('ebay_scraper'):
        logger.error("eBay scraper circuit is open, skipping Agent A")
        state['errors'].append("eBay scraper unavailable")
        return state
    
    try:
        async with BrowserPool(
            pool_size=settings.BROWSER_POOL_SIZE,
            marketplace=marketplace,
            headless=settings.HEADLESS
        ) as pool:
            page = await pool.get_page()
            
            # Step 1: Get eBay products with demand metrics
            logger.info(f"Searching eBay for: {category}")
            ebay_products = await scrape_ebay_with_zik_metrics(
                keyword=category,
                marketplace=marketplace,
                page=page,
                min_sold=thresholds.min_sold_30_days
            )
            
            health_monitor.record_success('ebay_scraper')
            logger.info(f"Found {len(ebay_products)} eBay products")
            
            # Step 2: Filter by STR (TRENDING = STR > 300%)
            high_str = [p for p in ebay_products if p.str_percent >= thresholds.min_str_percent]
            logger.info(f"✅ {len(high_str)} trending products (STR ≥ {thresholds.min_str_percent}%)")
            
            # Step 3: Filter by Success %
            validated = [p for p in high_str if p.success_percent >= thresholds.min_success_percent]
            logger.info(f"✅ {len(validated)} validated products (Success% ≥ {thresholds.min_success_percent}%)")
            
            # Step 4 & 5: Find Amazon matches + verify price advantage
            candidates = []
            
            for ebay_product in validated:
                try:
                    # Find Amazon match
                    amazon_match = await find_amazon_match(
                        product_title=ebay_product.title,
                        marketplace=marketplace,
                        page=page,
                        min_similarity=0.6
                    )
                    
                    if not amazon_match:
                        logger.debug(f"No Amazon match for: {ebay_product.title[:50]}")
                        continue
                    
                    # Check 30% price advantage
                    price_threshold = ebay_product.average_sold_price * (1 - thresholds.min_price_advantage)
                    
                    if amazon_match.price >= price_threshold:
                        logger.debug(f"Price too high: ${amazon_match.price} vs ${price_threshold:.2f}")
                        continue
                    
                    # Calculate margin
                    gross_margin = (ebay_product.average_sold_price * marketplace.ebay_fee_factor) - (amazon_match.price + amazon_match.shipping_cost)
                    roi_percent = (gross_margin / amazon_match.price) * 100 if amazon_match.price > 0 else 0
                    
                    candidate = CandidateProduct(
                        ebay=ebay_product,
                        amazon=amazon_match,
                        gross_margin=gross_margin,
                        roi_percent=roi_percent,
                        currency=marketplace.currency,
                        marketplace=marketplace.code
                    )
                    
                    candidates.append(candidate)
                    logger.info(f"✅ Candidate: {amazon_match.title[:50]} | Margin: {gross_margin:.2f} {marketplace.currency} | ROI: {roi_percent:.1f}%")
                
                except Exception as e:
                    logger.warning(f"Error processing {ebay_product.title[:30]}: {e}")
                    continue
            
            state['candidates'] = candidates
            logger.info(f"====== Agent A Complete: {len(candidates)} candidates found ======")
    
    except Exception as e:
        logger.error(f"Agent A failed: {e}")
        health_monitor.record_failure('ebay_scraper', e)
        state['errors'].append(f"Agent A error: {str(e)}")
    
    return state
