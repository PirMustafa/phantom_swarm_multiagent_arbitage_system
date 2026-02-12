"""LangGraph-style pipeline orchestration for the arbitrage system."""
import asyncio
import uuid
from datetime import datetime
from typing import Optional

from models import ArbitrageState, FilterThresholds
from agents.scout_agent import run_scout
from agents.sentinel_agent import run_sentinel
from agents.analyst_agent import run_analyst
from health import HealthMonitor
from database import ArbitrageDB
from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class ArbitragePipeline:
    """
    Orchestrates the 3-agent pipeline:
    Scout -> Sentinel -> Analyst
    
    Each agent processes the shared state sequentially.
    """
    
    def __init__(self):
        self.health_monitor = HealthMonitor(
            failure_threshold=settings.FAILURE_THRESHOLD,
            cooldown_seconds=settings.CIRCUIT_COOLDOWN_SECONDS
        )
        self.db = ArbitrageDB()
    
    async def initialize(self):
        """Initialize database schema."""
        await self.db.init_schema()
        logger.info("Pipeline initialized")
    
    def create_initial_state(
        self,
        category: str,
        marketplace: str = "US",
        thresholds: Optional[FilterThresholds] = None
    ) -> ArbitrageState:
        """Create the initial pipeline state."""
        return ArbitrageState(
            category=category,
            marketplace=marketplace,
            thresholds=thresholds or FilterThresholds(),
            candidates=[],
            errors=[],
            run_id=str(uuid.uuid4()),
            reports=[]
        )
    
    async def run(
        self,
        category: str,
        marketplace: str = "US",
        thresholds: Optional[FilterThresholds] = None,
        skip_sentinel: bool = False,
        skip_analyst: bool = False
    ) -> ArbitrageState:
        """
        Run the full pipeline.
        
        Args:
            category: Product category/keyword to search
            marketplace: Target marketplace (US, UK, DE, etc.)
            thresholds: Custom filter thresholds
            skip_sentinel: Skip risk validation
            skip_analyst: Skip learning/analysis
        
        Returns:
            Final pipeline state
        """
        await self.initialize()
        
        state = self.create_initial_state(category, marketplace, thresholds)
        run_id = state['run_id']
        
        logger.info(f"Pipeline started | Run: {run_id} | Category: {category} | Market: {marketplace}")
        
        try:
            # Stage 1: Scout — Find candidates
            logger.info("=" * 60)
            state = await run_scout(state, self.health_monitor)
            logger.info(f"Scout found {len(state['candidates'])} candidates")
            
            if not state['candidates']:
                logger.warning("No candidates found. Pipeline ending early.")
                return state
            
            # Stage 2: Sentinel — Risk validation
            if not skip_sentinel:
                logger.info("=" * 60)
                state = await run_sentinel(state, self.health_monitor)
                
                risky = sum(1 for c in state['candidates'] if c.risk_analysis and c.risk_analysis.is_risky)
                logger.info(f"Sentinel: {risky}/{len(state['candidates'])} flagged as risky")
            
            # Stage 3: Analyst — Learning & reporting
            if not skip_analyst:
                logger.info("=" * 60)
                state = await run_analyst(state)
            
            # Save candidates to DB
            for candidate in state['candidates']:
                await self.db.insert_candidate(candidate, run_id)
            
            logger.info(f"Pipeline complete | {len(state['candidates'])} candidates saved")
            
        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
            state['errors'].append(str(e))
        
        return state
    
    def get_health_status(self) -> dict:
        """Get health status of all services."""
        return self.health_monitor.get_status()


# Convenience function
async def run_pipeline(category: str, marketplace: str = "US") -> ArbitrageState:
    """Quick-run the full pipeline."""
    pipeline = ArbitragePipeline()
    return await pipeline.run(category, marketplace)
