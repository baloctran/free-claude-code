"""Session management routes: CRUD + stats + event history."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import Comment, Gift, Like, LiveSession, User
from ..schemas import (
    CommentResponse,
    GiftResponse,
    SessionCreate,
    SessionResponse,
    SessionStats,
    TopGifter,
)
from ..tracker import tracking_manager

router = APIRouter(prefix="/sessions", tags=["sessions"])


def _get_owned_session(session_id: int, user_id: int, db: Session) -> LiveSession:
    session = (
        db.query(LiveSession)
        .filter(
            LiveSession.id == session_id,
            LiveSession.user_id == user_id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.get("", response_model=list[SessionResponse])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LiveSession]:
    return (
        db.query(LiveSession)
        .filter(LiveSession.user_id == current_user.id)
        .order_by(LiveSession.started_at.desc())
        .all()
    )


@router.post("", response_model=SessionResponse, status_code=201)
async def create_session(
    data: SessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LiveSession:
    existing = (
        db.query(LiveSession)
        .filter(
            LiveSession.user_id == current_user.id,
            LiveSession.tiktok_username == data.tiktok_username,
            LiveSession.status == "active",
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=400, detail="Already tracking this TikTok account"
        )

    session = LiveSession(user_id=current_user.id, tiktok_username=data.tiktok_username)
    db.add(session)
    db.commit()
    db.refresh(session)

    await tracking_manager.start_session(session.id, data.tiktok_username)
    return session


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LiveSession:
    return _get_owned_session(session_id, current_user.id, db)


@router.delete("/{session_id}", response_model=SessionResponse)
async def stop_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LiveSession:
    session = _get_owned_session(session_id, current_user.id, db)
    await tracking_manager.stop_session(session_id)
    db.refresh(session)
    return session


@router.get("/{session_id}/gifts", response_model=list[GiftResponse])
def get_gifts(
    session_id: int,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Gift]:
    _get_owned_session(session_id, current_user.id, db)
    return (
        db.query(Gift)
        .filter(Gift.session_id == session_id)
        .order_by(Gift.timestamp.desc())
        .limit(limit)
        .all()
    )


@router.get("/{session_id}/comments", response_model=list[CommentResponse])
def get_comments(
    session_id: int,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Comment]:
    _get_owned_session(session_id, current_user.id, db)
    return (
        db.query(Comment)
        .filter(Comment.session_id == session_id)
        .order_by(Comment.timestamp.desc())
        .limit(limit)
        .all()
    )


@router.get("/{session_id}/stats", response_model=SessionStats)
def get_stats(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionStats:
    session = _get_owned_session(session_id, current_user.id, db)

    total_gifts = (
        db.query(func.count(Gift.id)).filter(Gift.session_id == session_id).scalar()
        or 0
    )
    total_diamonds = (
        db.query(func.sum(Gift.diamond_value))
        .filter(Gift.session_id == session_id)
        .scalar()
        or 0
    )
    total_comments = (
        db.query(func.count(Comment.id))
        .filter(Comment.session_id == session_id)
        .scalar()
        or 0
    )
    total_likes = (
        db.query(func.sum(Like.count)).filter(Like.session_id == session_id).scalar()
        or 0
    )

    top_rows = (
        db.query(
            Gift.sender_name,
            func.sum(Gift.diamond_value).label("total_diamonds"),
            func.sum(Gift.gift_count).label("gift_count"),
        )
        .filter(Gift.session_id == session_id)
        .group_by(Gift.sender_name)
        .order_by(func.sum(Gift.diamond_value).desc())
        .limit(10)
        .all()
    )

    duration_minutes: float | None = None
    end = session.ended_at or datetime.now(UTC).replace(tzinfo=None)
    delta = end - session.started_at
    if delta.total_seconds() > 0:
        duration_minutes = delta.total_seconds() / 60

    return SessionStats(
        total_gifts=int(total_gifts),
        total_diamonds=int(total_diamonds),
        total_comments=int(total_comments),
        total_likes=int(total_likes),
        max_viewers=session.max_viewers,
        duration_minutes=duration_minutes,
        top_gifters=[
            TopGifter(
                sender_name=row.sender_name,
                total_diamonds=int(row.total_diamonds or 0),
                gift_count=int(row.gift_count or 0),
            )
            for row in top_rows
        ],
    )
