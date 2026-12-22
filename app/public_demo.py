"""Public demonstration profile: a default-deny API over synthetic data, with disposable state per visitor.

Everyone reads one pristine database that is opened read-only. The first change a visitor makes gives them a
private copy of it, so no visitor can see or alter another visitor's work, and forgetting the copy is the reset.
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict, deque
from dataclasses import dataclass
from http.cookies import CookieError, SimpleCookie
import logging
from pathlib import Path
import re
import secrets
import shutil
from threading import Lock
from time import monotonic
from uuid import uuid4

from fastapi import APIRouter, Request
from sqlalchemy import select
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

from app.config import Settings, load_settings
from app.datasets.service import DatasetService
from app.db.models import MembershipRecord, WorkspaceRecord
from app.db.session import SessionFactory, init_engine, session_scope, sqlite_factory, use_session_factory
from app.entities.service import EntityService
from app.intelligence.service import IntelligenceService
from app.observability import log_event
from app.ontology.service import OntologyService
from app.security.local_identity import resolve_local_identity
from app.workspaces.models import HORIZON_ID
from app.workspaces.schemas import WorkspaceConfiguration
from app.workspaces.service import WorkspaceService

logger = logging.getLogger(__name__)

COOKIE = "cortex_demo"
PROFILE_HEADER = "x-cortex-profile"
PROFILE = "public-demo"
HIDDEN_MODULES = frozenset({"data.hub", "data.connections", "data.pipelines", "data.quality"})

# shortcut: visitors and counters live in this process, so the demo API must run exactly one replica
MAX_VISITORS = 40
MAX_VISITORS_PER_ADDRESS = 5
CLIENT_HEADER = "x-cortex-client"
IDLE_SECONDS = 30 * 60
EVICT_IDLE_SECONDS = 2 * 60
MAX_AGE_SECONDS = 4 * 3600
MAX_CHANGES = 150
MAX_BODY = 64 * 1024
REQUESTS_PER_MINUTE = 900
CONCURRENCY = 4
SHARED_ANSWERS = 200
SHARED_ANSWER_BYTES = 256 * 1024
SHARED_SECONDS = 10 * 60

_W = "/api/v1/workspaces/{workspace_id}"
READS = (
    "/api/v1/health",
    "/api/v1/health/ready",
    "/api/v1/system/status",
    "/api/v1/bootstrap",
    "/api/v1/demo",
    "/api/v1/workspaces",
    "/api/v1/workspaces/slug/{slug}",
    _W,
    f"{_W}/dashboard",
    f"{_W}/onboarding",
    f"{_W}/preferences",
    f"{_W}/ontology",
    f"{_W}/ontology/revisions",
    f"{_W}/ontology/revisions/{{revision_id}}",
    f"{_W}/ontology/graph",
    f"{_W}/ontology/context",
    f"{_W}/intelligence/metrics",
    f"{_W}/intelligence/overview",
    f"{_W}/intelligence/views",
    f"{_W}/intelligence/views/{{view_id}}",
    f"{_W}/entities",
    f"{_W}/entities/segments",
    f"{_W}/entities/segments/{{segment_id}}",
    f"{_W}/entities/{{entity_id}}",
    f"{_W}/entities/{{entity_id}}/records/{{record_identity}}",
    f"{_W}/entities/{{entity_id}}/records/{{record_identity}}/context",
    f"{_W}/investigations",
    f"{_W}/investigations/activity",
    f"{_W}/investigations/{{investigation_id}}",
    f"{_W}/investigations/{{investigation_id}}/evidence",
    f"{_W}/investigations/{{investigation_id}}/hypotheses",
    f"{_W}/investigations/{{investigation_id}}/activity",
    f"{_W}/investigations/{{investigation_id}}/report",
    f"{_W}/investigations/{{investigation_id}}/context",
    f"{_W}/governance/overview",
    f"{_W}/actions",
    f"{_W}/actions/{{action_id}}",
    f"{_W}/actions/{{action_id}}/policy",
    f"{_W}/proposals",
    f"{_W}/proposals/{{proposal_id}}",
    f"{_W}/proposals/{{proposal_id}}/audit",
)
# Calculations: they take a body but change nothing.
CALCULATIONS = (
    f"{_W}/intelligence/query",
    f"{_W}/intelligence/batch",
    f"{_W}/intelligence/analyze",
    f"{_W}/intelligence/relationship",
    f"{_W}/intelligence/drilldown",
    f"{_W}/intelligence/export",
    f"{_W}/entities/search",
    f"{_W}/entities/{{entity_id}}/records/query",
    f"{_W}/entities/{{entity_id}}/records/{{record_identity}}/related/query",
    f"{_W}/agent/context/resolve",
    f"{_W}/reports/render",
)
# Changes: they only ever reach the visitor's own copy.
CHANGES = (
    ("PATCH", f"{_W}/preferences"),
    ("POST", f"{_W}/intelligence/views"),
    ("PATCH", f"{_W}/intelligence/views/{{view_id}}"),
    ("DELETE", f"{_W}/intelligence/views/{{view_id}}"),
    ("POST", f"{_W}/intelligence/views/{{view_id}}/duplicate"),
    ("POST", f"{_W}/entities/segments"),
    ("PATCH", f"{_W}/entities/segments/{{segment_id}}"),
    ("DELETE", f"{_W}/entities/segments/{{segment_id}}"),
    ("POST", f"{_W}/entities/segments/{{segment_id}}/duplicate"),
    ("POST", f"{_W}/investigations"),
    ("PATCH", f"{_W}/investigations/{{investigation_id}}"),
    ("POST", f"{_W}/investigations/{{investigation_id}}/transition"),
    ("POST", f"{_W}/investigations/{{investigation_id}}/evidence"),
    ("POST", f"{_W}/investigations/{{investigation_id}}/hypotheses"),
    ("PATCH", f"{_W}/investigations/{{investigation_id}}/hypotheses/{{hypothesis_id}}"),
    ("POST", f"{_W}/investigations/{{investigation_id}}/findings"),
    ("POST", f"{_W}/investigations/{{investigation_id}}/decisions"),
    ("POST", f"{_W}/investigations/{{investigation_id}}/follow-ups"),
    ("PATCH", f"{_W}/investigations/{{investigation_id}}/follow-ups/{{follow_up_id}}"),
    ("POST", f"{_W}/proposals"),
    ("PATCH", f"{_W}/proposals/{{proposal_id}}"),
    ("POST", f"{_W}/proposals/{{proposal_id}}/validate"),
    ("POST", f"{_W}/proposals/{{proposal_id}}/submit"),
    ("POST", f"{_W}/proposals/{{proposal_id}}/approve"),
    ("POST", f"{_W}/proposals/{{proposal_id}}/reject"),
    ("POST", f"{_W}/proposals/{{proposal_id}}/cancel"),
    # Execution only records a follow-up in the visitor's copy; the registry has no external executor.
    ("POST", f"{_W}/proposals/{{proposal_id}}/execute"),
)
RESET = ("POST", "/api/v1/demo/reset")


def _pattern(template: str) -> re.Pattern[str]:
    pinned = template.replace("{workspace_id}", HORIZON_ID)
    return re.compile("".join("[^/]{1,160}" if part.startswith("{") else re.escape(part) for part in re.split(r"(\{\w+\})", pinned)))


_RULES = [
    *(("GET", _pattern(path), "read") for path in READS),
    *(("POST", _pattern(path), "read") for path in CALCULATIONS),
    *((method, _pattern(path), "change") for method, path in CHANGES),
    (RESET[0], _pattern(RESET[1]), "reset"),
]


def permitted(method: str, path: str) -> str | None:
    """'read', 'change' or 'reset'; None means the public demonstration does not offer it."""
    return next((kind for verb, pattern, kind in _RULES if verb == method and pattern.fullmatch(path)), None)


@dataclass
class Visitor:
    factory: SessionFactory
    path: Path
    created: float
    used: float
    client: str = ""
    changes: int = 0


class Visitors:
    """Disposable database copies, bounded in number, age and size."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._known: dict[str, Visitor] = {}

    def get(self, token: str | None) -> Visitor | None:
        now = monotonic()
        with self._lock:
            for key, item in list(self._known.items()):
                if now - item.used > IDLE_SECONDS or now - item.created > MAX_AGE_SECONDS:
                    self._remove(key)
            visitor = self._known.get(token or "")
            if visitor is not None:
                visitor.used = now
            return visitor

    def create(self, settings: Settings, client: str = "") -> tuple[str, Visitor] | None:
        now = monotonic()
        with self._lock:
            # One address first runs out of its own places, so it cannot take everybody's.
            own = [key for key, item in self._known.items() if client and item.client == client]
            crowd = own if len(own) >= MAX_VISITORS_PER_ADDRESS else self._known if len(self._known) >= MAX_VISITORS else None
            if crowd:
                oldest = min(crowd, key=lambda key: self._known[key].used)
                if now - self._known[oldest].used < EVICT_IDLE_SECONDS:
                    return None
                self._remove(oldest)
            root = settings.data_storage_path.parent
            path = root / f"visitor-{uuid4().hex}.sqlite"
            shutil.copyfile(root / "pristine.sqlite", path)
            token = secrets.token_urlsafe(24)
            visitor = Visitor(factory=sqlite_factory(path), path=path, created=now, used=now, client=client)
            self._known[token] = visitor
            return token, visitor

    def forget(self, token: str | None) -> None:
        with self._lock:
            if token in self._known:
                self._remove(token)

    def clear(self) -> None:
        with self._lock:
            for key in list(self._known):
                self._remove(key)

    def _remove(self, token: str) -> None:
        visitor = self._known.pop(token)
        for suffix in ("", "-journal"):
            Path(f"{visitor.path}{suffix}").unlink(missing_ok=True)


