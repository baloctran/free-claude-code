"""Pydantic v2 schemas for TikTok Live Tracker API."""

from datetime import datetime

from pydantic import BaseModel, EmailStr, field_validator


class UserRegister(BaseModel):
    username: str
    email: EmailStr
    password: str
    tiktok_username: str | None = None

    @field_validator("username")
    @classmethod
    def username_valid(cls, v: str) -> str:
        if len(v) < 3 or len(v) > 50:
            raise ValueError("Username must be 3-50 characters")
        if not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError(
                "Username may only contain letters, numbers, hyphens, underscores"
            )
        return v

    @field_validator("password")
    @classmethod
    def password_valid(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("Password must be at least 6 characters")
        return v


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    tiktok_username: str | None
    created_at: datetime
    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class SessionCreate(BaseModel):
    tiktok_username: str

    @field_validator("tiktok_username")
    @classmethod
    def strip_at(cls, v: str) -> str:
        return v.lstrip("@").strip()


class SessionResponse(BaseModel):
    id: int
    tiktok_username: str
    started_at: datetime
    ended_at: datetime | None
    status: str
    max_viewers: int
    model_config = {"from_attributes": True}


class GiftResponse(BaseModel):
    id: int
    sender_name: str
    gift_name: str
    gift_count: int
    diamond_value: int
    timestamp: datetime
    model_config = {"from_attributes": True}


class CommentResponse(BaseModel):
    id: int
    sender_name: str
    text: str
    timestamp: datetime
    model_config = {"from_attributes": True}


class TopGifter(BaseModel):
    sender_name: str
    total_diamonds: int
    gift_count: int


class SessionStats(BaseModel):
    total_gifts: int
    total_diamonds: int
    total_comments: int
    total_likes: int
    max_viewers: int
    duration_minutes: float | None
    top_gifters: list[TopGifter]
