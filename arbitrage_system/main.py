"""
Main CLI entry point for the Arbitrage Hunter system.

Two modes:
1. Category Search - Find products in a category (original flow)
2. Product Analyzer - Analyze a specific product across marketplaces + social media
"""

import asyncio
import argparse
from typing import Optional

from utils.logger import get_logger
from config import settings
from models import MarketplaceConfig
from tools.product_analyzer import analyze_product
from utils.browser_pool import BrowserPool

logger = get_logger(__name__)


async def run_product_analyzer(product_name: str, marketplace: str):
    """Analyze a single product comprehensively."""
    logger.info(f"=== Arbitrage Hunter: Product Analyzer ===")
    logger.info(f"Product: {product_name}")
    logger.info(f"Marketplace: {marketplace}")
    
    marketplace_config = MarketplaceConfig(marketplace)
    
    async with BrowserPool(
        max_browsers=1,
        headless=settings.HEADLESS,
        anti_detect=True
    ) as pool:
        page = await pool.get_page()
        
        # Run comprehensive analysis
        analysis = await analyze_product(product_name, marketplace_config, page)
        
        # Print report
        print("\n" + "=" * 60)
        print(f" Product Analysis: {analysis.product_name}")
        print("=" * 60)
        print(f"\n🎯 FINAL VERDICT: {analysis.recommendation}")
        print(f"   Reasoning: {analysis.reasoning}")
        print(f"\n📊 CORE METRICS")
        print(f"   Demand Score: {analysis.demand_score}/100")
        print(f"   Profit Potential: {analysis.profit_potential}/100")
        print(f"   Quality Score: {analysis.quality_score}/100")
        print(f"   Social Trend Score: {analysis.social_trend_score}/100")
        print(f"\n🏆 COMPETITION ANALYSIS")
        print(f"   Saturation Score: {analysis.competition_analysis.saturation_score}/100")
        print(f"   {analysis.competition_analysis.reason}")
        print(f"   Total Sellers: {analysis.competition_analysis.total_sellers}")
        print(f"\n⚡ LIQUIDITY ANALYSIS")
        print(f"   Liquidity Score: {analysis.liquidity_metrics.liquidity_score}/100")
        print(f"   Avg Days to Sell: {analysis.liquidity_metrics.estimated_days_to_sell}")
        print(f"   Weekly Turnover: {analysis.liquidity_metrics.weekly_turnover_rate:.1f}%")
        print(f"\n📈 MARGIN SUSTAINABILITY")
        print(f"   Sustainability Score: {analysis.margin_sustainability.sustainability_score}/100")
        print(f"   Verdict: {analysis.margin_sustainability.verdict}")
        if analysis.margin_sustainability.warnings:
            for warning in analysis.margin_sustainability.warnings:
                print(f"   {warning}")
        
        if analysis.is_hidden_gem:
            print(f"\n💎 HIDDEN GEM DETECTED!")
        if analysis.is_fast_cash:
            print(f"\n💰 FAST CASH: ${analysis.weekly_profit_potential:.0f}/week potential")
        
        print("\n" + "=" * 60)


async def run_category_search(category: str, marketplace: str):
    """Original category-based arbitrage search."""
    logger.info(f"=== Arbitrage Hunter: Category Search ===")
    logger.info(f"Category: {category}")
    logger.info(f"Marketplace: {marketplace}")
    
    # TODO: Implement original graph flow
    # from graph import run_arbitrage_graph
    # await run_arbitrage_graph(category, marketplace)
    
    print("Category search mode not yet implemented in refactored version.")
    print("Use --analyze flag for product analysis.")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Arbitrage Hunter - Find profitable products across marketplaces"
    )
    
    # Mode selection
    parser.add_argument(
        "--category",
        type=str,
        help="Search for products in a category (e.g., 'Kitchen Gadgets')"
    )
    
    parser.add_argument(
        "--analyze",
        type=str,
        help="Analyze a specific product (e.g., 'Portable Bluetooth Speaker')"
    )
    
    parser.add_argument(
        "--marketplace",
        type=str,
        default="US",
        choices=["US", "UK", "DE", "IT", "FR"],
        help="Target marketplace (default: US)"
    )
    
    args = parser.parse_args()
    
    # Validate mode
    if not args.category and not args.analyze:
        parser.error("Either --category or --analyze must be specified")
    
    if args.category and args.analyze:
        parser.error("Cannot use both --category and --analyze")
    
    # Run appropriate mode
    try:
        if args.analyze:
            asyncio.run(run_product_analyzer(args.analyze, args.marketplace))
        else:
            asyncio.run(run_category_search(args.category, args.marketplace))
    
    except KeyboardInterrupt:
        logger.info("User interrupted")
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)


if __name__ == "__main__":
    main()
