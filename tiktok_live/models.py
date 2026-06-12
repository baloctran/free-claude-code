"""SQLAlchemy ORM models for TikTok Live Tracker."""

from datetime import UTC, datetime

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    username: Mapped[str] = mapped_column(unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(nullable=False)
    tiktok_username: Mapped[str | None] = mapped_column(nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(default=_now)

    sessions: Mapped[list[LiveSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class LiveSession(Base):
    __tablename__ = "live_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    tiktok_username: Mapped[str] = mapped_column(nullable=False)
    started_at: Mapped[datetime] = mapped_column(default=_now)
    ended_at: Mapped[datetime | None] = mapped_column(nullable=True, default=None)
    status: Mapped[str] = mapped_column(default="active")
    max_viewers: Mapped[int] = mapped_column(default=0)

    user: Mapped[User] = relationship(back_populates="sessions")
    gifts: Mapped[list[Gift]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    comments: Mapped[list[Comment]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    likes: Mapped[list[Like]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class Gift(Base):
    __tablename__ = "gifts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("live_sessions.id"), nullable=False
    )
    sender_id: Mapped[str] = mapped_column(default="")
    sender_name: Mapped[str] = mapped_column(default="Unknown")
    gift_id: Mapped[int] = mapped_column(default=0)
    gift_name: Mapped[str] = mapped_column(default="Unknown Gift")
    gift_count: Mapped[int] = mapped_column(default=1)
    diamond_value: Mapped[int] = mapped_column(default=0)
    timestamp: Mapped[datetime] = mapped_column(default=_now)

    session: Mapped[LiveSession] = relationship(back_populates="gifts")


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("live_sessions.id"), nullable=False
    )
    sender_id: Mapped[str] = mapped_column(default="")
    sender_name: Mapped[str] = mapped_column(default="Unknown")
    text: Mapped[str] = mapped_column(Text, default="")
    timestamp: Mapped[datetime] = mapped_column(default=_now)

    session: Mapped[LiveSession] = relationship(back_populates="comments")


class Like(Base):
    __tablename__ = "likes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("live_sessions.id"), nullable=False
    )
    sender_id: Mapped[str] = mapped_column(default="")
    sender_name: Mapped[str] = mapped_column(default="Unknown")
    count: Mapped[int] = mapped_column(default=1)
    timestamp: Mapped[datetime] = mapped_column(default=_now)

    session: Mapped[LiveSession] = relationship(back_populates="likes")
