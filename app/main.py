"""Read-only investigation workspace and Sprint 01 platform API."""
from pathlib import Path
import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import APP_VERSION
from app.routers import router as v1_router, run_legacy_investigation

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

app = FastAPI(
    title="CORTEX AION",
    version=APP_VERSION,
    description="Application and integration layer for the Cortex Aion operating system.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ],
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.include_router(v1_router)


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
