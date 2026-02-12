"""
SUPER SIMPLE TEST - ASCII ONLY VERSION
Demonstrates the 5 strategies without unicode characters.
"""

def calculate_competition_saturation_score(total_sellers, top_10_share, price_variance):
    """Strategy 1: Competition Saturation"""
    if total_sellers < 10:
        base = 10
    elif total_sellers < 50:
        base = 30
    elif total_sellers < 200:
        base = 60
    else:
        base = 90
    
    if top_10_share > 80:
        base += 20
    elif top_10_share < 40:
        base -= 15
    
    if price_variance > 0.25:
        base -= 10
    
    score = min(100, max(0, base))
    
    if score < 30:
        verdict = "[GOOD] Low competition - Easy entry"
    elif score < 60:
        verdict = "[MODERATE] Winnable with strategy"
    else:
        verdict = "[AVOID] Oversaturated market"
    
    return score, verdict


def calculate_liquidity_score(sold_last_week, active_listings):
    """Strategy 2: Liquidity (Speed to Cash)"""
    turnover = (sold_last_week / active_listings * 100) if active_listings > 0 else 0
    
    if turnover > 50:
        score, days = 90, 2
    elif turnover > 25:
        score, days = 70, 5
    elif turnover > 10:
        score, days = 50, 10
    else:
        score, days = 20, 20
    
    return score, days, turnover


def calculate_margin_sustainability(margin_pct, price_trend, barrier, has_diff):
    """Strategy 3: Margin Sustainability"""
    score = 100
    warnings = []
    
    if price_trend < -10:
        score -= 40
        warnings.append("WARNING: Prices falling -10%+")
    elif price_trend < -5:
        score -= 20
        warnings.append("WARNING: Prices declining")
    
    if barrier == "low":
        score -= 20
        warnings.append("WARNING: Easy for competitors to enter")
    
    if not has_diff:
        score -= 15
        warnings.append("WARNING: Commodity product")
    
    if margin_pct < 20:
        score -= 25
        warnings.append("WARNING: Thin margins")
    
    verdict = "[SUSTAINABLE]" if score > 60 else "[AT RISK]"
    return max(0, score), verdict, warnings


def is_hidden_gem(demand, competition, social, quality, liquidity):
    """Strategy 4: Hidden Gem Detection"""
    return (
        60 <= demand <= 80 and
        competition < 40 and
        social < 60 and  # NOT trending = fewer competitors
        quality > 70 and
        liquidity > 60
    )


def is_fast_cash(liquidity, margin_dollars, competition, weekly_sales):
    """Strategy 5: Fast Cash Formula"""
    return (
        liquidity >= 60 and  # Sells in <7 days
        margin_dollars >= 8 and
        weekly_sales >= 5 and
        competition < 50
    )


# ==================== DEMO ====================

print("=" * 70)
print(" ARBITRAGE HUNTER - Product Analyzer Demo")
print(" NO API KEYS REQUIRED - Pure Python Calculations")
print("=" * 70)

# Test 1: Hidden Gem
print("\n>>> TEST 1: Hidden Gem Product")
print("-" * 70)
print("\nProduct: Stainless Steel Water Bottle")

comp_score, comp_verdict = calculate_competition_saturation_score(
    total_sellers=45,
    top_10_share=35.0,
    price_variance=0.20
)

liq_score, days_to_sell, turnover = calculate_liquidity_score(
    sold_last_week=85,
    active_listings=200
)

margin_score, margin_verdict, warnings = calculate_margin_sustainability(
    margin_pct=45.0,
    price_trend=-2.0,
    barrier="medium",
    has_diff=True
)

demand, social, quality = 72, 38, 86

hidden_gem = is_hidden_gem(demand, comp_score, social, quality, liq_score)
fast_cash = is_fast_cash(liq_score, 12.50, comp_score, 6)

print(f"\nSCORES:")
print(f"  Demand Score:        {demand}/100")
print(f"  Social Trend Score:  {social}/100 (NOT trending = GOOD!)")
print(f"  Quality Score:       {quality}/100")

print(f"\nCOMPETITION ANALYSIS: {comp_score}/100")
print(f"  Verdict: {comp_verdict}")
print(f"  Total Sellers: 45 (Low competition)")

print(f"\nLIQUIDITY ANALYSIS: {liq_score}/100")
print(f"  Estimated Days to Sell: {days_to_sell}")
print(f"  Weekly Turnover Rate: {turnover:.1f}%")

print(f"\nMARGIN SUSTAINABILITY: {margin_score}/100")
print(f"  Verdict: {margin_verdict}")
if warnings:
    for w in warnings:
        print(f"  {w}")
else:
    print(f"  No major warnings - margins look sustainable")

print(f"\n*** EVALUATION RESULT ***")
if hidden_gem:
    print(f"  >> HIDDEN GEM DETECTED! <<")
    print(f"  Reason: Good demand + Low competition + NOT viral + Fast sales")

if fast_cash:
    weekly_profit = 12.50 * 6
    print(f"  >> FAST CASH OPPORTUNITY! <<")
    print(f"  Estimated Weekly Profit: ${weekly_profit:.0f}")

print(f"\nRECOMMENDATION: *** STRONG BUY ***")

# Test 2: Oversaturated Market
print("\n\n>>> TEST 2: Oversaturated Market Detection")
print("-" * 70)
print("\nProduct: Generic Phone Case")

comp_score2, comp_verdict2 = calculate_competition_saturation_score(
    total_sellers=850,
    top_10_share=75.0,
    price_variance=0.05
)

liq_score2, days2, turnover2 = calculate_liquidity_score(
    sold_last_week=30,
    active_listings=850
)

margin_score2, margin_verdict2, warnings2 = calculate_margin_sustainability(
    margin_pct=18.0,
    price_trend=-12.0,
    barrier="low",
    has_diff=False
)

print(f"\nCOMPETITION ANALYSIS: {comp_score2}/100")
print(f"  Verdict: {comp_verdict2}")
print(f"  Total Sellers: 850 (WAY too many)")

print(f"\nLIQUIDITY ANALYSIS: {liq_score2}/100")
print(f"  Estimated Days to Sell: {days2}")
print(f"  Weekly Turnover: {turnover2:.1f}% (SLOW)")

print(f"\nMARGIN SUSTAINABILITY: {margin_score2}/100")
print(f"  Verdict: {margin_verdict2}")
for w in warnings2:
    print(f"  {w}")

print(f"\n*** EVALUATION RESULT ***")
print(f"  >> DO NOT SELL <<")
print(f"  Reasons:")
print(f"    - Oversaturated market (price war)")
print(f"    - Slow sales velocity")
print(f"    - Margins eroding rapidly")

print(f"\nRECOMMENDATION: *** AVOID ***")

print("\n" + "=" * 70)
print(" Demo Complete!")
print()
print(" KEY INSIGHTS:")
print("   1. All analysis done with pure Python math")
print("   2. NO API keys needed")
print("   3. NO external API calls")
print("   4. NO web scraping for this demo")
print()
print(" The 5 Evaluation Strategies:")
print("   [1] Competition Saturation - Avoid price wars")
print("   [2] Liquidity Score - Find fast-moving products")
print("   [3] Margin Sustainability - Predict margin erosion")
print("   [4] Hidden Gem Detection - NOT trending = opportunity")
print("   [5] Fast Cash Formula - Quick turnover optimization")
print("=" * 70)
