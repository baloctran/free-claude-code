"""TikTok Live Tracker — standalone FastAPI application."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .database import init_db
from .routes.auth import router as auth_router
from .routes.sessions import router as sessions_router
from .routes.ws import router as ws_router
from .tracker import tracking_manager

_static = Path(__file__).parent / "static"


@asynccontextmanager
async def _lifespan(app: FastAPI):
    init_db()
    yield
    await tracking_manager.stop_all()


def create_app() -> FastAPI:
    app = FastAPI(
        title="TikTok Live Tracker",
        description="Track gifts, comments and live hours from TikTok live streams.",
        version="1.0.0",
        lifespan=_lifespan,
    )

    app.include_router(auth_router, prefix="/api")
    app.include_router(sessions_router, prefix="/api")
    app.include_router(ws_router)

    app.mount("/static", StaticFiles(directory=str(_static)), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(str(_static / "index.html"))

    @app.get("/dashboard", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(str(_static / "dashboard.html"))

    @app.get("/session/{session_id}", include_in_schema=False)
    def session_view(session_id: int) -> FileResponse:
        return FileResponse(str(_static / "session.html"))

    return app
