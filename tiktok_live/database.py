"""SQLAlchemy database setup for TikTok Live Tracker."""

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

_db_path = os.getenv(
    "TIKTOK_DB_PATH", str(Path(__file__).parent.parent / "tiktok_live.db")
)
engine = create_engine(
    f"sqlite:///{_db_path}", connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
