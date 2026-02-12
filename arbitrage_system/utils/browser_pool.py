"""Browser pool for managing Playwright browsers with anti-detection."""
import asyncio
import random
from typing import Optional
from playwright.async_api import async_playwright, Browser, Page, BrowserContext
from utils.anti_detect import get_random_user_agent


class BrowserPool:
    """
    Manages a Playwright browser instance with anti-detection defaults.

    Accepts both the new keyword args (pool_size, marketplace, headless)
    used by agents AND the legacy (max_browsers, headless, anti_detect).
    """

    def __init__(
        self,
        pool_size: int = 1,
        max_browsers: int = 1,
        headless: bool = True,
        anti_detect: bool = True,
        marketplace=None,
    ):
        self.pool_size = pool_size or max_browsers
        self.headless = headless
        self.anti_detect = anti_detect
        self.marketplace = marketplace
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self._pages: list[Page] = []

    async def __aenter__(self):
        """Launch browser with stealth settings."""
        self.playwright = await async_playwright().start()

        launch_args = [
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
        ]

        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=launch_args,
        )

        # Randomised viewport to avoid fingerprinting
        width = random.randint(1280, 1920)
        height = random.randint(800, 1080)

        self.context = await self.browser.new_context(
            viewport={"width": width, "height": height},
            user_agent=get_random_user_agent(),
            locale="en-US",
            timezone_id="America/New_York",
            java_script_enabled=True,
        )

        # Stealth: mask webdriver flag
        await self.context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Cleanup all pages, context, and browser."""
        for p in self._pages:
            try:
                await p.close()
            except Exception:
                pass
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()

    async def get_page(self) -> Page:
        """Return a new page from the pool context."""
        if not self.context:
            raise RuntimeError("Browser pool not initialised — use 'async with BrowserPool() as pool'")
        page = await self.context.new_page()
        self._pages.append(page)
        return page
