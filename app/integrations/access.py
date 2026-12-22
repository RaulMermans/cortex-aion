"""Which authorized connection can answer for a registered dataset, and why not when none can."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import DatasetVersionRecord, OperatorBindingRecord, WorkspaceConnectionRecord

LIVE_PROVIDERS = {"databricks_sql", "unity_catalog", "adls_gen2", "azure_data_factory", "delta_gold"}
# Outcomes caused by a policy or an operator decision, as opposed to a provider that is down.
BLOCKED_CODES = {
    "agent_access_denied",
    "authorization_denied",
    "capability_unsupported",
    "compute_not_permitted",
    "connection_disabled",
    "live_disabled",
}


@dataclass
class SourceAccess:
    connection: Optional[WorkspaceConnectionRecord] = None
    asset_id: Optional[str] = None
    code: Optional[str] = None
    message: Optional[str] = None

    @property
    def provenance(self) -> str:
        return "verified_live" if self.connection and self.connection.provider_type in LIVE_PROVIDERS else "synthetic_demo"


def live_enabled(settings: Settings, provider_type: str) -> bool:
    # Gold keeps its own switch, so enabling it never enables the other Azure adapters.
    return settings.retailsur_live_enabled if provider_type == "delta_gold" else settings.live_integrations_enabled


def in_scope(asset_id: str, allowed: list[str]) -> bool:
    return any(asset_id == item or asset_id.startswith((f"{item}.", f"{item}/")) for item in allowed)


def approved(requested: Any, eligible: Any) -> list[str]:
    """Limited to what the operator approves now, not when the connection was created."""
    return [item for item in requested or [] if item in (eligible or [])]


def source_access(session: Session, settings: Settings, version: DatasetVersionRecord) -> SourceAccess:
    provenance = version.provenance_json or {}
    asset_id = provenance.get("asset_id")
    registered = session.get(WorkspaceConnectionRecord, provenance.get("connection_id") or "")
    if registered is None or not asset_id or registered.workspace_id != version.workspace_id:
        return SourceAccess(code="not_configured", message="No authorized connection backs this dataset.")
    if not registered.enabled:
        return SourceAccess(registered, asset_id, "connection_disabled", "The backing connection is disabled.")
    row = _executing_connection(session, registered, asset_id)
    if row is None:
        return SourceAccess(
            registered, asset_id, "capability_unsupported", "No enabled connection may run governed metrics on this source."
        )
    if row.provider_type in LIVE_PROVIDERS and not live_enabled(settings, row.provider_type):
        return SourceAccess(row, asset_id, "live_disabled", "Live access to this source is disabled by the operator.")
    if row.provider_type == "databricks_sql" and not settings.databricks_allow_compute:
        return SourceAccess(
            row, asset_id, "compute_not_permitted", "Running metrics on the SQL Warehouse is not enabled by the operator."
        )
    return SourceAccess(row, asset_id)


def _executing_connection(
    session: Session, registered: WorkspaceConnectionRecord, asset_id: str
) -> WorkspaceConnectionRecord | None:
    """Unity Catalog describes tables but cannot query them; Databricks SQL on the same host can."""

    def can_query(row: WorkspaceConnectionRecord, binding: OperatorBindingRecord) -> bool:
        return "semantic_query" in approved(row.capabilities_json, binding.capabilities_json) and in_scope(
            asset_id, approved(row.authorized_resources_json, binding.eligible_resources_json)
        )

    own = session.get(OperatorBindingRecord, registered.binding_id)
    if own is None:
        return None
    if can_query(registered, own):
        return registered
    if registered.provider_type != "unity_catalog":
        return None
    siblings = session.scalars(
        select(WorkspaceConnectionRecord)
        .where(
            WorkspaceConnectionRecord.workspace_id == registered.workspace_id,
            WorkspaceConnectionRecord.provider_type == "databricks_sql",
            WorkspaceConnectionRecord.enabled.is_(True),
        )
        .order_by(WorkspaceConnectionRecord.created_at)
    )
    for row in siblings:
        binding = session.get(OperatorBindingRecord, row.binding_id)
        same_host = binding and own.config_json.get("host") and binding.config_json.get("host") == own.config_json["host"]
        if same_host and can_query(row, binding):
            return row
    return None