visitors = Visitors()


def prepare(settings: Settings) -> None:
    """Every start begins from nothing: no earlier or private state is ever opened."""
    visitors.clear()
    root = settings.data_storage_path.parent
    shutil.rmtree(root, ignore_errors=True)
    settings.data_storage_path.mkdir(parents=True)


def publish(settings: Settings) -> None:
    """Turns the freshly seeded database into the read-only one that every visitor starts from."""
    with session_scope() as session:
        others = session.scalars(select(WorkspaceRecord.id).where(WorkspaceRecord.id != HORIZON_ID)).all()
        if others:
            raise ValueError("The public demonstration must contain only the synthetic workspace")
        workspace = session.get(WorkspaceRecord, HORIZON_ID)
        configuration = WorkspaceConfiguration.model_validate(workspace.configuration_json)
        configuration.enabled_modules = [item for item in configuration.enabled_modules if item not in HIDDEN_MODULES]
        workspace.configuration_json = configuration.model_dump()
        workspace.description = "A fictional hotel group with invented guests, bookings and incidents."
        identity = resolve_local_identity(settings)
        workspaces = WorkspaceService(session, identity)
        ontology = OntologyService(session, workspaces, DatasetService(session, workspaces, settings))
        # Otherwise filled in by the first read, which a read-only database refuses.
        EntityService(session, ontology, IntelligenceService(session, ontology, settings), settings).seed_presentations(HORIZON_ID)
        for membership in session.scalars(select(MembershipRecord)):
            membership.role = "editor"
    init_engine(f"sqlite:///file:{settings.data_storage_path.parent / 'pristine.sqlite'}?mode=ro&uri=true")


