"""WebSocket connection manager — singleton broadcaster for all connected dashboard clients."""
import json
import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.append(ws)
        logger.info("ws client connected (total=%d)", len(self._connections))

    def disconnect(self, ws: WebSocket) -> None:
        self._connections.remove(ws)
        logger.info("ws client disconnected (total=%d)", len(self._connections))

    async def broadcast(self, msg_type: str, data: Any) -> None:
        if not self._connections:
            return
        payload = json.dumps({"type": msg_type, "data": data}, default=str)
        dead: list[WebSocket] = []
        for ws in self._connections:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.remove(ws)


# Module-level singleton shared across the whole backend process
manager = ConnectionManager()
