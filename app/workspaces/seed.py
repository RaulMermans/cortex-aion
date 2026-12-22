"""Idempotent development seed. Never overwrites user changes or reactivates archives."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import IdentityRecord, WorkspaceRecord, utcnow
from app.modules.registry import validate_enabled_modules
from app.security.local_identity import LocalIdentity
from app.workspaces.errors import WorkspaceNotFound
from app.workspaces.models import HORIZON_ID, HORIZON_SLUG, RETAILSUR_ID, RETAILSUR_SLUG
from app.workspaces.repository import WorkspaceRepository
from app.workspaces.schemas import DataProviderRef
from app.workspaces.configuration import normalize_configuration
from app.workspaces.templates import configuration_for_template


def seed_development_workspaces(session: Session, identity: LocalIdentity, *, retailsur: bool = True) -> None:
    if session.get(IdentityRecord, identity.id) is None:
        session.add(IdentityRecord(id=identity.id, display_name=identity.display_name))
        session.flush()

    repo = WorkspaceRepository(session)
    if retailsur:
        _ensure_workspace(
            repo,
            workspace_id=RETAILSUR_ID,
            seed_key="retailsur",
            slug=RETAILSUR_SLUG,
            name="RetailSur",
            description=(
                "Primary enterprise workspace for the RetailSur retail business. "
                "A historical Azure Databricks lakehouse is documented. This application does not "
                "serve customer records or financial metrics."
            ),
            industry="retail",
            kind="enterprise",
            icon="store",
            accent_color="#f84800",
            short_label="RS",
            configuration=configuration_for_template(
                "retail",
                data_provider=DataProviderRef(
                    kind="historical_evidence",
                    reference="azure/databricks/retailsur",
                    notes="Historical lakehouse evidence is documented. Azure is not connected to this workspace.",
                ),
            ),
            owner_id=identity.id,
        )
    _ensure_workspace(
        repo,
        workspace_id=HORIZON_ID,
        seed_key="horizon-hospitality",
        slug=HORIZON_SLUG,
        name="Horizon Hospitality",
        description=(
            "Synthetic demonstration workspace for a fictional hospitality group. "
            "No records are copied from a real employer or business. Used to prove the engine "
            "is not coupled to RetailSur."
        ),
        industry="hospitality",
        kind="synthetic",
        icon="hotel",
        accent_color="#c43200",
        short_label="HH",
        configuration=configuration_for_template("hospitality"),
        owner_id=identity.id,
    )


def _ensure_workspace(
    repo: WorkspaceRepository,
    *,
    workspace_id: str,
    seed_key: str,
    slug: str,
    name: str,
    description: str,
    industry: str,
    kind: str,
    icon: str,
    accent_color: str,
    short_label: str,
    configuration,
    owner_id: str,
) -> None:
    by_id = repo.get_optional(workspace_id)
    if by_id is not None:
        return
    by_key = repo.get_by_seed_key(seed_key)
    if by_key is not None:
        return
    try:
        by_slug = repo.get_by_slug(slug)
    except WorkspaceNotFound:
        by_slug = None
    if by_slug is not None:
        repo.add_membership(by_slug.id, owner_id, "owner")
        return
    configuration = normalize_configuration(configuration, industry=industry)
    configuration.enabled_modules = validate_enabled_modules(configuration.enabled_modules)
    now = utcnow()
    record = WorkspaceRecord(
        id=workspace_id,
        slug=slug,
        name=name,
        description=description,
        industry=industry,
        kind=kind,
        status="active",
        icon=icon,
        accent_color=accent_color,
        short_label=short_label,
        configuration_version=configuration.version,
        configuration_json=configuration.model_dump(),
        seed_key=seed_key,
        created_at=now,
        updated_at=now,
    )
    repo.add(record)
    repo.add_membership(record.id, owner_id, "owner")