def discard(settings: Settings) -> None:
    visitors.clear()
    shutil.rmtree(settings.data_storage_path.parent, ignore_errors=True)


def _token(headers: Headers) -> str | None:
    try:
        morsel = SimpleCookie(headers.get("cookie", "")).get(COOKIE)
    except CookieError:
        return None
    return morsel.value if morsel else None


def _refuse(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"detail": {"code": code, "message": message}}, status_code=status)


class PublicDemoGuard:
    """Outside the public profile this does nothing. Inside it, anything not listed above is refused."""

    def __init__(self, app) -> None:
        self.app = app
        self._recent: deque[float] = deque()
        self._slots = asyncio.Semaphore(CONCURRENCY)
        # Everyone without changes of their own reads the same unchanging database, so one calculation serves them all.
        self._shared: OrderedDict[tuple, tuple[float, list[dict]]] = OrderedDict()

    def _answer(self, key: tuple) -> list[dict] | None:
        found = self._shared.get(key)
        return found[1] if found and monotonic() - found[0] < SHARED_SECONDS else None

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        settings = load_settings()
        if not settings.public_demo:
            await self.app(scope, receive, send)
            return
        if scope["type"] != "http":
            return
        cookie: str | None = None
        status = 500

        async def marked_send(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers[PROFILE_HEADER] = PROFILE
                if cookie is not None and status < 400:
                    headers.append("set-cookie", cookie)
            await send(message)

        async def refuse(code_status: int, code: str, message: str) -> None:
            await _refuse(code_status, code, message)(scope, receive, marked_send)

        headers = Headers(scope=scope)
        kind = permitted(scope["method"], scope["path"])
        if kind is None:
            await refuse(403, "not_in_public_demo", "This is not part of the public demonstration.")
            return
        if scope["path"].startswith("/api/v1/health"):
            # Never limited or queued behind calculations: Azure would restart a busy process.
            await self.app(scope, receive, marked_send)
            return
        body = b""
        if scope["method"] != "GET":
            length = headers.get("content-length", "")
            if not length.isdigit():
                await refuse(411, "length_required", "The request must state its length.")
                return
            if int(length) > MAX_BODY:
                await refuse(413, "request_too_large", "The request body is too large.")
                return
            # Read completely first, so a client that stalls never holds a place that others need.
            while True:
                message = await receive()
                if message["type"] != "http.request":
                    return
                body += message.get("body", b"")
                if not message.get("more_body"):
                    break
        original, pending = receive, [{"type": "http.request", "body": body, "more_body": False}]

        async def receive():
            return pending.pop() if pending else await original()

        token = _token(headers)
        # Shared answers cost nothing, so only the rest counts towards the limit of the process.
        if not (kind == "read" and visitors.get(token) is None and self._answer((scope["method"], scope["path"], scope["query_string"], body))):
            now = monotonic()
            while self._recent and now - self._recent[0] > 60:
                self._recent.popleft()
            if len(self._recent) >= REQUESTS_PER_MINUTE:
                await refuse(429, "limit_exceeded", "The demonstration is busy. Try again in a minute.")
                return
            self._recent.append(now)
        flags = "; Path=/; HttpOnly; SameSite=Strict" + ("; Secure" if settings.deployed else "")
        if kind == "reset":
            visitors.forget(token)
            cookie = f"{COOKIE}=; Max-Age=0{flags}"
            await JSONResponse({"reset": True})(scope, receive, marked_send)
            return
        visitor = visitors.get(token)
        created: str | None = None
        if kind == "change":
            if visitor is None:
                started = visitors.create(settings, headers.get(CLIENT_HEADER, "")[:64])
                if started is None:
                    await refuse(503, "demo_full", "Too many people are trying changes right now. Reading still works; try again in a few minutes.")
                    return
                created, visitor = started
                cookie = f"{COOKIE}={created}; Max-Age={MAX_AGE_SECONDS}{flags}"
            if visitor.changes >= MAX_CHANGES:
                await refuse(429, "limit_exceeded", "This demonstration session reached its limit of changes. Reset it to continue.")
                return
            visitor.changes += 1
        scope.setdefault("state", {})["demo_visitor"] = visitor
        key = None
        if visitor is None and scope["path"] != "/api/v1/demo":
            key = (scope["method"], scope["path"], scope["query_string"], body)

        async def reply(messages: list[dict]) -> None:
            for message in messages:
                await marked_send({**message, "headers": list(message["headers"])} if "headers" in message else message)

        try:
            if key and (shared := self._answer(key)):
                await reply(shared)
                return
            async with self._slots:
                # Someone may have calculated it while this request waited.
                if key and (shared := self._answer(key)):
                    await reply(shared)
                    return
                sent: list[dict] = []

                async def recorded_send(message):
                    sent.append({**message, "headers": list(message["headers"])} if "headers" in message else message)
                    await marked_send(message)

                with use_session_factory(visitor.factory if visitor else None):
                    await self.app(scope, receive, recorded_send if key else marked_send)
                if key and status == 200 and sum(len(item.get("body", b"")) for item in sent) <= SHARED_ANSWER_BYTES:
                    self._shared[key] = (monotonic(), sent)
                    self._shared.move_to_end(key)
                    while len(self._shared) > SHARED_ANSWERS:
                        self._shared.popitem(last=False)
        finally:
            if created is not None:
                if status >= 400:
                    visitors.forget(created)
                else:
                    log_event(logger, "demo_session_started", workspace_id=HORIZON_ID)


router = APIRouter(prefix="/api/v1/demo", include_in_schema=False)


@router.get("")
def demo_session(request: Request) -> dict:
    """Whether this visitor has changes of their own, and when they disappear."""
    visitor = getattr(request.state, "demo_visitor", None)
    return {
        "changed": visitor is not None,
        "changes_left": MAX_CHANGES - visitor.changes if visitor else MAX_CHANGES,
        "idle_minutes": IDLE_SECONDS // 60,
    }
