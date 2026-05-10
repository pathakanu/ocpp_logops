"""WebSocket endpoint — /ws — streams live events to connected dashboard clients."""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.websocket.manager import manager

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await manager.connect(ws)
    try:
        while True:
            # Keep the connection alive; we only broadcast server→client
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(ws)
