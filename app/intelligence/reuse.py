"""Recent provider answers, so opening a dashboard twice does not pay for the same read twice.

Callers check authorization before they look here, and keys start with a dataset version id, which belongs to one workspace.
"""
from __future__ import annotations

from collections import OrderedDict
from threading import Lock
from time import monotonic
from typing import Any

SECONDS = 120
MAX_ENTRIES = 48
MAX_ROWS = 20_000

# shortcut: answers live in this process, move to a shared store if the API ever runs more than one replica
_lock = Lock()
_answers: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()


def recall(key: str) -> dict[str, Any] | None:
    with _lock:
        found = _answers.get(key)
        if found is None:
            return None
        if monotonic() - found[0] > SECONDS:
            del _answers[key]
            return None
        return found[1]


def remember(key: str, answer: dict[str, Any]) -> None:
    if len(answer.get("records") or []) > MAX_ROWS:
        return
    with _lock:
        _answers[key] = (monotonic(), answer)
        _answers.move_to_end(key)
        while len(_answers) > MAX_ENTRIES:
            _answers.popitem(last=False)


def clear() -> None:
    with _lock:
        _answers.clear()
