"""WebSocket support for real-time updates."""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict, Set
import asyncio

router = APIRouter()

# Active WebSocket connections per run
active_connections: Dict[str, Set[WebSocket]] = {}


@router.websocket("/ws/run/{run_id}")
async def websocket_endpoint(websocket: WebSocket, run_id: str):
    """WebSocket endpoint for real-time pipeline updates."""
    await websocket.accept()
    
    # Register connection
    if run_id not in active_connections:
        active_connections[run_id] = set()
    active_connections[run_id].add(websocket)
    
    try:
        while True:
            # Keep connection alive
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        active_connections[run_id].remove(websocket)
        if not active_connections[run_id]:
            del active_connections[run_id]


async def broadcast_update(run_id: str, message: dict):
    """Broadcast an update to all clients watching a run."""
    if run_id in active_connections:
        disconnected = set()
        for ws in active_connections[run_id]:
            try:
                await ws.send_json(message)
            except:
                disconnected.add(ws)
        
        # Clean up disconnected clients
        active_connections[run_id] -= disconnected
