"""Proxy rotation manager for scraping."""
import random
from typing import List, Optional, Dict
from pathlib import Path

from utils.logger import get_logger

logger = get_logger(__name__)


class ProxyManager:
    """Manages proxy rotation for anti-detection."""
    
    def __init__(self, proxy_file: str = "", proxies: List[str] = None):
        self._proxies: List[str] = proxies or []
        self._failed: Dict[str, int] = {}
        self._max_failures = 3
        
        if proxy_file and Path(proxy_file).exists():
            self._load_from_file(proxy_file)
    
    def _load_from_file(self, filepath: str):
        """Load proxies from a file (one per line, format: protocol://host:port or host:port:user:pass)."""
        try:
            with open(filepath, "r") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        self._proxies.append(line)
            logger.info(f"Loaded {len(self._proxies)} proxies from {filepath}")
        except Exception as e:
            logger.error(f"Failed to load proxy file: {e}")
    
    def get_proxy(self) -> Optional[str]:
        """Get a random working proxy."""
        available = [p for p in self._proxies if self._failed.get(p, 0) < self._max_failures]
        
        if not available:
            if self._proxies:
                logger.warning("All proxies exhausted, resetting failure counts")
                self._failed.clear()
                available = self._proxies
            else:
                return None
        
        return random.choice(available)
    
    def report_failure(self, proxy: str):
        """Report a proxy failure."""
        self._failed[proxy] = self._failed.get(proxy, 0) + 1
        if self._failed[proxy] >= self._max_failures:
            logger.warning(f"Proxy blacklisted after {self._max_failures} failures: {proxy[:30]}...")
    
    def report_success(self, proxy: str):
        """Reset failure count on success."""
        self._failed.pop(proxy, None)
    
    @property
    def available_count(self) -> int:
        """Number of available proxies."""
        return len([p for p in self._proxies if self._failed.get(p, 0) < self._max_failures])
    
    @property
    def total_count(self) -> int:
        """Total number of proxies."""
        return len(self._proxies)
    
    def get_playwright_proxy(self) -> Optional[Dict]:
        """Get proxy config formatted for Playwright."""
        proxy = self.get_proxy()
        if not proxy:
            return None
        
        # Handle different proxy formats
        if "://" in proxy:
            return {"server": proxy}
        
        parts = proxy.split(":")
        if len(parts) == 2:
            return {"server": f"http://{parts[0]}:{parts[1]}"}
        elif len(parts) == 4:
            return {
                "server": f"http://{parts[0]}:{parts[1]}",
                "username": parts[2],
                "password": parts[3]
            }
        
        return {"server": proxy}
