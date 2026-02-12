"""Configuration management using pydantic-settings."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings from environment variables."""
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')
    
    # === Marketplace ===
    DEFAULT_MARKETPLACE: str = "US"  # US, UK, DE, IT, FR, ES
    
    # === LLM ===
    OPENAI_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 1000
    
    # === Scraping ===
    MAX_PAGES: int = 3
    BROWSER_POOL_SIZE: int = 3
    REQUEST_DELAY_MIN: float = 1.5
    REQUEST_DELAY_MAX: float = 4.5
    PROXY_FILE: str = ""
    CACHE_TTL_HOURS: int = 6
    HEADLESS: bool = True
    
    # === Filter Thresholds ===
    # Reverse Engineering Strategy
    MIN_STR_PERCENT: float = 300.0  # Sell-Through Rate > 300%
    MIN_SUCCESS_PERCENT: float = 50.0  # Success ratio > 50%
    MIN_PRICE_ADVANTAGE: float = 0.30  # Amazon 30% cheaper than eBay
    MIN_SOLD_30_DAYS: int = 10  # Minimum sold items
    
    # Legacy filters
    MIN_RATING: float = 4.0
    MIN_SOLD_COUNT: int = 50
    MAX_ACTIVE_SELLERS: int = 5
    MIN_GROSS_MARGIN: float = 10.0
    MAX_RISK_FLAGS: int = 2  # Reject if red flags > 2
    
    # === Health Monitoring ===
    FAILURE_THRESHOLD: int = 5  # Circuit breaker threshold
    CIRCUIT_COOLDOWN_SECONDS: int = 300  # 5 minutes
    
    # === APIs (Optional) ===
    SERPER_API_KEY: str = ""
    REDDIT_CLIENT_ID: str = ""
    REDDIT_CLIENT_SECRET: str = ""
    
    # === Database ===
    DB_PATH: str = "data/arbitrage.db"
    
    # === Logging ===
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "data/logs/arbitrage.log"


# Global settings instance
settings = Settings()
