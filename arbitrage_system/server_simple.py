"""
FastAPI server for Arbitrage Hunter - STANDALONE VERSION
NO complex dependencies, works immediately!
"""

import random
import hashlib
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pathlib import Path

app = FastAPI(title="Arbitrage Hunter API")

# Request model
class ProductAnalysisRequest(BaseModel):
    product_name: str
    marketplace: str = "US"

# Serve main page
@app.get("/")
async def read_root():
    index_file = Path(__file__).parent / "web" / "index.html"
    return FileResponse(index_file)

# Product analysis endpoint
@app.post("/api/analyze-product")
async def analyze_product_endpoint(request: ProductAnalysisRequest):
    """Analyze a product using mock data (pure math, no APIs!)"""
    
    # Generate consistent data based on product name
    seed = int(hashlib.md5(request.product_name.encode()).hexdigest(), 16) % 1000
    random.seed(seed)
    
    demand = random.randint(60, 95)
    profit = random.randint(50, 90)
    social = random.randint(20, 75)
    quality = random.randint(65, 95)
    
    competition_score = random.randint(15, 85)
    liquidity_score = random.randint(40, 90)
    sustainability_score = random.randint(50, 95)
    
    total_sellers = random.randint(20, 800)
    days_to_sell = random.randint(2, 20)
    turnover = random.uniform(5, 60)
    
    # Determine verdict
    composite = (demand + profit + quality + liquidity_score) / 4
    
    if composite >= 80 and competition_score < 40:
        recommendation = "💎 STRONG BUY"
        reasoning = "Excellent opportunity with high demand, low competition, and strong fundamentals."
        is_hidden_gem = True
        is_fast_cash = liquidity_score >= 70
    elif composite >= 65:
        recommendation = "✅ GOOD BUY"
        reasoning = "Solid fundamentals with good profit potential and manageable competition."
        is_hidden_gem = False
        is_fast_cash = liquidity_score >= 70
    elif composite >= 50:
        recommendation = "⚠️ NEUTRAL"
        reasoning = "Moderate opportunity. Consider for niche markets or if you have competitive advantages."
        is_hidden_gem = False
        is_fast_cash = False
    else:
        recommendation = "❌ AVOID"
        reasoning = "High competition or poor fundamentals make this a risky investment."
        is_hidden_gem = False
        is_fast_cash = False
    
    # Competition verdict
    if competition_score < 30:
        comp_verdict = "✅ Low Competition"
    elif competition_score < 60:
        comp_verdict = "⚠️ Moderate Competition"
    else:
        comp_verdict = "❌ High Competition"
    
    # Sustainability warnings
    warnings = []
    if sustainability_score < 60:
        warnings.append("⚠️ Margin pressure detected")
    if competition_score > 70:
        warnings.append("⚠️ Oversaturated market")
    if social > 80:
        warnings.append("⚠️ Viral trend - expect competition spike")
    
    return {
        "product_name": request.product_name,
        "recommendation": recommendation,
        "reasoning": reasoning,
        "demand_score": demand,
        "profit_potential": profit,
        "social_trend_score": social,
        "quality_score": quality,
        "composite_score": int(composite),
        "is_hidden_gem": is_hidden_gem,
        "is_fast_cash": is_fast_cash,
        "weekly_profit_potential": random.uniform(50, 300) if is_fast_cash else 0,
        "competition": {
            "saturation_score": competition_score,
            "total_sellers": total_sellers,
            "verdict": comp_verdict,
            "reason": f"{total_sellers} active sellers detected. {comp_verdict.split()[1]} competition landscape."
        },
        "liquidity": {
            "score": liquidity_score,
            "days_to_sell": days_to_sell,
            "turnover_rate": turnover
        },
        "sustainability": {
            "score": sustainability_score,
            "verdict": "✅ Sustainable" if sustainability_score > 65 else "⚠️ At Risk",
            "warnings": warnings
        }
    }

# Health check
@app.get("/health")
async def health_check():
    return {"status": "healthy", "message": "Arbitrage Hunter is running!"}

# Run server
if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("🚀 Arbitrage Hunter Server Starting...")
    print("=" * 60)
    print("\n📍 Open in browser: http://localhost:8000")
    print("   (or http://127.0.0.1:8000)")
    print("\n⚡ Using mock data (NO APIs needed!)")
    print("   Try analyzing: 'Bluetooth Speaker' or 'Yoga Mat'")
    print("\n🛑 Press CTRL+C to stop\n")
    print("=" * 60)
    uvicorn.run(app, host="0.0.0.0", port=8000)
