from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.settings import get_settings


@lru_cache
def get_engine():
    """Create one reusable database engine for this process."""

    return create_engine(
        get_settings().database_url,
        pool_size=2,
        max_overflow=1,
        pool_pre_ping=True,
        pool_recycle=1800,
    )


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Create sessions bound to the Planning Service engine."""

    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that opens and closes one database session."""

    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()
