"""Workspace-scoped provider readiness. Never substitutes another workspace's data."""
from __future__ import annotations

from app.providers.agent import UnavailableFoundryProvider
from app.workspaces.schemas import AgentProviderRef, DataProviderRef, ProviderReadiness, WorkspaceConfiguration


def resolve_data_provider(configuration: WorkspaceConfiguration) -> ProviderReadiness:
    ref: DataProviderRef = configuration.data_provider
    labels = {
        "not_configured": ("Not configured", False, "No application data provider is connected."),
        "configured_unverified": (
            "Configured, unverified",
            False,
            "A provider reference exists but has not been verified live.",
        ),
        "explicit_demo": ("Explicit demo", False, "Synthetic demonstration only. Not live enterprise data."),
        "historical_evidence": (
            "Historical evidence",
            False,
            "Documented historical lakehouse evidence exists. This API does not serve those records.",
        ),
        "unavailable": ("Unavailable", False, "Provider is marked unavailable for this workspace."),
        "verified_available": ("Verified available", True, "Live connectivity has been verified."),
    }
    label, connected, notes = labels[ref.kind]
    if ref.kind == "verified_available":
        # Sprint 02 does not implement live workspace serving. Refuse the claim.
        return ProviderReadiness(
            kind="configured_unverified",
            label="Configured, unverified",
            connected=False,
            notes="Live verification is not implemented. The workspace was not marked verified available.",
        )
    extra = f" {ref.notes}" if ref.notes else ""
    return ProviderReadiness(kind=ref.kind, label=label, connected=connected, notes=notes + extra)


def resolve_agent_provider(configuration: WorkspaceConfiguration) -> ProviderReadiness:
    availability = UnavailableFoundryProvider().availability()
    ref: AgentProviderRef = configuration.agent_provider
    if ref.kind == "configured_unverified" or ref.project_reference:
        return ProviderReadiness(
            kind="configured_unverified",
            label="Foundry reference stored",
            connected=False,
            notes=(
                "A non-secret Foundry project label may be stored. "
                f"{availability.detail} No credentials are kept in workspace settings."
            ),
        )
    return ProviderReadiness(
        kind="not_configured",
        label="Not configured",
        connected=False,
        notes=availability.detail,
    )
