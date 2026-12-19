"""Workspace domain constants. HTTP models live in schemas.py."""
from __future__ import annotations

from typing import Literal

WorkspaceStatus = Literal["active", "archived"]
WorkspaceKind = Literal["enterprise", "synthetic", "general"]
WorkspaceRole = Literal["owner", "editor", "viewer"]
DataProviderKind = Literal[
    "not_configured",
    "configured_unverified",
    "explicit_demo",
    "historical_evidence",
    "unavailable",
    "verified_available",
]
AgentProviderKind = Literal["not_configured", "configured_unverified"]

ALLOWED_ICONS = frozenset({"building", "store", "hotel", "briefcase", "layers", "spark"})
CONFIGURATION_VERSION = 2
TEMPLATE_REGISTRY_VERSION = 1
RETAILSUR_ID = "a1e0c0de-0001-4000-8000-000000000001"
HORIZON_ID = "a1e0c0de-0001-4000-8000-000000000002"
RETAILSUR_SLUG = "retailsur"
HORIZON_SLUG = "horizon-hospitality"
