"""Agent B: Sentinel (Hybrid - Risk Validation Only)."""
import asyncio
from typing import List

from models import ArbitrageState, RiskAnalysis, SentimentSnippet
from tools.sentiment_search import search_sentiment_snippets
from health import HealthMonitor
from utils.logger import get_logger
from config import settings

logger = get_logger(__name__)


async def run_sentinel(state: ArbitrageState, health_monitor: HealthMonitor) -> ArbitrageState:
    """
    Hybrid Sentinel: Quality Validation (NOT trend detection).
    
    - Trends already identified by STR in Agent A
    - Focus: Detect scam/defect/quality red flags
    - Simplified: No full social score, just risk assessment
    
    Args:
        state: Current pipeline state
        health_monitor: Health monitoring instance
    
    Returns:
        Updated state with risk analysis
    """
    logger.info("====== Agent B: Sentinel (Risk Validation) ======")
    
    candidates = state['candidates']
    
    if not candidates:
        logger.warning("No candidates to validate")
        return state
    
    for candidate in candidates:
        try:
            logger.info(f"Validating: {candidate.amazon.title[:60]}")
            
            # Lightweight search for NEGATIVE signals only
            snippets = await search_sentiment_snippets(
                product_name=candidate.amazon.title,
                marketplace=state['marketplace'],
                focus="risk_only",  # Only search for problems
                max_results=10
            )
            
            # Analyze risk signals (simplified, no LLM needed for basic patterns)
            risk_analysis = analyze_risk_patterns(
                snippets=snippets,
                product_title=candidate.amazon.title
            )
            
            candidate.risk_analysis = risk_analysis
            
            if risk_analysis.is_risky:
                logger.warning(f"⚠️  RISKY: {len(risk_analysis.red_flags)} red flags found")
            else:
                logger.info(f"✅ Safe: No major red flags")
        
        except Exception as e:
            logger.warning(f"Error validating {candidate.amazon.title[:30]}: {e}")
            health_monitor.record_failure('sentinel', e)
            continue
    
    logger.info("====== Agent B Complete ======")
    return state


async def search_sentiment_snippets(
    product_name: str,
    marketplace,
    focus: str = "risk_only",
    max_results: int = 10
) -> List[SentimentSnippet]:
    """
    Search for sentiment snippets focused on risk signals.
    
    Simplified version - only searches for negative keywords.
    """
    risk_keywords = ["scam", "broke", "defect", "return", "refund", "fake", "broken", "cheap quality"]
    
    snippets = []
    
    # Build search query
    query = f"{product_name} " + " OR ".join(risk_keywords[:3])
    
    try:
        # Use DuckDuckGo or similar (simplified)
        # In real implementation, call tools/sentiment_search.py
        # For now, return empty (placeholder)
        logger.debug(f"Searching for risk signals: {query}")
        
        # TODO: Implement actual search
        # snippets = await duckduckgo_search(query, max_results)
        
    except Exception as e:
        logger.warning(f"Search failed: {e}")
    
    return snippets


def analyze_risk_patterns(
    snippets: List[SentimentSnippet],
    product_title: str
) -> RiskAnalysis:
    """
    Analyze snippets for risk patterns (no LLM needed for basic detection).
    """
    red_flags = []
    scam_mentions = 0
    defect_mentions = 0
    refund_complaints = 0
    
    if not snippets:
        # No snippets = unknown risk
        return RiskAnalysis(
            snippets=[],
            red_flags=[],
            is_risky=False
        )
    
    # Pattern matching
    for snippet in snippets:
        text_lower = snippet.text.lower()
        
        if any(word in text_lower for word in ["scam", "fake", "counterfeit"]):
            scam_mentions += 1
            red_flags.append("scam mentions")
        
        if any(word in text_lower for word in ["broke", "broken", "defect", "stopped working"]):
            defect_mentions += 1
            red_flags.append("defect reports")
        
        if any(word in text_lower for word in ["refund", "return", "money back"]):
            refund_complaints += 1
            red_flags.append("refund complaints")
    
    # Remove duplicates
    red_flags = list(set(red_flags))
    
    # Risk threshold from config
    is_risky = len(red_flags) > settings.MAX_RISK_FLAGS
    
    return RiskAnalysis(
        snippets=snippets,
        red_flags=red_flags,
        scam_mentions=scam_mentions,
        defect_mentions=defect_mentions,
        refund_complaints=refund_complaints,
        is_risky=is_risky
    )
