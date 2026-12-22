"""Read-only investigation workspace and platform API."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError, TimeoutError as PoolTimeout

from app.bootstrap import bootstrap_application
from app.config import APP_VERSION, load_settings
from app.db.migrate import IncompatibleSchema
from app.db.session import reset_engine
from app.observability import LOCAL_ORIGINS, RequestGuard, configure_logging, log_event
from app.persistence import UnsafePersistence, state_durability
from app.public_demo import PublicDemoGuard, discard, router as demo_router
from app.routers import router as v1_router, run_legacy_investigation
from app.datasets.router import router as dataset_router
from app.entities.router import router as entity_router
from app.intelligence.router import router as intelligence_router
from app.ontology.router import router as ontology_router
from app.investigations.router import router as investigation_router
from app.operations.router import router as operations_router
from app.workspaces.router import router as workspace_router
from app.agent.router import router as agent_router
from app.integrations.router import router as integration_router
from app.governance.router import router as governance_router
from app.customization.router import router as customization_router

configure_logging(os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Any configuration, storage or migration problem stops startup instead of serving a broken API.
    try:
        settings = load_settings()
        bootstrap_application(settings)
    except Exception as exc:
        # Only our own messages are safe to log; driver errors can carry connection details.
        reason = str(exc) if isinstance(exc, (ValueError, UnsafePersistence, IncompatibleSchema)) else None
        log_event(logger, "startup_failed", level=logging.CRITICAL, error=type(exc).__name__, reason=reason)
        raise
    log_event(
        logger,
        "startup",
        version=APP_VERSION,
        environment=settings.environment,
        mode=settings.mode,
        durability=state_durability(settings),
        foundry=settings.foundry_configured,
        live_integrations=settings.live_integrations_enabled,
        live_gold=settings.retailsur_live_enabled,
        public_demo=settings.public_demo,
    )
    yield
    reset_engine()
    if settings.public_demo:
        discard(settings)
    log_event(logger, "shutdown")


_STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="CORTEX AION",
    version=APP_VERSION,
    description="Application and integration layer for the Cortex Aion operating system.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(LOCAL_ORIGINS),
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    allow_headers=["*"],
)
app.add_middleware(PublicDemoGuard)
app.add_middleware(RequestGuard)


def _database_unavailable(_request: Request, exc: Exception) -> JSONResponse:
    log_event(logger, "database_error", level=logging.ERROR, error=type(exc).__name__)
    return JSONResponse(
        {"detail": {"code": "database_unavailable", "message": "Application state is temporarily unavailable. Nothing was saved."}},
        status_code=503,
    )


for _error in (OperationalError, InterfaceError, PoolTimeout):
    app.add_exception_handler(_error, _database_unavailable)


@app.exception_handler(IntegrityError)
def _write_conflict(_request: Request, _exc: IntegrityError) -> JSONResponse:
    return JSONResponse(
        {"detail": {"code": "write_conflict", "message": "This conflicts with another change. Reload and try again."}},
        status_code=409,
    )


@app.exception_handler(Exception)
def _internal_error(request: Request, _exc: Exception) -> JSONResponse:
    reference = getattr(request.state, "request_id", None)
    return JSONResponse(
        {"detail": {"code": "internal_error", "message": "The request failed unexpectedly.", "request_id": reference}},
        status_code=500,
    )


app.include_router(v1_router)
app.include_router(workspace_router)
app.include_router(dataset_router)
app.include_router(ontology_router)
app.include_router(intelligence_router)
app.include_router(entity_router)
app.include_router(operations_router)
app.include_router(investigation_router)
app.include_router(agent_router)
app.include_router(integration_router)
app.include_router(governance_router)
app.include_router(customization_router)
app.include_router(demo_router)


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(_STATIC_DIR / "favicon.ico")


@app.get("/", include_in_schema=False)
def home():
    """Legacy HTML workspace (v0.2). The OS shell is the Next.js app on port 3000."""
    return FileResponse(Path(__file__).parent / "index.html")


@app.get("/legacy", include_in_schema=False)
def legacy_workspace():
    return FileResponse(Path(__file__).parent / "index.html")


@app.get("/api/investigation")
def investigation():
    return run_legacy_investigation()


app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")
