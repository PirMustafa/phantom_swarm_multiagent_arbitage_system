"""
FastAPI server for Arbitrage Hunter web dashboard.
"""

import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path

from utils.logger import get_logger
from api.websocket import router as ws_router
from api.routes import router as api_router
from database import db as _db

logger = get_logger(__name__)

app = FastAPI(
    title="Arbitrage Hunter API",
    version="2.0.0",
    description="AI-powered cross-marketplace arbitrage discovery",
)

# ==================== Middleware ====================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== Routers ====================
app.include_router(ws_router)
app.include_router(api_router, prefix="/api")

# ==================== Static files ====================
web_dir = Path(__file__).parent / "web"
app.mount("/static/css", StaticFiles(directory=str(web_dir / "css")), name="css")
app.mount("/static/js", StaticFiles(directory=str(web_dir / "js")), name="js")
app.mount("/static/assets", StaticFiles(directory=str(web_dir / "assets")), name="assets")

# ==================== Root ====================

@app.get("/", response_class=HTMLResponse)
async def read_root():
    """Serve main dashboard."""
    return FileResponse(web_dir / "index.html")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "version": "2.0.0"}


@app.on_event("startup")
async def startup():
    """Initialise database on server start."""
    await _db.init_schema()
    logger.info("Database ready")


# ==================== Main ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
