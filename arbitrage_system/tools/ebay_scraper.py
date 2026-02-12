"""eBay scraper with demand metrics (STR and Success%).

Uses JavaScript DOM evaluation to handle eBay's dynamic/obfuscated HTML.
"""
import asyncio
import re
from typing import Optional
from playwright.async_api import Page

from models import EbayListing
from marketplace import MarketplaceConfig
from utils.logger import get_logger
from utils.anti_detect import human_delay

logger = get_logger(__name__)


# ==================== JS extraction snippets ====================

_JS_EXTRACT_ITEMS = """
() => {
    const cards = document.querySelectorAll('[data-viewport]');
    const items = [];
    for (const card of cards) {
        // --- Title ---
        let title = '';
        const heading = card.querySelector('[role="heading"]');
        if (heading && heading.innerText.trim().length > 5) {
            title = heading.innerText.trim();
        }
        if (!title || title.length < 10) {
            const spans = card.querySelectorAll('span');
            for (const span of spans) {
                const t = span.innerText.trim();
                if (t.length > 15 && t.length < 300
                    && !t.includes('$') && !t.includes('Sponsored')
                    && !t.startsWith('Why')) {
                    title = t;
                    break;
                }
            }
        }
        // Remove "Opens in a new window or tab" suffix
        title = title.replace(/Opens in a new.*$/i, '').trim();

        if (!title || title === 'Shop on eBay' || title.length < 8) continue;

        // --- Price ---
        let price = 0;
        const allEls = card.querySelectorAll('span, div');
        for (const el of allEls) {
            const t = el.innerText.trim();
            const m = t.match(/^\\$([\\d,.]+)$/);
            if (m) {
                price = parseFloat(m[1].replace(',', ''));
                break;
            }
        }

        // --- URL ---
        let url = '';
        const links = card.querySelectorAll('a[href*="/itm/"]');
        for (const link of links) {
            const href = link.getAttribute('href');
            if (href) { url = href; break; }
        }

        // --- Shipping ---
        let shipping = 0;
        const text = card.innerText;
        const shipMatch = text.match(/\\+\\$([\\d.]+)\\s*shipping/i);
        if (shipMatch) shipping = parseFloat(shipMatch[1]);
        const freeShip = /free shipping/i.test(text);
        if (freeShip) shipping = 0;

        // --- Sold badge ---
        const soldMatch = text.match(/(\\d[\\d,]*)\\s*sold/i);
        const itemSold = soldMatch ? parseInt(soldMatch[1].replace(',', '')) : 0;

        if (price > 0 && url) {
            items.push({title, price, url, shipping, itemSold});
        }
    }
    return items;
}
"""

_JS_EXTRACT_COUNT = """
() => {
    // Try the count heading
    const heading = document.querySelector('.srp-controls__count-heading');
    if (heading) {
        const m = heading.innerText.match(/([\\d,]+)/);
        if (m) return parseInt(m[1].replace(',', ''));
    }
    // Fallback: count visible cards
    return document.querySelectorAll('[data-viewport]').length;
}
"""


async def scrape_ebay_with_zik_metrics(
    keyword: str,
    marketplace: MarketplaceConfig,
    page: Page,
    min_sold: int = 1,
) -> list[EbayListing]:
    """
    Scrape eBay products with demand metrics using JavaScript evaluation.

    Calculates:
    - STR (Sell-Through Rate) = (Total Sold / Total Active) * 100
    - Success% = (Listings with >= 1 sale / Total Active) * 100
    """
    try:
        base_url = f"https://www.{marketplace.ebay_domain}/sch/i.html"
        query = keyword.replace(" ", "+")

        # ---- Step 1: SOLD items (completed listings) ----
        sold_url = f"{base_url}?_nkw={query}&LH_Sold=1&LH_Complete=1&rt=nc"
        logger.info(f"Scraping eBay sold items: {keyword}")
        await page.goto(sold_url, wait_until="domcontentloaded", timeout=30000)
        await human_delay(2.0, 3.5)

        total_sold = await page.evaluate(_JS_EXTRACT_COUNT)
        sold_items_raw = await page.evaluate(_JS_EXTRACT_ITEMS)

        # Average sold price from visible items
        sold_prices = [it["price"] for it in sold_items_raw if it["price"] > 0]
        average_sold_price = sum(sold_prices) / len(sold_prices) if sold_prices else 0.0

        if total_sold < min_sold:
            logger.warning(f"Only {total_sold} sold items, skipping (min: {min_sold})")
            return []

        # ---- Step 2: ACTIVE listings ----
        active_url = f"{base_url}?_nkw={query}"
        await page.goto(active_url, wait_until="domcontentloaded", timeout=30000)
        await human_delay(2.0, 3.5)

        total_active = await page.evaluate(_JS_EXTRACT_COUNT)
        active_items_raw = await page.evaluate(_JS_EXTRACT_ITEMS)

        if total_active == 0:
            logger.warning("No active listings found")
            return []

        # Sold badges on active page → proxy for "listings with sales"
        listings_with_sales = sum(1 for it in active_items_raw if it.get("itemSold", 0) > 0)

        # ---- Step 3: Calculate demand metrics ----
        str_percent = (total_sold / total_active) * 100 if total_active > 0 else 0
        success_percent = (listings_with_sales / len(active_items_raw)) * 100 if active_items_raw else 0

        logger.info(
            f"Demand Metrics — STR: {str_percent:.1f}%, "
            f"Success: {success_percent:.1f}%, "
            f"Sold: {total_sold}, Active: {total_active}"
        )

        # ---- Step 4: Build EbayListing objects ----
        products = []
        for item in active_items_raw[:10]:
            try:
                product = EbayListing(
                    title=item["title"],
                    price=item["price"],
                    currency=marketplace.currency,
                    sold_count=total_sold,
                    active_sellers=total_active,
                    listings_with_sales=listings_with_sales,
                    average_sold_price=average_sold_price,
                    str_percent=str_percent,
                    success_percent=success_percent,
                    url=item["url"],
                    shipping_cost=item.get("shipping", 0.0),
                    marketplace=marketplace.code,
                )
                products.append(product)
            except Exception as e:
                logger.warning(f"Error building EbayListing: {e}")
                continue

        logger.info(f"Extracted {len(products)} eBay products")
        return products

    except Exception as e:
        logger.error(f"Error scraping eBay: {e}")
        return []
