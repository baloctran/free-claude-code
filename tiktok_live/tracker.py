"""TikTok live session tracker using TikTokLive 5.x library."""

import asyncio
import contextlib
from datetime import UTC, datetime
from typing import Any

from loguru import logger

from .database import SessionLocal
from .models import Comment, Gift, Like, LiveSession
from .ws_manager import ws_manager


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _user_id(user) -> str:
    return str(getattr(user, "userId", "") or getattr(user, "user_id", "") or "")


def _user_name(user) -> str:
    return (
        getattr(user, "nickname", None) or getattr(user, "uniqueId", None) or "Unknown"
    )


class SessionTracker:
    """Tracks a single TikTok live session in a background asyncio task."""

    def __init__(self, session_id: int, tiktok_username: str) -> None:
        self.session_id = session_id
        self.tiktok_username = tiktok_username
        self._task: asyncio.Task | None = None
        self._client: Any = None

    async def _broadcast(self, data: dict) -> None:
        await ws_manager.broadcast(self.session_id, data)

    def _mark_session(self, status: str) -> None:
        db = SessionLocal()
        try:
            session = (
                db.query(LiveSession).filter(LiveSession.id == self.session_id).first()
            )
            if session and session.status != status:
                session.status = status
                if status in ("ended", "error"):
                    session.ended_at = _now()
                db.commit()
        finally:
            db.close()

    async def _run(self) -> None:
        try:
            from TikTokLive import TikTokLiveClient
        except ImportError:
            logger.error(
                "TikTokLive not installed — run: uv add 'TikTokLive>=5.0,<6.0'"
            )
            self._mark_session("error")
            await self._broadcast(
                {"type": "error", "message": "TikTokLive library not installed"}
            )
            return

        client = TikTokLiveClient(unique_id=f"@{self.tiktok_username}")
        self._client = client

        @client.on("connect")
        async def on_connect(event) -> None:
            logger.info("TikTok live connected: @{}", self.tiktok_username)
            await self._broadcast(
                {
                    "type": "connected",
                    "message": f"Connected to @{self.tiktok_username}'s live stream",
                }
            )

        @client.on("disconnect")
        async def on_disconnect(event) -> None:
            logger.info("TikTok live disconnected: @{}", self.tiktok_username)
            self._mark_session("ended")
            await self._broadcast({"type": "disconnected"})

        @client.on("comment")
        async def on_comment(event) -> None:
            db = SessionLocal()
            try:
                comment = Comment(
                    session_id=self.session_id,
                    sender_id=_user_id(event.user),
                    sender_name=_user_name(event.user),
                    text=getattr(event, "comment", "") or "",
                    timestamp=_now(),
                )
                db.add(comment)
                db.commit()
                db.refresh(comment)
                await self._broadcast(
                    {
                        "type": "comment",
                        "id": comment.id,
                        "sender": comment.sender_name,
                        "text": comment.text,
                        "timestamp": comment.timestamp.isoformat(),
                    }
                )
            except Exception:
                logger.exception("Error saving comment")
            finally:
                db.close()

        @client.on("gift")
        async def on_gift(event) -> None:
            gift_data = getattr(event, "gift", None)
            if gift_data is None:
                return

            # Skip intermediate combo events — only record when streak ends
            # TikTokLive 5.x: repeatEnd == 0 means in-progress, 1 means done
            repeat_end = getattr(gift_data, "repeatEnd", None) or getattr(
                gift_data, "repeat_end", None
            )
            if repeat_end is not None and not bool(repeat_end):
                return

            db = SessionLocal()
            try:
                diamond_per = (
                    getattr(gift_data, "diamondCount", 0)
                    or getattr(gift_data, "diamond_count", 0)
                    or 0
                )
                count = (
                    getattr(gift_data, "repeatCount", 1)
                    or getattr(gift_data, "repeat_count", 1)
                    or getattr(gift_data, "count", 1)
                    or 1
                )
                gift_name = (
                    getattr(gift_data, "giftName", None)
                    or getattr(gift_data, "gift_name", None)
                    or getattr(gift_data, "name", None)
                    or "Unknown Gift"
                )
                gift_id = (
                    getattr(gift_data, "giftId", 0)
                    or getattr(gift_data, "gift_id", 0)
                    or getattr(gift_data, "id", 0)
                    or 0
                )
                gift = Gift(
                    session_id=self.session_id,
                    sender_id=_user_id(event.user),
                    sender_name=_user_name(event.user),
                    gift_id=gift_id,
                    gift_name=gift_name,
                    gift_count=count,
                    diamond_value=diamond_per * count,
                    timestamp=_now(),
                )
                db.add(gift)
                db.commit()
                db.refresh(gift)
                await self._broadcast(
                    {
                        "type": "gift",
                        "id": gift.id,
                        "sender": gift.sender_name,
                        "gift_name": gift.gift_name,
                        "gift_count": gift.gift_count,
                        "diamond_value": gift.diamond_value,
                        "timestamp": gift.timestamp.isoformat(),
                    }
                )
            except Exception:
                logger.exception("Error saving gift")
            finally:
                db.close()

        @client.on("like")
        async def on_like(event) -> None:
            db = SessionLocal()
            try:
                like_count = (
                    getattr(event, "likeCount", None)
                    or getattr(event, "like_count", None)
                    or getattr(event, "count", 1)
                    or 1
                )
                like = Like(
                    session_id=self.session_id,
                    sender_id=_user_id(event.user),
                    sender_name=_user_name(event.user),
                    count=like_count,
                    timestamp=_now(),
                )
                db.add(like)
                db.commit()
                await self._broadcast(
                    {
                        "type": "like",
                        "sender": like.sender_name,
                        "count": like.count,
                    }
                )
            except Exception:
                logger.exception("Error saving like")
            finally:
                db.close()

        @client.on("viewer_count")
        async def on_viewer_count(event) -> None:
            count = (
                getattr(event, "viewerCount", 0)
                or getattr(event, "viewer_count", 0)
                or 0
            )
            db = SessionLocal()
            try:
                session = (
                    db.query(LiveSession)
                    .filter(LiveSession.id == self.session_id)
                    .first()
                )
                if session and count > session.max_viewers:
                    session.max_viewers = count
                    db.commit()
            except Exception:
                logger.exception("Error updating viewer count")
            finally:
                db.close()
            await self._broadcast({"type": "viewers", "count": count})

        try:
            await client.start()
        except Exception as exc:
            logger.error("TikTok client error: @{} — {}", self.tiktok_username, exc)
            self._mark_session("error")
            await self._broadcast({"type": "error", "message": str(exc)})

    async def start(self) -> None:
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._client:
            try:
                await self._client.stop()
            except Exception:
                with contextlib.suppress(Exception):
                    await self._client.disconnect()
        if self._task and not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._mark_session("ended")


class TrackingManager:
    """Manages all active TikTok live tracking sessions."""

    def __init__(self) -> None:
        self._trackers: dict[int, SessionTracker] = {}

    async def start_session(self, session_id: int, tiktok_username: str) -> None:
        if session_id in self._trackers:
            await self._trackers[session_id].stop()
        tracker = SessionTracker(session_id, tiktok_username)
        self._trackers[session_id] = tracker
        await tracker.start()

    async def stop_session(self, session_id: int) -> None:
        if tracker := self._trackers.pop(session_id, None):
            await tracker.stop()

    def is_active(self, session_id: int) -> bool:
        return session_id in self._trackers

    async def stop_all(self) -> None:
        for tracker in list(self._trackers.values()):
            await tracker.stop()
        self._trackers.clear()


tracking_manager = TrackingManager()
