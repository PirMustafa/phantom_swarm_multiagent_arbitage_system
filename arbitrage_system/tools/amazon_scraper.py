"""Amazon scraper with Playwright stealth mode."""
import re
from typing import List
from playwright.async_api import Page, TimeoutError as PlaywrightTimeout
from models import AmazonProduct
from marketplace import MarketplaceConfig
from utils.anti_detect import random_delay, human_scroll
from utils.retry import async_retry
from utils.cache import ResponseCache
from utils.logger import get_logger
from health import ScrapingBlockedError, NoResultsError
from pathlib import Path

logger = get_logger(__name__)
cache = ResponseCache()


async def _detect_captcha(page: Page) -> bool:
    """Detect if we hit a CAPTCHA page."""
    captcha_selectors = [
        "#captchacharacters",
        "form[action*='validateCaptcha']",
        ".a-box-inner h4:has-text('Enter the characters')"
    ]
    
    for selector in captcha_selectors:
        if await page.locator(selector).count() > 0:
            return True
    
    # Check URL
    if "/errors/validateCaptcha" in page.url:
        return True
    
    return False


async def _save_screenshot(page: Page, name: str):
    """Save a screenshot for debugging."""
    Path("data/screenshots").mkdir(parents=True, exist_ok=True)
    await page.screenshot(path=f"data/screenshots/{name}.png")


@async_retry(max_attempts=2, base_delay=3.0, exceptions=(ScrapingBlockedError, PlaywrightTimeout))
async def scrape_amazon(
    category: str,
    marketplace: MarketplaceConfig,
    page: Page,
    max_pages: int = 3,
    min_rating: float = 4.0
) -> List[AmazonProduct]:
    """Scrape Amazon for products in a category."""
    products = []
    base_url = f"https://www.{marketplace.amazon_domain}"
    
    logger.info("scraping_amazon", category=category, marketplace=marketplace.code)
    
    for page_num in range(1, max_pages + 1):
        # Build search URL
        search_url = f"{base_url}/s?k={category.replace(' ', '+')}&page={page_num}"
        
        # Check cache first
        cache_key = f"amazon_{marketplace.code}_{category}_{page_num}"
        cached = cache.get(cache_key)
        
        if cached:
            logger.info("using_cached_results", page=page_num)
            products.extend([AmazonProduct(**p) for p in cached])
            continue
        
        # Navigate to search results
        await random_delay()
        await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
        
        # Check for CAPTCHA
        if await _detect_captcha(page):
            await _save_screenshot(page, f"captcha_amazon_{marketplace.code}_{page_num}")
            raise ScrapingBlockedError("CAPTCHA detected on Amazon")
        
        # Simulate human behavior
        await human_scroll(page)
        await random_delay(1, 2)
        
        # Extract product cards
        product_cards = await page.locator('[data-component-type="s-search-result"]').all()
        
        if not product_cards:
            logger.warning("no_products_found", page=page_num)
            if page_num == 1:
                raise NoResultsError(f"No products found for '{category}'")
            break
        
        page_products = []
        
        for card in product_cards[:20]:  # Limit to top 20 per page
            try:
                # Extract data
                title_elem = card.locator("h2 a span").first
                title = await title_elem.inner_text() if await title_elem.count() > 0 else ""
                
                price_elem = card.locator(".a-price .a-offscreen").first
                price_text = await price_elem.inner_text() if await price_elem.count() > 0 else ""
                
                rating_elem = card.locator(".a-icon-alt").first
                rating_text = await rating_elem.inner_text() if await rating_elem.count() > 0 else "0"
                
                review_elem = card.locator('span[aria-label*="stars"]').first
                review_text = await review_elem.get_attribute("aria-label") if await review_elem.count() > 0 else "0"
                
                url_elem = card.locator("h2 a").first
                url_partial = await url_elem.get_attribute("href") if await url_elem.count() > 0 else ""
                
                image_elem = card.locator("img.s-image").first
                image_url = await image_elem.get_attribute("src") if await image_elem.count() > 0 else ""
                
                # Parse price
                price = 0.0
                if price_text:
                    # Remove currency symbols and parse
                    price_clean = re.sub(r'[^\d.,]', '', price_text)
                    price_clean = price_clean.replace(',', '.')
                    try:
                        price = float(price_clean)
                    except ValueError:
                        continue
                
                # Parse rating
                rating = 0.0
                if rating_text:
                    match = re.search(r'([\d.]+)', rating_text)
                    if match:
                        rating = float(match.group(1))
                
                # Parse review count
                review_count = 0
                if review_text:
                    match = re.search(r'([\d,]+)', review_text)
                    if match:
                        review_count = int(match.group(1).replace(',', ''))
                
                # Extract ASIN
                asin = ""
                if url_partial:
                    asin_match = re.search(r'/dp/([A-Z0-9]+)', url_partial)
                    if asin_match:
                        asin = asin_match.group(1)
                
                # Filter by rating
                if rating < min_rating:
                    continue
                
                # Build full URL
                url = f"{base_url}{url_partial}" if url_partial else ""
                
                if title and price > 0 and asin:
                    product = AmazonProduct(
                        title=title.strip(),
                        price=price,
                        currency=marketplace.currency,
                        rating=rating,
                        review_count=review_count,
                        url=url,
                        asin=asin,
                        image_url=image_url,
                        marketplace=marketplace.code
                    )
                    page_products.append(product)
            
            except Exception as e:
                logger.warning("failed_to_parse_product", error=str(e))
                continue
        
        products.extend(page_products)
        
        # Cache results
        cache.set(cache_key, [p.dict() for p in page_products])
        
        logger.info("scraped_amazon_page", page=page_num, products=len(page_products))
    
    logger.info("scraping_complete", total_products=len(products))
    return products
