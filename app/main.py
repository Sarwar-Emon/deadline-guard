import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import sessionmaker

from .config import DEV_SECRET, Settings, get_settings
from .db import init_db, make_engine
from .jobs import start_scheduler
from .ratelimit import RateLimiter
from .routers import auth, items, me, news, notifications, pathway, routes, start_guide, timeline

log = logging.getLogger("deadline_guard")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    if settings.environment == "production" and (
            settings.secret_key == DEV_SECRET or len(settings.secret_key) < 32):
        raise RuntimeError("Set SECRET_KEY to a random string of at least 32 characters.")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = make_engine(settings.database_url_fixed())
        init_db(engine)
        app.state.engine = engine
        app.state.sessionmaker = sessionmaker(engine, expire_on_commit=False)
        scheduler = None
        if settings.scheduler_enabled:
            scheduler = start_scheduler(app.state.sessionmaker, settings)
        yield
        if scheduler:
            scheduler.shutdown(wait=False)
        engine.dispose()

    app = FastAPI(title="Deadline Guard", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.auth_limiter = RateLimiter(settings.auth_attempts_per_minute)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.get("/health")
    def health():
        return {"status": "ok"}

    for r in (auth.router, me.router, items.router, timeline.router,
              pathway.router, routes.router, start_guide.router, news.router, notifications.router):
        app.include_router(r)

    static = Path(settings.static_dir) if settings.static_dir else None
    if static and static.is_dir():
        app.mount("/", StaticFiles(directory=static, html=True), name="web")  # last, so /api wins
    return app


app = create_app()
