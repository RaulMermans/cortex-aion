"""Operator-owned trusted bindings. Workspace settings may only reference these ids."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import OperatorBindingRecord, utcnow
from app.integrations.access import live_enabled
from app.integrations.schemas import BindingSummary
from app.intelligence import live_gold
from app.workspaces.models import RETAILSUR_ID

BUILTIN = (
    {
        "id": "binding.local.files",
        "name": "Local dataset files",
        "provider_type": "local",
        "capabilities": ["verify", "discover"],
        "eligible_resources": ["local-files"],
        "config": {},
        "compute_sensitive": False,
        "origin": "builtin",
    },
    {
        "id": "binding.synthetic.catalog",
        "name": "Synthetic enterprise catalog",
        "provider_type": "synthetic",
        "capabilities": ["discover", "inspect", "verify", "semantic_query", "preview", "operations_observe"],
        "eligible_resources": ["horizon_demo", "horizon_demo.hospitality", "demo-container"],
        "config": {"mode": "fixture"},
        "compute_sensitive": False,
        "origin": "builtin",
    },
    {
        "id": "binding.synthetic.unavailable",
        "name": "Synthetic unavailable provider",
        "provider_type": "synthetic",
        "capabilities": ["verify", "discover"],
        "eligible_resources": ["horizon_demo"],
        "config": {"mode": "unavailable"},
        "compute_sensitive": False,
        "origin": "builtin",
    },
)


def sync_operator_bindings(session: Session, settings: Settings) -> None:
    definitions = list(BUILTIN)
    if settings.databricks_host:
        catalogs = list(settings.databricks_allowed_catalogs)
        definitions.append(
            {
                "id": "binding.databricks.sql",
                "name": "Approved Databricks SQL",
                "provider_type": "databricks_sql",
                "capabilities": ["verify", "semantic_query"],
                "eligible_resources": catalogs,
                "config": {
                    "host": settings.databricks_host,
                    "http_path": settings.databricks_http_path,
                    "warehouse_id": settings.databricks_warehouse_id,
                },
                "compute_sensitive": True,
                "origin": "environment",
            }
        )
        definitions.append(
            {
                "id": "binding.databricks.unity",
                "name": "Approved Unity Catalog",
                "provider_type": "unity_catalog",
                "capabilities": ["verify", "discover", "inspect"],
                "eligible_resources": catalogs,
                "config": {"host": settings.databricks_host},
                "compute_sensitive": False,
                "origin": "environment",
            }
        )
    if settings.adls_account:
        containers = list(settings.adls_allowed_containers) or []
        definitions.append(
            {
                "id": "binding.adls.gen2",
                "name": "Approved ADLS Gen2",
                "provider_type": "adls_gen2",
                "capabilities": ["verify", "discover", "inspect", "preview"],
                "eligible_resources": containers,
                "config": {"account": settings.adls_account, "containers": containers},
                "compute_sensitive": False,
                "origin": "environment",
            }
        )
    if settings.adf_factory_name and settings.adf_resource_group and settings.adf_subscription_id:
        definitions.append(
            {
                "id": "binding.adf.factory",
                "name": "Approved Data Factory",
                "provider_type": "azure_data_factory",
                "capabilities": ["verify", "operations_observe"],
                "eligible_resources": [settings.adf_factory_name],
                "config": {
                    "subscription_id": settings.adf_subscription_id,
                    "resource_group": settings.adf_resource_group,
                    "factory_name": settings.adf_factory_name,
                },
                "compute_sensitive": False,
                "origin": "environment",
            }
        )
    if settings.retailsur_live_enabled and settings.retailsur_storage_account:
        definitions.append(
            {
                "id": "binding.retailsur.gold",
                "name": "Approved RetailSur Gold table",
                "provider_type": "delta_gold",
                "capabilities": ["verify", "discover", "inspect", "semantic_query"],
                "eligible_resources": [live_gold.TABLE],
                "config": {
                    "account": settings.retailsur_storage_account,
                    "workspace_id": RETAILSUR_ID,
                    "minimum_role": "owner",
                },
                "compute_sensitive": False,
                "origin": "environment",
            }
        )
    definitions.append(
        {
            "id": "binding.foundry.runtime",
            "name": "Microsoft Foundry runtime",
            "provider_type": "foundry",
            "capabilities": ["verify"],
            "eligible_resources": [],
            "config": {
                "configured": settings.foundry_configured,
                "tools_enabled": settings.foundry_tools_enabled,
            },
            "compute_sensitive": False,
            "origin": "runtime",
        }
    )
    existing = {row.id: row for row in session.scalars(select(OperatorBindingRecord))}
    for item in definitions:
        row = existing.get(item["id"])
        if row is None:
            session.add(
                OperatorBindingRecord(
                    id=item["id"],
                    name=item["name"],
                    provider_type=item["provider_type"],
                    capabilities_json=item["capabilities"],
                    eligible_resources_json=item["eligible_resources"],
                    config_json=item["config"],
                    compute_sensitive=item["compute_sensitive"],
                    origin=item["origin"],
                )
            )
            continue
        row.name = item["name"]
        row.provider_type = item["provider_type"]
        row.capabilities_json = item["capabilities"]
        row.eligible_resources_json = item["eligible_resources"]
        row.config_json = item["config"]
        row.compute_sensitive = item["compute_sensitive"]
        row.origin = item["origin"]
        # Runs on every request: touching unchanged rows would take a write lock on reads.
        if session.is_modified(row):
            row.updated_at = utcnow()
    current = {item["id"] for item in definitions}
    for row in existing.values():
        # The operator removed this binding. Keep the row for audit, but nothing may use it.
        if row.id not in current and (row.config_json or row.capabilities_json):
            row.capabilities_json, row.eligible_resources_json, row.config_json = [], [], {}
            row.updated_at = utcnow()
    session.flush()


def binding_summary(row: OperatorBindingRecord, settings: Settings) -> BindingSummary:
    configured = row.origin == "builtin" or bool(row.config_json)
    if row.provider_type in {"databricks_sql", "unity_catalog", "adls_gen2", "azure_data_factory"}:
        configured = bool(row.config_json.get("host") or row.config_json.get("account") or row.config_json.get("factory_name"))
        notes = None if live_enabled(settings, row.provider_type) else "Adapter implemented. Live calls remain disabled until CORTEX_LIVE_INTEGRATIONS=1."
    elif row.provider_type == "delta_gold":
        notes = "One approved table, for owners of the RetailSur workspace."
    elif row.provider_type == "foundry":
        configured = bool(row.config_json.get("configured"))
        notes = "Uses the existing Foundry runtime contracts."
    elif row.provider_type == "synthetic":
        notes = "Explicit synthetic fixture. Not live Azure."
    else:
        notes = "Local application storage."
    return BindingSummary(
        id=row.id,
        name=row.name,
        provider_type=row.provider_type,  # type: ignore[arg-type]
        capabilities=list(row.capabilities_json or []),
        eligible_resources=list(row.eligible_resources_json or []),
        compute_sensitive=row.compute_sensitive,
        origin=row.origin,
        configured=configured,
        notes=notes,
    )
