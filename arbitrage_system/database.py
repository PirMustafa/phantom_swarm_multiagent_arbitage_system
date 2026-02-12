"""
Database operations using aiosqlite.

Full CRUD for:
  - candidates  (scan results persisted)
  - runs        (scan history)
  - analyses    (product analysis history)
  - settings    (user preferences)
"""

import json
import uuid
import aiosqlite
from pathlib import Path
from typing import List, Optional
from datetime import datetime

from utils.logger import get_logger
from config import settings

logger = get_logger(__name__)

DB_PATH = settings.DB_PATH


def _now() -> str:
    return datetime.utcnow().isoformat()


def _generate_id() -> str:
    return uuid.uuid4().hex[:12]


class ArbitrageDB:
    """Async SQLite database for the arbitrage system."""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or DB_PATH
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------
    async def init_schema(self):
        """Create / migrate all tables."""
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.executescript(_SCHEMA_SQL)
            logger.info("Database schema initialised (%s)", self.db_path)

    # ------------------------------------------------------------------
    # Runs
    # ------------------------------------------------------------------
    async def create_run(self, category: str, marketplace: str) -> str:
        run_id = _generate_id()
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                """INSERT INTO runs
                   (run_id, category, marketplace, status,
                    candidates_found, approved_count, rejected_count, created_at)
                   VALUES (?, ?, ?, 'running', 0, 0, 0, ?)""",
                (run_id, category, marketplace, _now()),
            )
            await conn.commit()
        return run_id

    async def finish_run(self, run_id: str, candidates_found: int):
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "UPDATE runs SET status='completed', candidates_found=? WHERE run_id=?",
                (candidates_found, run_id),
            )
            await conn.commit()

    async def fail_run(self, run_id: str, error_msg: str):
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "UPDATE runs SET status='failed' WHERE run_id=?", (run_id,)
            )
            await conn.commit()

    async def get_runs(self, limit: int = 50) -> List[dict]:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cur = await conn.execute(
                "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
            )
            return [dict(r) for r in await cur.fetchall()]

    # ------------------------------------------------------------------
    # Candidates
    # ------------------------------------------------------------------
    async def insert_candidate(self, run_id: str, data: dict) -> int:
        async with aiosqlite.connect(self.db_path) as conn:
            cur = await conn.execute(
                """INSERT INTO candidates
                   (run_id,
                    ebay_title, ebay_price, ebay_url,
                    ebay_sold_count, ebay_str_percent, ebay_success_percent,
                    ebay_avg_sold_price,
                    amazon_title, amazon_price, amazon_url, amazon_asin,
                    amazon_image_url, amazon_rating, amazon_review_count,
                    gross_margin, roi_percent, currency, marketplace,
                    risk_flags, is_risky,
                    human_decision, rejection_reason, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    run_id,
                    data.get("ebay_title"),
                    data.get("ebay_price"),
                    data.get("ebay_url"),
                    data.get("ebay_sold_count", 0),
                    data.get("ebay_str_percent", 0),
                    data.get("ebay_success_percent", 0),
                    data.get("ebay_avg_sold_price"),
                    data.get("amazon_title"),
                    data.get("amazon_price"),
                    data.get("amazon_url"),
                    data.get("amazon_asin"),
                    data.get("amazon_image_url"),
                    data.get("amazon_rating", 0),
                    data.get("amazon_review_count", 0),
                    data.get("gross_margin", 0),
                    data.get("roi_percent", 0),
                    data.get("currency", "USD"),
                    data.get("marketplace", "US"),
                    data.get("risk_flags", ""),
                    data.get("is_risky", False),
                    None,
                    None,
                    _now(),
                ),
            )
            await conn.commit()
            return cur.lastrowid

    async def get_candidates(
        self,
        decision: Optional[str] = None,
        run_id: Optional[str] = None,
        page: int = 1,
        per_page: int = 50,
    ) -> tuple:
        """Paginated candidates. Returns (rows, total_count)."""
        conditions: list[str] = []
        params: list = []
        if decision == "pending":
            conditions.append("human_decision IS NULL")
        elif decision:
            conditions.append("human_decision = ?")
            params.append(decision)
        if run_id:
            conditions.append("run_id = ?")
            params.append(run_id)

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            count_cur = await conn.execute(
                f"SELECT COUNT(*) FROM candidates {where}", params
            )
            total = (await count_cur.fetchone())[0]

            offset = (page - 1) * per_page
            cur = await conn.execute(
                f"SELECT * FROM candidates {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                params + [per_page, offset],
            )
            rows = [dict(r) for r in await cur.fetchall()]
        return rows, total

    async def update_decision(self, candidate_id: int, decision: str,
                              reason: Optional[str] = None):
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "UPDATE candidates SET human_decision=?, rejection_reason=? WHERE id=?",
                (decision, reason, candidate_id),
            )
            # refresh run counts
            cur = await conn.execute(
                "SELECT run_id FROM candidates WHERE id=?", (candidate_id,)
            )
            row = await cur.fetchone()
            if row:
                run_id = row[0]
                cur2 = await conn.execute(
                    """SELECT
                         SUM(CASE WHEN human_decision='Approved' THEN 1 ELSE 0 END),
                         SUM(CASE WHEN human_decision='Rejected' THEN 1 ELSE 0 END)
                       FROM candidates WHERE run_id=?""",
                    (run_id,),
                )
                r = await cur2.fetchone()
                await conn.execute(
                    "UPDATE runs SET approved_count=?, rejected_count=? WHERE run_id=?",
                    (r[0] or 0, r[1] or 0, run_id),
                )
            await conn.commit()

    # ------------------------------------------------------------------
    # Analyses (product analyser history)
    # ------------------------------------------------------------------
    async def save_analysis(self, data: dict) -> int:
        async with aiosqlite.connect(self.db_path) as conn:
            cur = await conn.execute(
                """INSERT INTO analyses
                   (product_name, marketplace, recommendation, reasoning,
                    composite_score, demand_score, profit_potential,
                    quality_score, social_trend_score,
                    ebay_price, amazon_price, margin,
                    is_hidden_gem, is_fast_cash,
                    full_json, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    data.get("product_name"),
                    data.get("marketplace", "US"),
                    data.get("recommendation"),
                    data.get("reasoning"),
                    data.get("composite_score", 0),
                    data.get("demand_score", 0),
                    data.get("profit_potential", 0),
                    data.get("quality_score", 0),
                    data.get("social_trend_score", 0),
                    (data.get("ebay") or {}).get("price"),
                    (data.get("amazon") or {}).get("price"),
                    data.get("estimated_margin_per_unit", 0),
                    data.get("is_hidden_gem", False),
                    data.get("is_fast_cash", False),
                    json.dumps(data),
                    _now(),
                ),
            )
            await conn.commit()
            return cur.lastrowid

    async def get_analyses(self, limit: int = 50) -> List[dict]:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cur = await conn.execute(
                "SELECT * FROM analyses ORDER BY created_at DESC LIMIT ?", (limit,)
            )
            return [dict(r) for r in await cur.fetchall()]

    async def get_analysis_detail(self, analysis_id: int) -> Optional[dict]:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cur = await conn.execute(
                "SELECT * FROM analyses WHERE id=?", (analysis_id,)
            )
            row = await cur.fetchone()
            return dict(row) if row else None

    # ------------------------------------------------------------------
    # Dashboard KPIs
    # ------------------------------------------------------------------
    async def get_dashboard_stats(self) -> dict:
        async with aiosqlite.connect(self.db_path) as conn:
            cur = await conn.execute("SELECT COUNT(*) FROM candidates")
            total = (await cur.fetchone())[0]

            cur = await conn.execute(
                """SELECT
                     SUM(CASE WHEN human_decision='Approved' THEN 1 ELSE 0 END),
                     SUM(CASE WHEN human_decision='Rejected' THEN 1 ELSE 0 END),
                     SUM(CASE WHEN human_decision IS NULL THEN 1 ELSE 0 END)
                   FROM candidates"""
            )
            row = await cur.fetchone()
            approved, rejected, pending = row[0] or 0, row[1] or 0, row[2] or 0

            cur = await conn.execute(
                "SELECT COALESCE(SUM(gross_margin),0) FROM candidates WHERE human_decision='Approved'"
            )
            total_profit = (await cur.fetchone())[0]

            cur = await conn.execute("SELECT COUNT(*) FROM runs")
            total_scans = (await cur.fetchone())[0]

            cur = await conn.execute("SELECT COUNT(*) FROM analyses")
            total_analyses = (await cur.fetchone())[0]

            cur = await conn.execute(
                "SELECT COALESCE(AVG(roi_percent),0) FROM candidates WHERE human_decision='Approved'"
            )
            avg_roi = (await cur.fetchone())[0]

            success_rate = (approved / total * 100) if total > 0 else 0

            return {
                "total_candidates": total,
                "approved": approved,
                "rejected": rejected,
                "pending": pending,
                "total_profit": round(total_profit, 2),
                "total_scans": total_scans,
                "total_analyses": total_analyses,
                "avg_roi": round(avg_roi, 1),
                "success_rate": round(success_rate, 1),
            }

    async def get_chart_data(self) -> dict:
        async with aiosqlite.connect(self.db_path) as conn:
            cur = await conn.execute(
                """SELECT DATE(created_at) as day, COUNT(*),
                          COALESCE(SUM(gross_margin),0)
                   FROM candidates
                   WHERE created_at >= DATE('now','-7 days')
                   GROUP BY DATE(created_at) ORDER BY day"""
            )
            rows = await cur.fetchall()
            days = [r[0] for r in rows]
            counts = [r[1] for r in rows]
            profits = [round(r[2], 2) for r in rows]

            cur = await conn.execute(
                """SELECT category, COUNT(*) FROM runs
                   GROUP BY category ORDER BY COUNT(*) DESC LIMIT 6"""
            )
            cat_rows = await cur.fetchall()

            return {
                "daily_labels": days,
                "daily_candidates": counts,
                "daily_profit": profits,
                "category_labels": [r[0] for r in cat_rows],
                "category_counts": [r[1] for r in cat_rows],
            }

    # ------------------------------------------------------------------
    # User Settings
    # ------------------------------------------------------------------
    async def get_settings(self) -> dict:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cur = await conn.execute("SELECT key, value FROM user_settings")
            rows = await cur.fetchall()
            return {r["key"]: r["value"] for r in rows}

    async def save_settings(self, settings_dict: dict):
        async with aiosqlite.connect(self.db_path) as conn:
            for key, value in settings_dict.items():
                await conn.execute(
                    """INSERT INTO user_settings (key, value)
                       VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                    (key, str(value)),
                )
            await conn.commit()


# ------------------------------------------------------------------
# Schema SQL
# ------------------------------------------------------------------
_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    ebay_title TEXT,
    ebay_price REAL,
    ebay_url TEXT,
    ebay_sold_count INTEGER DEFAULT 0,
    ebay_str_percent REAL DEFAULT 0,
    ebay_success_percent REAL DEFAULT 0,
    ebay_avg_sold_price REAL,
    amazon_title TEXT,
    amazon_price REAL,
    amazon_url TEXT,
    amazon_asin TEXT,
    amazon_image_url TEXT,
    amazon_rating REAL DEFAULT 0,
    amazon_review_count INTEGER DEFAULT 0,
    gross_margin REAL DEFAULT 0,
    roi_percent REAL DEFAULT 0,
    currency TEXT DEFAULT 'USD',
    marketplace TEXT DEFAULT 'US',
    risk_flags TEXT DEFAULT '',
    is_risky BOOLEAN DEFAULT 0,
    human_decision TEXT,
    rejection_reason TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    category TEXT,
    marketplace TEXT,
    status TEXT DEFAULT 'running',
    candidates_found INTEGER DEFAULT 0,
    approved_count INTEGER DEFAULT 0,
    rejected_count INTEGER DEFAULT 0,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_name TEXT,
    marketplace TEXT DEFAULT 'US',
    recommendation TEXT,
    reasoning TEXT,
    composite_score INTEGER DEFAULT 0,
    demand_score INTEGER DEFAULT 0,
    profit_potential INTEGER DEFAULT 0,
    quality_score INTEGER DEFAULT 0,
    social_trend_score INTEGER DEFAULT 0,
    ebay_price REAL,
    amazon_price REAL,
    margin REAL DEFAULT 0,
    is_hidden_gem BOOLEAN DEFAULT 0,
    is_fast_cash BOOLEAN DEFAULT 0,
    full_json TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS user_settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE INDEX IF NOT EXISTS idx_candidates_run ON candidates(run_id);
CREATE INDEX IF NOT EXISTS idx_candidates_decision ON candidates(human_decision);
CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at);
CREATE INDEX IF NOT EXISTS idx_analyses_created ON analyses(created_at);
"""

# Singleton
db = ArbitrageDB()
