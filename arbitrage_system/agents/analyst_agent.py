"""Agent C: Analyst — Learning, pattern recognition, and reporting."""
import json
from typing import List, Dict
from datetime import datetime

from models import ArbitrageState, CandidateProduct, OptimizationReport
from utils.logger import get_logger

logger = get_logger(__name__)


async def run_analyst(state: ArbitrageState) -> ArbitrageState:
    """
    Analyst Agent: Learns from approved/rejected decisions.
    
    - Analyzes patterns in approved vs rejected candidates
    - Generates optimization suggestions
    - Creates summary reports
    
    Args:
        state: Current pipeline state with candidates (some may have decisions)
    
    Returns:
        Updated state with reports
    """
    logger.info("====== Agent C: Analyst (Learning & Optimization) ======")
    
    candidates = state.get('candidates', [])
    
    if not candidates:
        logger.warning("No candidates to analyze")
        return state
    
    # Separate by decision
    approved = [c for c in candidates if c.human_decision == "Approved"]
    rejected = [c for c in candidates if c.human_decision == "Rejected"]
    pending = [c for c in candidates if c.human_decision is None]
    
    # Analyze patterns
    patterns = analyze_patterns(approved, rejected)
    suggestions = generate_suggestions(patterns, candidates)
    
    # Create report
    report = OptimizationReport(
        run_id=state.get('run_id', 'unknown'),
        approved_count=len(approved),
        rejected_count=len(rejected),
        patterns=patterns,
        suggested_rules=suggestions,
        summary=generate_summary(patterns, len(candidates), len(approved), len(rejected)),
        confidence=calculate_confidence(len(candidates), len(approved) + len(rejected)),
        created_at=datetime.now()
    )
    
    state['reports'] = state.get('reports', [])
    state['reports'].append(report)
    
    logger.info(f"====== Agent C Complete: Report generated (confidence: {report.confidence:.0%}) ======")
    return state


def analyze_patterns(approved: List[CandidateProduct], rejected: List[CandidateProduct]) -> List[str]:
    """Identify common patterns in approved vs rejected candidates."""
    patterns = []
    
    if not approved and not rejected:
        return ["Insufficient data for pattern analysis"]
    
    # Margin analysis
    if approved:
        avg_approved_margin = sum(c.gross_margin for c in approved) / len(approved)
        avg_approved_roi = sum(c.roi_percent for c in approved) / len(approved)
        patterns.append(f"Avg approved margin: ${avg_approved_margin:.2f} | ROI: {avg_approved_roi:.1f}%")
    
    if rejected:
        avg_rejected_margin = sum(c.gross_margin for c in rejected) / len(rejected)
        patterns.append(f"Avg rejected margin: ${avg_rejected_margin:.2f}")
        
        # Check if rejections correlate with risk flags
        risky_rejected = [c for c in rejected if c.risk_analysis and c.risk_analysis.is_risky]
        if len(risky_rejected) > len(rejected) * 0.5:
            patterns.append("Most rejections correlated with risk flags")
    
    # STR analysis
    if approved:
        avg_str = sum(c.ebay.str_percent for c in approved) / len(approved)
        patterns.append(f"Approved products avg STR: {avg_str:.1f}%")
    
    return patterns


def generate_suggestions(patterns: List[str], candidates: List[CandidateProduct]) -> Dict[str, str]:
    """Generate optimization suggestions based on patterns."""
    suggestions = {}
    
    if not candidates:
        return suggestions
    
    # Compute stats
    margins = [c.gross_margin for c in candidates]
    rois = [c.roi_percent for c in candidates]
    
    avg_margin = sum(margins) / len(margins) if margins else 0
    avg_roi = sum(rois) / len(rois) if rois else 0
    
    if avg_margin < 5:
        suggestions["increase_margin_threshold"] = "Consider raising minimum margin to $5+ to filter low-profit items"
    
    if avg_roi < 20:
        suggestions["focus_higher_roi"] = "ROI averaging below 20%. Focus on categories with higher price spreads."
    
    risky = [c for c in candidates if c.risk_analysis and c.risk_analysis.is_risky]
    if len(risky) > len(candidates) * 0.3:
        suggestions["review_categories"] = "30%+ candidates flagged as risky. Consider switching categories."
    
    return suggestions


def generate_summary(patterns: List[str], total: int, approved: int, rejected: int) -> str:
    """Generate a human-readable summary."""
    pending = total - approved - rejected
    
    summary = f"Analysis of {total} candidates: {approved} approved, {rejected} rejected, {pending} pending review."
    
    if approved > 0:
        approval_rate = approved / max(approved + rejected, 1) * 100
        summary += f" Approval rate: {approval_rate:.0f}%."
    
    if patterns:
        summary += f" Key patterns: {'; '.join(patterns[:3])}"
    
    return summary


def calculate_confidence(total_candidates: int, decided_count: int) -> float:
    """Calculate confidence score based on data volume."""
    if total_candidates == 0:
        return 0.0
    
    # More decisions = higher confidence
    decision_ratio = min(decided_count / total_candidates, 1.0)
    volume_factor = min(total_candidates / 50, 1.0)  # 50+ candidates = full volume confidence
    
    return (decision_ratio * 0.6 + volume_factor * 0.4)
