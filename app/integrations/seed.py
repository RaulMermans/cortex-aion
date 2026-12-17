from __future__ import annotations

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import WorkspaceConnectionRecord, WorkspaceRecord, utcnow
from app.integrations.bindings import sync_operator_bindings
from app.modules.registry import validate_enabled_modules
from app.security.local_identity import LocalIdentity
from app.workspaces.models import HORIZON_ID, RETAILSUR_ID
from app.workspaces.schemas import WorkspaceConfiguration

CONNECTIONS_MODULE_FLAG = "sprint09c_connections_module"


def seed_integrations(session: Session, identity: LocalIdentity, settings: Settings) -> None:
    sync_operator_bindings(session, settings)
    _enable_connections_module(session, HORIZON_ID)
    _enable_connections_module(session, RETAILSUR_ID)
    _ensure_connection(
        session,
        workspace_id=HORIZON_ID,
        seed_key="horizon-synthetic-catalog",
        name="Horizon synthetic catalog",
        binding_id="binding.synthetic.catalog",
        provider_type="synthetic",
        resources=["horizon_demo", "horizon_demo.hospitality", "demo-container"],
        capabilities=["discover", "inspect", "verify", "semantic_query", "preview", "operations_observe"],
        actor=identity.id,
    )
    _ensure_connection(
        session,
        workspace_id=HORIZON_ID,
        seed_key="horizon-local-files",
        name="Horizon local files",
        binding_id="binding.local.files",
        provider_type="local",
        resources=["local-files"],
        capabilities=["verify", "discover"],
        actor=identity.id,
    )
    if session.get(WorkspaceRecord, RETAILSUR_ID) is not None:
        _ensure_connection(
            session,
            workspace_id=RETAILSUR_ID,
            seed_key="retailsur-local-files",
            name="RetailSur local files",
            binding_id="binding.local.files",
            provider_type="local",
            resources=["local-files"],
            capabilities=["verify", "discover"],
            actor=identity.id,
        )


def _ensure_connection(
    session: Session,
    *,
    workspace_id: str,
    seed_key: str,
    name: str,
    binding_id: str,
    provider_type: str,
    resources: list[str],
    capabilities: list[str],
    actor: str,
) -> None:
    existing = session.scalar(
        select(WorkspaceConnectionRecord).where(
            WorkspaceConnectionRecord.workspace_id == workspace_id,
            WorkspaceConnectionRecord.seed_key == seed_key,
        )
    )
    if existing is not None:
        return
    session.add(
        WorkspaceConnectionRecord(
            id=str(uuid4()),
            workspace_id=workspace_id,
            binding_id=binding_id,
            name=name,
            provider_type=provider_type,
            enabled=True,
            agent_access=False,
            capabilities_json=capabilities,
            authorized_resources_json=resources,
            configuration_json={"binding_id": binding_id},
            seed_key=seed_key,
            created_by=actor,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
    )
    session.flush()


def _enable_connections_module(session: Session, workspace_id: str) -> None:
    row = session.get(WorkspaceRecord, workspace_id)
    if row is None:
        return
    configuration = WorkspaceConfiguration.model_validate(row.configuration_json)
    if configuration.metadata.get(CONNECTIONS_MODULE_FLAG) == "1":
        return
    if "data.connections" not in configuration.enabled_modules:
        configuration.enabled_modules = validate_enabled_modules([*configuration.enabled_modules, "data.connections"])
    configuration.metadata[CONNECTIONS_MODULE_FLAG] = "1"
    row.configuration_json = configuration.model_dump()
    row.updated_at = utcnow()
