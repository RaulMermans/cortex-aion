from __future__ import annotations

from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.models import WorkspaceRecord, utcnow
from app.modules.registry import module_states, validate_enabled_modules
from app.providers.resolver import resolve_agent_provider, resolve_data_provider
from app.security.local_identity import LocalIdentity, ROLE_RANK
from app.workspaces.errors import (
    ArchivedWorkspaceError,
    DuplicateSlugError,
    InvalidWorkspaceError,
    WorkspaceForbidden,
    WorkspaceNotFound,
)
from app.workspaces.repository import WorkspaceRepository
from app.workspaces.schemas import (
    PreferencesResponse,
    WorkspaceConfiguration,
    WorkspaceConfigurationPatch,
    WorkspaceContext,
    WorkspaceCreateRequest,
    WorkspaceDetail,
    WorkspaceSummary,
    WorkspaceUpdateRequest,
)
from app.workspaces.templates import configuration_for_template


MUTATING_ROLES = {"editor", "owner"}
LIFECYCLE_ROLES = {"owner"}


class WorkspaceService:
    def __init__(self, session: Session, identity: LocalIdentity) -> None:
        self.session = session
        self.identity = identity
        self.repo = WorkspaceRepository(session)

    def list_workspaces(self, *, include_archived: bool = False) -> list[WorkspaceSummary]:
        rows = self.repo.list(include_archived=include_archived)
        summaries: list[WorkspaceSummary] = []
        for row in rows:
            membership = self.repo.membership(row.id, self.identity.id)
            if membership is None:
                continue
            summaries.append(self._summary(row, membership.role))
        return summaries

    def get(self, workspace_id: str) -> WorkspaceDetail:
        row = self.repo.get(workspace_id)
        role = self._require_member(row.id)
        return self._detail(row, role)

    def get_by_slug(self, slug: str) -> WorkspaceDetail:
        row = self.repo.get_by_slug(slug)
        role = self._require_member(row.id)
        return self._detail(row, role)

    def create(self, payload: WorkspaceCreateRequest) -> WorkspaceDetail:
        try:
            existing = self.repo.get_by_slug(payload.slug)
        except WorkspaceNotFound:
            existing = None
        if existing is not None:
            raise DuplicateSlugError(f"Workspace slug '{payload.slug}' is already in use.")
        configuration = configuration_for_template(
            payload.template,
            enabled_modules=payload.enabled_modules,
        )
        configuration.enabled_modules = validate_enabled_modules(configuration.enabled_modules)
        record = WorkspaceRecord(
            id=str(uuid4()),
            slug=payload.slug,
            name=payload.name.strip(),
            description=payload.description,
            industry=payload.industry,
            kind=payload.kind,
            status="active",
            icon=payload.visual.icon,
            accent_color=payload.visual.accent_color,
            short_label=payload.visual.short_label,
            configuration_version=configuration.version,
            configuration_json=configuration.model_dump(),
        )
        self.repo.add(record)
        self.repo.add_membership(record.id, self.identity.id, "owner")
        return self._detail(record, "owner")

    def update_metadata(self, workspace_id: str, payload: WorkspaceUpdateRequest) -> WorkspaceDetail:
        row = self.repo.get(workspace_id)
        self._require_active(row)
        self._require_role(row.id, "editor")
        if payload.name is not None:
            row.name = payload.name.strip()
        if payload.description is not None:
            row.description = payload.description
        if payload.industry is not None:
            row.industry = payload.industry.strip().lower()
        if payload.visual is not None:
            row.icon = payload.visual.icon
            row.accent_color = payload.visual.accent_color
            row.short_label = payload.visual.short_label
        self.repo.touch(row)
        return self._detail(row, self._role(row.id))

    def update_configuration(self, workspace_id: str, payload: WorkspaceConfigurationPatch) -> WorkspaceDetail:
        row = self.repo.get(workspace_id)
        self._require_active(row)
        self._require_role(row.id, "editor")
        current = WorkspaceConfiguration.model_validate(row.configuration_json)
        data = current.model_dump()
        if payload.enabled_modules is not None:
            data["enabled_modules"] = validate_enabled_modules(payload.enabled_modules)
        if payload.data_provider is not None:
            data["data_provider"] = payload.data_provider.model_dump()
        if payload.agent_provider is not None:
            if payload.agent_provider.project_reference and "secret" in payload.agent_provider.project_reference.lower():
                raise InvalidWorkspaceError("Provider references must not contain secrets.")
            data["agent_provider"] = payload.agent_provider.model_dump()
        if payload.metadata is not None:
            data["metadata"] = payload.metadata
        if payload.preferences is not None:
            data["preferences"] = payload.preferences.model_dump()
        updated = WorkspaceConfiguration.model_validate(data)
        row.configuration_json = updated.model_dump()
        row.configuration_version = updated.version
        self.repo.touch(row)
        return self._detail(row, self._role(row.id))

    def archive(self, workspace_id: str) -> WorkspaceDetail:
        row = self.repo.get(workspace_id)
        self._require_role(row.id, "owner")
        if row.status == "archived":
            raise ArchivedWorkspaceError("Workspace is already archived.")
        self.repo.archive(row)
        self.repo.clear_preferred_if_matches(row.id)
        return self._detail(row, self._role(row.id))

    def restore(self, workspace_id: str) -> WorkspaceDetail:
        row = self.repo.get(workspace_id)
        self._require_role(row.id, "owner")
        if row.status != "archived":
            raise InvalidWorkspaceError("Workspace is not archived.")
        self.repo.restore(row)
        return self._detail(row, self._role(row.id))

    def context(self, workspace_id: str, *, active_module: str | None = None, active_route: str | None = None) -> WorkspaceContext:
        detail = self.get(workspace_id)
        return WorkspaceContext(
            workspace_id=detail.id,
            workspace_slug=detail.slug,
            workspace_name=detail.name,
            industry=detail.industry,
            configuration_version=detail.configuration_version,
            enabled_modules=detail.configuration.enabled_modules,
            data_provider_availability=detail.data_provider.kind,
            agent_provider_availability=detail.agent_provider.kind,
            active_module=active_module,
            active_route=active_route,
        )

    def get_preferences(self) -> PreferencesResponse:
        row = self.repo.get_preference(self.identity.id)
        slug = None
        preferred_id = None if row is None else row.preferred_workspace_id
        if preferred_id:
            workspace = self.repo.get_optional(preferred_id)
            if workspace is None or workspace.status != "active":
                preferred_id = None
            elif self.repo.membership(workspace.id, self.identity.id) is None:
                preferred_id = None
            else:
                slug = workspace.slug
        return PreferencesResponse(
            identity_id=self.identity.id,
            identity_name=self.identity.display_name,
            preferred_workspace_id=preferred_id,
            preferred_workspace_slug=slug,
        )

    def set_preferences(self, workspace_id: str | None) -> PreferencesResponse:
        if workspace_id is not None:
            row = self.repo.get(workspace_id)
            self._require_member(row.id)
            if row.status != "active":
                raise ArchivedWorkspaceError("Archived workspaces cannot be selected as the preferred workspace.")
        self.repo.set_preference(self.identity.id, workspace_id)
        return self.get_preferences()

    def default_workspace_slug(self) -> str | None:
        prefs = self.get_preferences()
        if prefs.preferred_workspace_slug:
            return prefs.preferred_workspace_slug
        active = [item for item in self.list_workspaces() if item.status == "active"]
        if not active:
            return None
        retail = next((item for item in active if item.slug == "retailsur"), None)
        return (retail or active[0]).slug

    def _require_member(self, workspace_id: str) -> str:
        membership = self.repo.membership(workspace_id, self.identity.id)
        if membership is None:
            raise WorkspaceForbidden("Local identity is not a member of this workspace.")
        return membership.role

    def _require_role(self, workspace_id: str, minimum: str) -> str:
        role = self._require_member(workspace_id)
        if ROLE_RANK.get(role, 0) < ROLE_RANK[minimum]:
            raise WorkspaceForbidden("Local identity is not authorized for this workspace operation.")
        return role

    def _require_active(self, row: WorkspaceRecord) -> None:
        if row.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot be modified until restored.")

    def _role(self, workspace_id: str) -> str:
        return self._require_member(workspace_id)

    def _summary(self, row: WorkspaceRecord, role: str) -> WorkspaceSummary:
        return WorkspaceSummary(
            id=row.id,
            slug=row.slug,
            name=row.name,
            description=row.description,
            industry=row.industry,
            kind=row.kind,
            status=row.status,  # type: ignore[arg-type]
            icon=row.icon,
            accent_color=row.accent_color,
            short_label=row.short_label,
            configuration_version=row.configuration_version,
            created_at=row.created_at,
            updated_at=row.updated_at,
            archived_at=row.archived_at,
            role=role,
        )

    def _detail(self, row: WorkspaceRecord, role: str) -> WorkspaceDetail:
        configuration = WorkspaceConfiguration.model_validate(row.configuration_json)
        configuration.enabled_modules = validate_enabled_modules(configuration.enabled_modules)
        data = resolve_data_provider(configuration)
        agent = resolve_agent_provider(configuration)
        missing: set[str] = set()
        if data.kind in {"not_configured", "unavailable"}:
            missing.update({"data.catalog", "metrics.engine", "crm.explorer", "investigations.center", "data.operations", "ontology.engine"})
        missing.add("agent.foundry")
        return WorkspaceDetail(
            **self._summary(row, role).model_dump(),
            configuration=configuration,
            modules=module_states(configuration.enabled_modules, provider_missing=missing),
            data_provider=data,
            agent_provider=agent,
            seed_key=row.seed_key,
        )
