"""Process-local budgets for work that costs money or memory."""
from __future__ import annotations

from collections import Counter, deque
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock
from time import monotonic

from app.config import Settings
from app.workspaces.errors import WorkspaceError

# shortcut: counters live in this process, move to the database if the API ever runs more than one replica
_lock = Lock()
_active: Counter[str] = Counter()
_started: dict[str, deque[float]] = {}


class LimitExceeded(WorkspaceError):
    status_code = 429
    code = "limit_exceeded"


@contextmanager
def expensive(kind: str, settings: Settings) -> Iterator[None]:
    now = monotonic()
    with _lock:
        started = _started.setdefault(kind, deque())
        while started and now - started[0] > 60:
            started.popleft()
        if _active[kind] >= settings.expensive_concurrency:
            raise LimitExceeded("Too many of these operations are running. Try again when one finishes.")
        if len(started) >= settings.expensive_per_minute:
            raise LimitExceeded("The per-minute limit for this operation was reached. Try again in a minute.")
        started.append(now)
        _active[kind] += 1
    try:
        yield
    finally:
        with _lock:
            _active[kind] -= 1
