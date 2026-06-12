"""WebSocket connection manager for TikTok Live Tracker."""

from fastapi import WebSocket
from loguru import logger


class WebSocketManager:
    """Manages WebSocket connections keyed by live session ID."""

    def __init__(self) -> None:
        self._connections: dict[int, list[WebSocket]] = {}

    async def connect(self, session_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.setdefault(session_id, []).append(ws)
        logger.debug("WS connected: session_id={}", session_id)

    def disconnect(self, session_id: int, ws: WebSocket) -> None:
        conns = self._connections.get(session_id, [])
        if ws in conns:
            conns.remove(ws)
        logger.debug("WS disconnected: session_id={}", session_id)

    async def broadcast(self, session_id: int, data: dict) -> None:
        conns = list(self._connections.get(session_id, []))
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(session_id, ws)

    def connection_count(self, session_id: int) -> int:
        return len(self._connections.get(session_id, []))


ws_manager = WebSocketManager()
