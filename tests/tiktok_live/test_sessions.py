"""Integration tests for TikTok Live Tracker API routes."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("TIKTOK_SECRET_KEY", "test-secret-for-sessions")


@pytest.fixture()
def client(tmp_path):
    # Use a file-based SQLite in tmp dir so the engine is shared consistently
    db_file = tmp_path / "test.db"
    os.environ["TIKTOK_DB_PATH"] = str(db_file)

    # Re-import to pick up the new engine path

    import tiktok_live.database as db_module

    new_engine = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}
    )
    new_session = sessionmaker(autocommit=False, autoflush=False, bind=new_engine)

    # Patch module-level engine and SessionLocal
    original_engine = db_module.engine
    original_session = db_module.SessionLocal
    db_module.engine = new_engine
    db_module.SessionLocal = new_session

    # Create tables on the patched engine
    db_module.init_db()

    # Reload tracker to pick up new SessionLocal
    import tiktok_live.tracker as tracker_module
    from tiktok_live.app import create_app

    original_tracker_session = tracker_module.SessionLocal
    tracker_module.SessionLocal = new_session

    app = create_app()

    with TestClient(app, raise_server_exceptions=True) as c:
        yield c

    # Restore
    db_module.engine = original_engine
    db_module.SessionLocal = original_session
    tracker_module.SessionLocal = original_tracker_session
    os.environ.pop("TIKTOK_DB_PATH", None)


def test_register_and_login(client):
    res = client.post(
        "/api/auth/register",
        json={
            "username": "testidol",
            "email": "testidol@example.com",
            "password": "password123",
            "tiktok_username": "my_tiktok",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["username"] == "testidol"
    assert data["tiktok_username"] == "my_tiktok"

    res = client.post(
        "/api/auth/login", json={"username": "testidol", "password": "password123"}
    )
    assert res.status_code == 200
    assert "access_token" in res.json()


def test_register_duplicate_username(client):
    client.post(
        "/api/auth/register",
        json={
            "username": "dupuser",
            "email": "dup1@example.com",
            "password": "pass123",
        },
    )
    res = client.post(
        "/api/auth/register",
        json={
            "username": "dupuser",
            "email": "dup2@example.com",
            "password": "pass123",
        },
    )
    assert res.status_code == 400
    assert "Username" in res.json()["detail"]


def test_login_wrong_password(client):
    client.post(
        "/api/auth/register",
        json={
            "username": "wrongpass",
            "email": "wrongpass@example.com",
            "password": "correct123",
        },
    )
    res = client.post(
        "/api/auth/login", json={"username": "wrongpass", "password": "wrong"}
    )
    assert res.status_code == 401


def test_get_me(client):
    token = _get_token(client, "meuser", "me@example.com", "pass123")
    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["username"] == "meuser"


def test_list_sessions_empty(client):
    token = _get_token(client, "nosessions", "nosess@example.com", "pass123")
    res = client.get("/api/sessions", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json() == []


def test_session_stats_404(client):
    token = _get_token(client, "statsuser", "stats@example.com", "pass123")
    res = client.get(
        "/api/sessions/99999/stats", headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 404


def test_unauthenticated_access(client):
    res = client.get("/api/sessions")
    assert res.status_code in (401, 403)


def _get_token(client, username: str, email: str, password: str) -> str:
    client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    res = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    return res.json()["access_token"]
