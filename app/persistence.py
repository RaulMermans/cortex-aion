"""Startup checks for where application state lives. Enterprise data never lives here."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine, make_url

from app.config import Settings

NETWORK_FILESYSTEMS = {"cifs", "smb3", "smbfs", "nfs", "nfs4", "9p"}
INIT_LOCK_KEY = 4_812_026  # arbitrary application-wide advisory lock id


class UnsafePersistence(RuntimeError):
    """State storage cannot be used safely; startup must not continue."""


def mount_of(path: Path) -> tuple[str, str]:
    """(mount point, filesystem type) holding path. Unknown off Linux."""
    try:
        lines = Path("/proc/self/mounts").read_text().splitlines()
    except OSError:
        return "/", "unknown"
    best = ("/", "unknown")
    for line in lines:
        _device, raw, kind = line.split()[:3]
        point = raw.replace("\\040", " ")
        if path.resolve().is_relative_to(point) and len(point) >= len(best[0]):
            best = (point, kind)
    return best


def sqlite_path(database_url: str) -> Path | None:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or url.database in {None, "", ":memory:"}:
        return None
    return Path(url.database)


def state_durability(settings: Settings) -> str:
    """durable: managed database plus files on a dedicated mount. An EmptyDir mount cannot be told apart."""
    if settings.database_url.startswith("postgresql") and mount_of(settings.data_storage_path)[0] != "/":
        return "durable"
    return "ephemeral" if settings.deployed else "local"


def check_persistence(settings: Settings) -> None:
    database = sqlite_path(settings.database_url)
    if database is not None:
        if mount_of(database.parent)[1] in NETWORK_FILESYSTEMS:
            raise UnsafePersistence("SQLite is not supported on a network filesystem. Use PostgreSQL.")
        database.parent.mkdir(parents=True, exist_ok=True)
    probe = settings.data_storage_path / f".probe-{uuid4().hex}"
    try:
        probe.write_bytes(b"ok")
        probe.unlink()
    except OSError as exc:
        raise UnsafePersistence("CORTEX_DATA_STORAGE_PATH is not writable.") from exc
    if settings.require_durable_state and state_durability(settings) != "durable":
        raise UnsafePersistence("CORTEX_REQUIRE_DURABLE_STATE is set but CORTEX_DATA_STORAGE_PATH is not a mounted volume.")


@contextmanager
def initialization_lock(engine: Engine) -> Iterator[None]:
    """One process migrates and seeds at a time; overlapping revisions wait."""
    if engine.dialect.name == "postgresql":
        connection = engine.connect()
        try:
            connection.execute(text("SET statement_timeout = '180s'"))
            connection.execute(text("SELECT pg_advisory_lock(:key)"), {"key": INIT_LOCK_KEY})
            connection.commit()
            yield
        finally:
            connection.invalidate()  # closing the session releases the lock and drops the timeout
            connection.close()
        return
    database = sqlite_path(str(engine.url))
    if database is None:
        yield
        return
    import fcntl

    with open(f"{database}.init.lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield
