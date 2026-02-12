"""Amazon product matcher - Find exact Amazon product from eBay listing."""
import asyncio
from typing import Optional
from playwright.async_api import Page
from difflib import SequenceMatcher

from models import AmazonProduct
from marketplace import MarketplaceConfig
from utils.logger import get_logger
from utils.anti_detect import human_delay
from utils.retry import retry_with_backoff

logger = get_logger(__name__)


def text_similarity(a: str, b: str) -> float:
    """Calculate text similarity (0.0 to 1.0).
    
    Uses a hybrid approach:
    1. SequenceMatcher ratio
    2. Word-overlap ratio (for short vs long strings)
    Returns the higher of the two.
    """
    a_low, b_low = a.lower(), b.lower()
    
    # Standard ratio
    seq_ratio = SequenceMatcher(None, a_low, b_low).ratio()
    
    # Word-overlap: what fraction of query words appear in the candidate?
    a_words = set(a_low.split())
    b_words = set(b_low.split())
    if a_words:
        overlap = len(a_words & b_words) / len(a_words)
    else:
        overlap = 0.0
    
    return max(seq_ratio, overlap)


@retry_with_backoff(max_retries=2)
async def find_amazon_match(
    product_title: str,
    marketplace: MarketplaceConfig,
    page: Page,
    min_similarity: float = 0.6
) -> Optional[AmazonProduct]:
    """
    Find exact Amazon product match for an eBay listing.
    
    Args:
        product_title: eBay product title to search for
        marketplace: Target marketplace config
        page: Playwright page instance
        min_similarity: Minimum title similarity (0-1)
    
    Returns:
        AmazonProduct if match found, None otherwise
    """
    try:
        # Clean title for search (remove seller noise)
        clean_title = _clean_title_for_search(product_title)
        
        # --- Warm-up: visit Amazon home first to establish cookies / pass bot-gate ---
        try:
            await page.goto(f"https://www.{marketplace.amazon_domain}", wait_until="domcontentloaded", timeout=15000)
            await human_delay(1.5, 2.5)
        except Exception:
            pass  # non-critical
        
        # Search Amazon
        search_url = f"https://www.{marketplace.amazon_domain}/s?k={clean_title.replace(' ', '+')}"
        logger.info(f"Searching Amazon for: {clean_title}")
        
        await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
        await human_delay(2.0, 3.5)
        
        # Wait for results to render
        try:
            await page.wait_for_selector('[data-component-type="s-search-result"]', timeout=8000)
        except Exception:
            logger.debug("Timeout waiting for search results, trying fallback selector")
        
        # --- CAPTCHA detection: if Amazon serves a captcha, reload once ---
        page_html = await page.content()
        if "captcha" in page_html.lower() or "robot" in page_html.lower():
            logger.warning("Amazon CAPTCHA detected, waiting and retrying...")
            await human_delay(3.0, 5.0)
            await page.reload(wait_until="domcontentloaded", timeout=30000)
            await human_delay(2.0, 3.5)
        
        # Get first 8 results
        product_cards = await page.query_selector_all('[data-component-type="s-search-result"]')
        
        if not product_cards:
            # Fallback selector for newer Amazon layouts
            product_cards = await page.query_selector_all('[data-asin]:not([data-asin=""])')
        
        if not product_cards:
            # Save screenshot for debugging
            try:
                from pathlib import Path
                ss_dir = Path(__file__).parent.parent / "data" / "screenshots"
                ss_dir.mkdir(parents=True, exist_ok=True)
                await page.screenshot(path=str(ss_dir / "amazon_no_results.png"))
                page_title = await page.title()
                logger.warning(f"No Amazon results for: {clean_title} (page title: {page_title})")
            except Exception:
                logger.warning(f"No Amazon results for: {clean_title}")
            return None
        
        # Find best match by title similarity
        best_match = None
        best_score = 0.0
        
        for card in product_cards[:8]:  # Check top 8 results
            try:
                # Extract data
                title_elem = await card.query_selector('h2 a span')
                if not title_elem:
                    title_elem = await card.query_selector('h2 span')
                price_elem = await card.query_selector('.a-price .a-offscreen')
                
                # ASIN can be on the card itself or a child
                asin = await card.get_attribute('data-asin')
                if not asin:
                    asin_elem = await card.query_selector('[data-asin]')
                    asin = await asin_elem.get_attribute('data-asin') if asin_elem else None
                
                if not all([title_elem, price_elem, asin]):
                    continue
                
                title = await title_elem.inner_text()
                price_text = await price_elem.inner_text()
                
                # Calculate similarity
                similarity = text_similarity(clean_title, title)
                
                # For short queries accept lower similarity
                min_threshold = min_similarity if len(clean_title.split()) > 3 else min_similarity * 0.7
                
                if similarity > best_score and similarity >= min_threshold:
                    best_score = similarity
                    
                    # Parse price
                    price = _parse_price(price_text, marketplace.currency)
                    
                    if price is None:
                        continue
                    
                    # Get additional details
                    rating_elem = await card.query_selector('.a-icon-star-small .a-icon-alt')
                    rating_text = await rating_elem.inner_text() if rating_elem else "0"
                    rating = float(rating_text.split()[0]) if rating_text else 0.0
                    
                    reviews_elem = await card.query_selector('[aria-label*="rating"]')
                    reviews_text = await reviews_elem.get_attribute('aria-label') if reviews_elem else "0"
                    review_count = _parse_review_count(reviews_text)
                    
                    image_elem = await card.query_selector('img.s-image')
                    image_url = await image_elem.get_attribute('src') if image_elem else ""
                    
                    best_match = AmazonProduct(
                        title=title,
                        price=price,
                        currency=marketplace.currency,
                        rating=rating,
                        review_count=review_count,
                        url=f"https://www.{marketplace.amazon_domain}/dp/{asin}",
                        asin=asin,
                        image_url=image_url,
                        marketplace=marketplace.code
                    )
            
            except Exception as e:
                logger.warning(f"Error parsing Amazon card: {e}")
                continue
        
        if best_match:
            logger.info(f"Found match: {best_match.title} (similarity: {best_score:.2f})")
        else:
            # --- Fallback: use JavaScript evaluation like eBay scraper ---
            logger.info("CSS selectors failed, trying JS evaluation fallback...")
            best_match = await _js_fallback_extract(page, clean_title, marketplace, min_similarity)
            if best_match:
                logger.info(f"JS fallback found: {best_match.title}")
            else:
                logger.warning(f"No good match found for: {clean_title}")
        
        return best_match
    
    except Exception as e:
        logger.error(f"Error finding Amazon match: {e}")
        return None


