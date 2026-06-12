"""WebSocket route for real-time live session events."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..auth import decode_token
from ..database import get_db
from ..models import LiveSession
from ..ws_manager import ws_manager

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(
    session_id: int, websocket: WebSocket, token: str = ""
) -> None:
    if not token:
        await websocket.close(code=4001, reason="Missing token")
        return

    try:
        user_id = decode_token(token)
    except Exception:
        await websocket.close(code=4001, reason="Invalid token")
        return

    db = next(get_db())
    try:
        session = (
            db.query(LiveSession)
            .filter(
                LiveSession.id == session_id,
                LiveSession.user_id == user_id,
            )
            .first()
        )
        if not session:
            await websocket.close(code=4004, reason="Session not found")
            return
    finally:
        db.close()

    await ws_manager.connect(session_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(session_id, websocket)
