"""Unit tests for TikTok Live Tracker auth module."""

import pytest
from fastapi import HTTPException


@pytest.fixture
def patched_secret(monkeypatch):
    monkeypatch.setenv("TIKTOK_SECRET_KEY", "test-secret")


def test_hash_and_verify(patched_secret):
    from tiktok_live.auth import hash_password, verify_password

    hashed = hash_password("mysecret123")
    assert hashed != "mysecret123"
    assert verify_password("mysecret123", hashed)
    assert not verify_password("wrongpassword", hashed)


def test_create_and_decode_token(patched_secret):
    from tiktok_live.auth import create_token, decode_token

    token = create_token(42)
    assert isinstance(token, str)
    assert decode_token(token) == 42


def test_decode_invalid_token(patched_secret):
    from tiktok_live.auth import decode_token

    with pytest.raises(HTTPException) as exc_info:
        decode_token("not.a.valid.token")
    assert exc_info.value.status_code == 401


def test_decode_tampered_token(patched_secret):
    from tiktok_live.auth import create_token, decode_token

    token = create_token(1) + "tampered"
    with pytest.raises(HTTPException):
        decode_token(token)