def _clean_title_for_search(title: str) -> str:
    """Clean title for better search results."""
    # Remove common seller noise
    noise_words = [
        "new", "brand new", "free shipping", "fast shipping",
        "genuine", "original", "authentic", "official",
        "sold out", "limited edition", "rare", "vintage"
    ]
    
    clean = title.lower()
    for word in noise_words:
        clean = clean.replace(word, "")
    
    # Remove extra whitespace
    clean = " ".join(clean.split())
    
    # Limit to first 10 words (Amazon search works better with shorter queries)
    words = clean.split()[:10]
    return " ".join(words)


def _parse_price(price_text: str, currency: str) -> Optional[float]:
    """Parse price from text."""
    try:
        # Remove currency symbols and convert
        clean = price_text.replace(currency, "").replace("$", "").replace("€", "").replace("£", "")
        clean = clean.replace(",", "").replace(" ", "").strip()
        return float(clean)
    except Exception:
        return None


def _parse_review_count(aria_label: str) -> int:
    """Extract review count from aria-label."""
    try:
        # Example: "4.5 out of 5 stars, 1,234 ratings"
        parts = aria_label.split(",")
        if len(parts) >= 2:
            count_text = parts[-1].replace(" ratings", "").replace(",", "").strip()
            return int(count_text)
    except Exception:
        pass
    return 0


# ==================== JavaScript Fallback ====================

_JS_EXTRACT_AMAZON = """
() => {
    const results = [];
    const cards = document.querySelectorAll('[data-component-type="s-search-result"]');
    for (const card of cards) {
        try {
            const asin = card.getAttribute('data-asin');
            if (!asin) continue;
            
            // Title: try multiple selectors
            let title = '';
            const h2 = card.querySelector('h2');
            if (h2) title = h2.textContent.trim();
            if (!title) {
                const spans = card.querySelectorAll('span');
                for (const s of spans) {
                    const t = s.textContent.trim();
                    if (t.length > 20 && t.length < 300) { title = t; break; }
                }
            }
            if (!title) continue;
            
            // Price: look for price pattern
            let price = 0;
            const priceWhole = card.querySelector('.a-price-whole');
            const priceFraction = card.querySelector('.a-price-fraction');
            if (priceWhole) {
                const whole = priceWhole.textContent.replace(/[^0-9]/g, '');
                const frac = priceFraction ? priceFraction.textContent.replace(/[^0-9]/g, '') : '00';
                price = parseFloat(whole + '.' + frac);
            }
            if (!price) {
                // Fallback: regex for price in card text
                const text = card.textContent;
                const m = text.match(/\\$(\\d+[,.]?\\d*\\.\\d{2})/);
                if (m) price = parseFloat(m[1].replace(',', ''));
            }
            if (!price) continue;
            
            // Rating
            let rating = 0;
            const ratingEl = card.querySelector('[aria-label*="out of 5"]');
            if (ratingEl) {
                const rm = ratingEl.getAttribute('aria-label').match(/(\\d+\\.?\\d*)/);
                if (rm) rating = parseFloat(rm[1]);
            }
            
            // Image
            let image = '';
            const img = card.querySelector('img.s-image');
            if (img) image = img.src;
            
            results.push({ asin, title, price, rating, image });
        } catch(e) {}
    }
    return results;
}
"""


async def _js_fallback_extract(
    page: Page,
    clean_title: str,
    marketplace: MarketplaceConfig,
    min_similarity: float
) -> Optional[AmazonProduct]:
    """Extract Amazon products using JavaScript evaluation as fallback."""
    try:
        items = await page.evaluate(_JS_EXTRACT_AMAZON)
        logger.info(f"JS fallback found {len(items)} Amazon items")
        
        if not items:
            return None
        
        best_match = None
        best_score = 0.0
        
        for item in items[:8]:
            similarity = text_similarity(clean_title, item["title"])
            min_threshold = min_similarity if len(clean_title.split()) > 3 else min_similarity * 0.7
            
            if similarity > best_score and similarity >= min_threshold:
                best_score = similarity
                best_match = AmazonProduct(
                    title=item["title"],
                    price=item["price"],
                    currency=marketplace.currency,
                    rating=item.get("rating", 0.0),
                    review_count=0,
                    url=f"https://www.{marketplace.amazon_domain}/dp/{item['asin']}",
                    asin=item["asin"],
                    image_url=item.get("image", ""),
                    marketplace=marketplace.code,
                )
        
        return best_match
    except Exception as e:
        logger.warning(f"JS fallback extraction failed: {e}")
        return None
