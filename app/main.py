"""Read-only investigation workspace and platform API."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.bootstrap import bootstrap_application
from app.config import APP_VERSION, load_settings
from app.db.session import reset_engine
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

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        settings = load_settings()
    except ValueError as exc:
        logger.error("Invalid process configuration: %s", exc)
        yield
        return
    bootstrap_application(settings)
    yield
    reset_engine()


_STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="CORTEX AION",
    version=APP_VERSION,
    description="Application and integration layer for the Cortex Aion operating system.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ],
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    allow_headers=["*"],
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
