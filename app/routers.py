"""Platform routes under /api/v1. Investigation uses the same domain as /api/investigation."""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from app.config import APP_VERSION, load_settings
from app.providers.agent import UnavailableFoundryProvider
from app.providers.data import Nyc311DataProvider
from app.schemas import (
    CapabilitiesResponse,
    HealthResponse,
    ProviderStatus,
    SystemStatus,
    WorkspacesResponse,
    WorkspaceSummary,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1")

READ_ONLY_WORKSPACES = [
    WorkspaceSummary(
        id="nyc311",
        title="NYC 311",
        kind="public_operations",
        state="active",
        notes="Closure integrity investigation is available. Workspace persistence is Sprint 02.",
    ),
    WorkspaceSummary(
        id="retailsur",
        title="RetailSur",
        kind="enterprise_retail",
        state="historical",
        notes="Historical lakehouse evidence is documented. This API does not serve RetailSur records.",
    ),
]


def _investigation_or_503() -> dict:
    try:
        return Nyc311DataProvider(load_settings().mode).nyc311_investigation()
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Investigation unavailable (%s)", type(exc).__name__)
        raise HTTPException(
            503,
            "Batch unavailable or invalid. Check Azure authentication, exact blob paths and batch contract.",
        ) from None


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(version=APP_VERSION)


@router.get("/system/status", response_model=SystemStatus)
def system_status() -> SystemStatus:
    try:
        settings = load_settings()
    except ValueError as exc:
        raise HTTPException(500, str(exc)) from None
    agent = UnavailableFoundryProvider().availability()
    data_id = "demo" if settings.mode == "demo" else "azure-adls"
    return SystemStatus(
        environment=settings.environment,
        mode=settings.mode,
        version=settings.version,
        azure_configured=settings.azure_configured,
        data_provider=ProviderStatus(
            id=data_id,
            available=settings.mode == "demo" or settings.azure_configured,
            reason=None if settings.mode == "demo" or settings.azure_configured else "not_configured",
            detail="NYC 311 adapter via CORTEX_MODE. No silent fallback.",
        ),
        agent_provider=ProviderStatus(
            id=agent.id,
            available=agent.available,
            reason=agent.reason,
            detail=agent.detail,
        ),
    )


@router.get("/capabilities", response_model=CapabilitiesResponse)
def capabilities() -> CapabilitiesResponse:
    try:
        settings = load_settings()
    except ValueError as exc:
        raise HTTPException(500, str(exc)) from None
    return CapabilitiesResponse(capabilities=Nyc311DataProvider(settings.mode).capabilities())


@router.get("/workspaces", response_model=WorkspacesResponse)
def workspaces() -> WorkspacesResponse:
    return WorkspacesResponse(workspaces=list(READ_ONLY_WORKSPACES))


@router.get("/investigations/nyc311")
def nyc311_investigation() -> dict:
    return _investigation_or_503()


@router.get("/agent/availability")
def agent_availability() -> dict:
    return UnavailableFoundryProvider().availability().model_dump()


def run_legacy_investigation() -> dict:
    """Shared by GET /api/investigation so behaviour stays identical."""
    return _investigation_or_503()
