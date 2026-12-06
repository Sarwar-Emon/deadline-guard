import logging
import time

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool

from .models import Base

log = logging.getLogger("deadline_guard.db")


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        kwargs: dict = {"connect_args": {"check_same_thread": False}}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
        return create_engine(url, **kwargs)
    return create_engine(url, pool_pre_ping=True)


def init_db(engine: Engine, tries: int = 20, delay: float = 2.0) -> None:
    """Create tables. Postgres may need a few seconds to start, so we retry."""
    for attempt in range(1, tries + 1):
        try:
            Base.metadata.create_all(engine)
            return
        except OperationalError:
            if attempt == tries:
                raise
            log.warning("Database not ready (attempt %s/%s), waiting...", attempt, tries)
            time.sleep(delay)
