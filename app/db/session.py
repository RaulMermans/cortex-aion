"""SQLAlchemy engine and session lifecycle. Foreign keys are enabled for SQLite."""
from __future__ import annotations

from collections.abc import Generator, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Optional

from fastapi import Depends
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

SessionFactory = sessionmaker[Session]

_engine: Optional[Engine] = None
_SessionLocal: Optional[SessionFactory] = None
# Set only by the public demonstration, where each visitor works on their own copy.
_request_factory: ContextVar[Optional[SessionFactory]] = ContextVar("request_factory", default=None)


def _enable_sqlite_foreign_keys(engine: Engine) -> None:
    if engine.dialect.name != "sqlite":
        return

    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def init_engine(database_url: str) -> Engine:
    global _engine, _SessionLocal
    reset_engine()
    if database_url.startswith("sqlite"):
        options = {"connect_args": {"check_same_thread": False, "timeout": 15}}
    else:
        options = {
            "pool_pre_ping": True,
            "connect_args": {"connect_timeout": 10, "options": "-c statement_timeout=60000"},
        }
    # hide_parameters: bound values include conversation text and must not reach logs.
    _engine = create_engine(database_url, hide_parameters=True, **options)
    _enable_sqlite_foreign_keys(_engine)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False, future=True)
    return _engine


def sqlite_factory(path: Path) -> SessionFactory:
    """Sessions on one existing SQLite file. mode=rw never recreates a file that was removed."""
    engine = create_engine(
        f"sqlite:///file:{path}?mode=rw&uri=true",
        hide_parameters=True,
        poolclass=NullPool,
        connect_args={"check_same_thread": False, "timeout": 15},
    )
    _enable_sqlite_foreign_keys(engine)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


@contextmanager
def use_session_factory(factory: Optional[SessionFactory]) -> Iterator[None]:
    token = _request_factory.set(factory)
    try:
        yield
    finally:
        _request_factory.reset(token)


def reset_engine() -> None:
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


def get_engine() -> Engine:
    if _engine is None:
        raise RuntimeError("Database engine is not initialised")
    return _engine


def get_session() -> Session:
    factory = _request_factory.get() or _SessionLocal
    if factory is None:
        raise RuntimeError("Database session factory is not initialised")
    return factory()


@contextmanager
def session_scope() -> Iterator[Session]:
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def session_dependency() -> Generator[Session, None, None]:
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# scope="function" commits before the response is sent; the default would report success first.
SessionDep = Depends(session_dependency, scope="function")
