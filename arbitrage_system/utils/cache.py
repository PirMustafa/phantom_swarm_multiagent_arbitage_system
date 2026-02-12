"""Response caching utilities."""
import time
import json
import hashlib
from typing import Any, Optional, Dict
from pathlib import Path

from utils.logger import get_logger

logger = get_logger(__name__)


class ResponseCache:
    """In-memory + disk cache for API/scraping responses."""
    
    def __init__(self, ttl_hours: int = 6, cache_dir: str = "data/cache"):
        self.ttl_seconds = ttl_hours * 3600
        self._memory_cache: Dict[str, dict] = {}
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _make_key(self, *args, **kwargs) -> str:
        """Generate a cache key from arguments."""
        raw = json.dumps({"args": list(args), "kwargs": kwargs}, sort_keys=True, default=str)
        return hashlib.sha256(raw.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[Any]:
        """Get a cached value if not expired."""
        # Check memory first
        if key in self._memory_cache:
            entry = self._memory_cache[key]
            if time.time() - entry["timestamp"] < self.ttl_seconds:
                logger.debug(f"Cache HIT (memory): {key[:16]}...")
                return entry["data"]
            else:
                del self._memory_cache[key]
        
        # Check disk
        cache_file = self.cache_dir / f"{key}.json"
        if cache_file.exists():
            try:
                with open(cache_file, "r") as f:
                    entry = json.load(f)
                if time.time() - entry["timestamp"] < self.ttl_seconds:
                    logger.debug(f"Cache HIT (disk): {key[:16]}...")
                    self._memory_cache[key] = entry
                    return entry["data"]
                else:
                    cache_file.unlink(missing_ok=True)
            except (json.JSONDecodeError, KeyError):
                cache_file.unlink(missing_ok=True)
        
        return None
    
    def set(self, key: str, data: Any):
        """Store a value in cache."""
        entry = {
            "timestamp": time.time(),
            "data": data
        }
        
        # Memory cache
        self._memory_cache[key] = entry
        
        # Disk cache
        try:
            cache_file = self.cache_dir / f"{key}.json"
            with open(cache_file, "w") as f:
                json.dump(entry, f, default=str)
        except Exception as e:
            logger.warning(f"Failed to write disk cache: {e}")
    
    def invalidate(self, key: str):
        """Remove a specific cache entry."""
        self._memory_cache.pop(key, None)
        cache_file = self.cache_dir / f"{key}.json"
        cache_file.unlink(missing_ok=True)
    
    def clear(self):
        """Clear all cached data."""
        self._memory_cache.clear()
        for f in self.cache_dir.glob("*.json"):
            f.unlink(missing_ok=True)
        logger.info("Cache cleared")
    
    @property
    def size(self) -> int:
        """Number of entries in memory cache."""
        return len(self._memory_cache)
