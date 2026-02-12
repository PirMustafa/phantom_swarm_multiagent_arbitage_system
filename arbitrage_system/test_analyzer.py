"""
Simple test of product analyzer WITHOUT any API keys.

This demonstrates the 5 evaluation strategies using only local calculations.
"""

from tools.product_analyzer import (
    calculate_competition_saturation,
    calculate_liquidity_score,
    calculate_margin_sustainability,
    detect_hidden_gem,
    calculate_fast_cash_score,
    generate_final_recommendation,
    ProductAnalysis,
    CompetitionAnalysis,
    LiquidityMetrics,
    MarginSustainability
)
from datetime import datetime


def test_product_analyzer():
    """Test the analyzer with sample data - NO API KEYS NEEDED."""
    
    print("=" * 70)
    print(" ARBITRAGE HUNTER - Product Analyzer Demo (No APIs Required)")
    print("=" * 70)
    
    # Test Case 1: Hidden Gem Product
    print("\n🧪 TEST 1: Hidden Gem Detection")
    print("-" * 70)
    
    # Sample product: "Stainless Steel Water Bottle"
    comp1 = calculate_competition_saturation(
        total_sellers=45,  # Low competition
        top_10_sellers_share=35.0,  # Fragmented market
        price_variance=0.20  # Some differentiation
    )
    
    liq1 = calculate_liquidity_score(
        ebay_sold_last_7d=85,  # Good sales
        ebay_active_listings=200,  # Decent inventory
        amazon_stock_status="in stock"
    )
    
    margin1 = calculate_margin_sustainability(
        current_margin_percent=45.0,  # Healthy margin
        price_trend_30d=-2.0,  # Slight decline
        barrier_to_entry="medium",
        has_differentiation=True
    )
    
    # Create analysis
    analysis1 = ProductAnalysis(
        product_name="Stainless Steel Water Bottle",
        timestamp=datetime.now(),
        amazon_data=None,
        ebay_data=None,
        walmart_price=None,
        twitter_trends=None,
        reddit_trends=None,
        tiktok_trends=None,
        youtube_trends=None,
        competition_analysis=comp1,
        liquidity_metrics=liq1,
        margin_sustainability=margin1,
        demand_score=72,
        profit_potential=65,
        social_trend_score=38,  # NOT trending
        quality_score=86,
        composite_score=70,
        is_hidden_gem=False,
        is_fast_cash=False,
        recommendation="",
        reasoning="",
        weekly_profit_potential=0,
        estimated_margin_per_unit=12.50
    )
    
    # Detect hidden gem
    analysis1.is_hidden_gem = detect_hidden_gem(
        analysis1.demand_score,
        analysis1.competition_analysis.saturation_score,
        analysis1.social_trend_score,
        analysis1.quality_score,
        analysis1.liquidity_metrics.liquidity_score
    )
    
    # Fast cash check
    analysis1.is_fast_cash, analysis1.weekly_profit_potential = calculate_fast_cash_score(
        analysis1.liquidity_metrics.liquidity_score,
        analysis1.estimated_margin_per_unit,
        analysis1.competition_analysis.saturation_score,
        6  # Estimated weekly sales
    )
    
    # Get recommendation
    analysis1.recommendation, analysis1.reasoning = generate_final_recommendation(analysis1)
    
    # Print results
    print(f"\n📦 Product: {analysis1.product_name}")
    print(f"\n🎯 VERDICT: {analysis1.recommendation}")
    print(f"   {analysis1.reasoning}")
    print(f"\n📊 Scores:")
    print(f"   Demand: {analysis1.demand_score}/100")
    print(f"   Profit: {analysis1.profit_potential}/100")
    print(f"   Social: {analysis1.social_trend_score}/100 (NOT viral = good!)")
    print(f"   Quality: {analysis1.quality_score}/100")
    print(f"\n🏆 Competition:")
    print(f"   Saturation: {comp1.saturation_score}/100")
    print(f"   {comp1.reason}")
    print(f"\n⚡ Liquidity:")
    print(f"   Score: {liq1.liquidity_score}/100")
    print(f"   Days to Sell: {liq1.estimated_days_to_sell}")
    print(f"\n📈 Margin Sustainability:")
    print(f"   Score: {margin1.sustainability_score}/100")
    print(f"   {margin1.verdict}")
    
    if analysis1.is_hidden_gem:
        print(f"\n💎 HIDDEN GEM DETECTED!")
    if analysis1.is_fast_cash:
        print(f"\n💰 FAST CASH: ${analysis1.weekly_profit_potential:.0f}/week")
    
    
    # Test Case 2: Oversaturated Market (AVOID)
    print("\n\n🧪 TEST 2: Oversaturated Market Detection")
    print("-" * 70)
    
    comp2 = calculate_competition_saturation(
        total_sellers=850,  # WAY too many sellers
        top_10_sellers_share=75.0,  # Dominated by big players
        price_variance=0.05  # Price war
    )
    
    liq2 = calculate_liquidity_score(
        ebay_sold_last_7d=30,
        ebay_active_listings=850,  # Slow turnover
        amazon_stock_status="in stock"
    )
    
    margin2 = calculate_margin_sustainability(
        current_margin_percent=18.0,  # Thin margins
        price_trend_30d=-12.0,  # Prices falling fast
        barrier_to_entry="low",
        has_differentiation=False
    )
    
    analysis2 = ProductAnalysis(
        product_name="Generic Phone Case",
        timestamp=datetime.now(),
        amazon_data=None,
        ebay_data=None,
        walmart_price=None,
        twitter_trends=None,
        reddit_trends=None,
        tiktok_trends=None,
        youtube_trends=None,
        competition_analysis=comp2,
        liquidity_metrics=liq2,
        margin_sustainability=margin2,
        demand_score=45,
        profit_potential=20,
        social_trend_score=55,
        quality_score=50,
        composite_score=35,
        is_hidden_gem=False,
        is_fast_cash=False,
        recommendation="",
        reasoning="",
        weekly_profit_potential=0,
        estimated_margin_per_unit=3.50
    )
    
    analysis2.recommendation, analysis2.reasoning = generate_final_recommendation(analysis2)
    
    print(f"\n📦 Product: {analysis2.product_name}")
    print(f"\n🎯 VERDICT: {analysis2.recommendation}")
    print(f"   {analysis2.reasoning}")
    print(f"\n📊 Competition Saturation: {comp2.saturation_score}/100")
    print(f"   {comp2.reason}")
    print(f"\n⚠️ Margin Warnings:")
    for warning in margin2.warnings:
        print(f"   {warning}")
    
    print("\n" + "=" * 70)
    print("✅ Demo Complete - NO API KEYS REQUIRED!")
    print("   All analysis done with local calculations & pattern matching")
    print("=" * 70)


if __name__ == "__main__":
    test_product_analyzer()
