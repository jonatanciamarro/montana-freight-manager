"""Application factory do Montana Freight Manager."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app import __version__
from app.api import public_router, router
from app.backup import daily_backup
from app.contracts import HealthRead
from app.core import DomainError, LoginRateLimiter, Settings, utcnow
from app.db import Base, create_engine_for, create_session_factory
from app.middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from app.seeds import bootstrap

logger = logging.getLogger("mfm.backup")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = create_engine_for(settings.database_url)
    session_factory = create_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            daily_backup(
                app.state.settings.database_url,
                app.state.settings.backup_dir,
                keep=app.state.settings.backup_keep,
            )
        except (ValueError, OSError) as exc:
            logger.warning("Backup automatico indisponivel: %s", exc)
        Base.metadata.create_all(app.state.engine)
        with app.state.session_factory() as session:
            bootstrap(session, app.state.settings)
            session.commit()
        yield

    app = FastAPI(
        title="Montana Freight Manager",
        description="E2E Business Operations para operador autonomo de fretes",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.login_limiter = LoginRateLimiter(
        max_attempts=settings.login_max_attempts,
        window_seconds=settings.login_window_seconds,
    )
    app.state.contact_limiter = LoginRateLimiter(
        max_attempts=settings.contact_max_attempts,
        window_seconds=settings.contact_window_seconds,
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)

    @app.get("/health", response_model=HealthRead, tags=["ops"])
    def health(request: Request) -> HealthRead:
        database = "ok"
        try:
            with request.app.state.session_factory() as session:
                session.execute(text("SELECT 1"))
        except Exception:  # noqa: BLE001 - health nunca deve explodir
            database = "error"
        return HealthRead(
            status="ok" if database == "ok" else "degraded",
            version=__version__,
            database=database,
            timestamp=utcnow(),
        )

    @app.exception_handler(DomainError)
    async def _domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    app.include_router(public_router)
    app.include_router(router)

    # PWA compilada (frontend/dist) servida pela propria API, se existir.
    dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()
