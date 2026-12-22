"""Structured JSON logs and the request guard. Values that may be confidential are never logged."""
from __future__ import annotations

from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
import re
from time import monotonic
import traceback
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.config import load_settings

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
logger = logging.getLogger("cortex.request")

LOCAL_ORIGINS = ("http://127.0.0.1:3000", "http://localhost:3000")
MAX_JSON_BODY = 2 * 1024 * 1024
MULTIPART_OVERHEAD = 1024 * 1024
# These libraries log endpoints, headers or full request bodies below WARNING.
QUIET_LOGGERS = ("azure", "openai", "httpx", "httpx2", "httpcore", "httpcore2", "urllib3", "sqlalchemy.engine", "msal")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        if request_id.get():
            entry["request_id"] = request_id.get()
        entry.update(getattr(record, "fields", {}))
        if record.exc_info and record.exc_info[0]:
            # Exception messages can embed endpoints, SQL or customer values: keep type and frames only.
            entry["error"] = record.exc_info[0].__name__
            entry["frames"] = [
                f"{frame.filename}:{frame.lineno}:{frame.name}" for frame in traceback.extract_tb(record.exc_info[2])[-8:]
            ]
        return json.dumps(entry, default=str)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper() if level.upper() in logging.getLevelNamesMapping() else "INFO")
    for name in QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True
    # Replaced by the request log below, which omits query strings.
    logging.getLogger("uvicorn.access").disabled = True


def log_event(target: logging.Logger, event: str, *, level: int = logging.INFO, **fields: Any) -> None:
    target.log(level, event, extra={"fields": {key: value for key, value in fields.items() if value is not None}})


def _origin_allowed(headers: Headers) -> bool:
    origin = headers.get("origin")
    if origin is None or origin in LOCAL_ORIGINS:
        return True
    return urlsplit(origin).netloc in {headers.get("host"), headers.get("x-forwarded-host")} - {None, ""}


class RequestGuard:
    """Request id, body limit, local cross-origin write protection and one log line per request."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        supplied = headers.get("x-request-id", "")
        current = supplied if re.fullmatch(r"[A-Za-z0-9-]{8,64}", supplied) else uuid4().hex
        scope.setdefault("state", {})["request_id"] = current
        token = request_id.set(current)
        started = monotonic()
        status = 500
        settings = load_settings()
        multipart = headers.get("content-type", "").startswith("multipart/form-data")
        limit = settings.max_upload_bytes + MULTIPART_OVERHEAD if multipart else MAX_JSON_BODY
        received = 0

        async def bounded_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise HTTPException(413, {"code": "request_too_large", "message": "The request body is too large."})
            return message

        async def tracked_send(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["x-request-id"] = current
            await send(message)

        try:
            declared = headers.get("content-length", "0")
            if declared.isdigit() and int(declared) > limit:
                await self._refuse(413, "request_too_large", "The request body is too large.")(scope, receive, tracked_send)
            # Deployed writes are origin-checked by the web gateway, the only caller of the internal API.
            elif not settings.deployed and scope["method"] not in {"GET", "HEAD", "OPTIONS"} and not _origin_allowed(headers):
                await self._refuse(403, "origin_denied", "Cross-origin writes are not allowed.")(scope, receive, tracked_send)
            else:
                await self.app(scope, bounded_receive, tracked_send)
        finally:
            route = getattr(scope.get("route"), "path", None)
            quiet = route is not None and route.startswith("/api/v1/health") and status < 400
            log_event(
                logger,
                "request",
                level=logging.DEBUG if quiet else logging.WARNING if status >= 500 else logging.INFO,
                method=scope["method"],
                # Template, not path: record identities appear in paths.
                route=route or "unmatched",
                workspace_id=(scope.get("path_params") or {}).get("workspace_id"),
                status=status,
                duration_ms=round((monotonic() - started) * 1000),
            )
            request_id.reset(token)

    @staticmethod
    def _refuse(status: int, code: str, message: str) -> JSONResponse:
        return JSONResponse({"detail": {"code": code, "message": message}}, status_code=status)
