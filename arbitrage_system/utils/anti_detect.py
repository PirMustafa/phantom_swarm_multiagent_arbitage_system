"""Anti-detection utilities for web scraping."""
import asyncio
import random
from typing import Dict


async def human_delay(min_seconds: float = 1.0, max_seconds: float = 3.0):
    """Simulate human-like delay between actions."""
    delay = random.uniform(min_seconds, max_seconds)
    await asyncio.sleep(delay)


async def random_delay(base: float = 1.0, jitter: float = 1.5):
    """Add random jitter to a base delay."""
    delay = base + random.uniform(0, jitter)
    await asyncio.sleep(delay)


async def human_scroll(page, scroll_amount: int = None):
    """Simulate human-like scrolling behavior on a page."""
    if scroll_amount is None:
        scroll_amount = random.randint(200, 600)
    
    # Scroll in small increments
    steps = random.randint(3, 6)
    per_step = scroll_amount // steps
    
    for _ in range(steps):
        await page.evaluate(f"window.scrollBy(0, {per_step + random.randint(-20, 20)})")
        await asyncio.sleep(random.uniform(0.1, 0.4))


def add_anti_detect_headers(headers: Dict[str, str] = None) -> Dict[str, str]:
    """Add anti-detection headers to requests."""
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    ]
    
    base_headers = {
        "User-Agent": random.choice(user_agents),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }
    
    if headers:
        base_headers.update(headers)
    
    return base_headers


def get_random_user_agent() -> str:
    """Return a random modern user agent string."""
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    ]
    return random.choice(user_agents)
