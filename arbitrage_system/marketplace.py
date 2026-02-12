"""Marketplace configuration."""

class MarketplaceConfig:
    """Marketplace configuration with domain, currency, and fee info."""
    
    MARKETPLACE_DATA = {
        "US": {
            "amazon": "amazon.com",
            "ebay": "ebay.com",
            "currency": "USD",
            "currency_symbol": "$",
            "ebay_fee_factor": 0.87,  # ~13% eBay + PayPal fees
            "code": "US",
            "name": "United States",
        },
        "UK": {
            "amazon": "amazon.co.uk",
            "ebay": "ebay.co.uk",
            "currency": "GBP",
            "currency_symbol": "£",
            "ebay_fee_factor": 0.86,
            "code": "UK",
            "name": "United Kingdom",
        },
        "DE": {
            "amazon": "amazon.de",
            "ebay": "ebay.de",
            "currency": "EUR",
            "currency_symbol": "€",
            "ebay_fee_factor": 0.87,
            "code": "DE",
            "name": "Germany",
        },
        "IT": {
            "amazon": "amazon.it",
            "ebay": "ebay.it",
            "currency": "EUR",
            "currency_symbol": "€",
            "ebay_fee_factor": 0.87,
            "code": "IT",
            "name": "Italy",
        },
        "FR": {
            "amazon": "amazon.fr",
            "ebay": "ebay.fr",
            "currency": "EUR",
            "currency_symbol": "€",
            "ebay_fee_factor": 0.87,
            "code": "FR",
            "name": "France",
        },
    }
    
    def __init__(self, marketplace: str = "US"):
        self.marketplace = marketplace.upper()
        data = self.MARKETPLACE_DATA.get(self.marketplace, self.MARKETPLACE_DATA["US"])
        
        # Direct attribute access (used by agents/scrapers)
        self.code = data["code"]
        self.currency = data["currency"]
        self.currency_symbol = data["currency_symbol"]
        self.ebay_fee_factor = data["ebay_fee_factor"]
        self.ebay_domain = data["ebay"]
        self.amazon_domain = data["amazon"]
        self.name = data["name"]
    
    def get_amazon_domain(self) -> str:
        return self.amazon_domain
    
    def get_ebay_domain(self) -> str:
        return self.ebay_domain
    
    @classmethod
    def supported_marketplaces(cls) -> list:
        return list(cls.MARKETPLACE_DATA.keys())
    
    def __repr__(self):
        return f"MarketplaceConfig(marketplace='{self.marketplace}', currency='{self.currency}')"
