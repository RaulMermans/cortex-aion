from __future__ import annotations

from collections.abc import Callable
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
import logging
from time import monotonic
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.datasets.models import SECRET_KEYS
from app.datasets.schemas import DatasetCreateRequest, DeclaredColumn, SourceCreateRequest
from app.datasets.service import DatasetService
from app.db.models import (
    ConnectionAuditRecord,
    ConnectionObservationRecord,
    DatasetVersionRecord,
    OperatorBindingRecord,
    WorkspaceConnectionRecord,
    utcnow,
)
from app.integrations.access import LIVE_PROVIDERS, approved, in_scope, live_enabled, source_access
from app.integrations.adapters import adapter_for
from app.integrations.adapters.base import AdapterContext, AdapterResult
from app.integrations.bindings import binding_summary, sync_operator_bindings
from app.integrations.errors import (
    AssetNotFound,
    AuthorizationDenied,
    BindingNotFound,
    CapabilityUnsupported,
    ConnectionDisabled,
    ConnectionNotFound,
    InvalidConnectionConfig,
    ProviderUnavailable,
    normalize_provider_error,
)
from app.integrations.schemas import (
    AssetDetail,
    AssetSummary,
    AuditEvent,
    CapabilityReadiness,
    ConnectionDetail,
    ConnectionPatchRequest,
    ConnectionPolicy,
    ConnectionSummary,
    ConnectionWriteRequest,
    Observation,
    RegisterAssetRequest,
    SemanticQuerySpec,
)
from app.limits import expensive
from app.observability import log_event
from app.security.local_identity import ROLE_RANK
from app.workspaces.errors import ArchivedWorkspaceError, WorkspaceError, WorkspaceForbidden
from app.workspaces.schemas import WorkspaceDetail
from app.workspaces.service import WorkspaceService

logger = logging.getLogger("cortex.integrations")

STALE_AFTER = timedelta(hours=24)
TABLE_PROVIDERS = {"databricks_sql", "unity_catalog", "delta_gold", "synthetic"}
READINESS_BY_FAILURE = {
    "not_configured": "not_configured",
    "compute_unavailable": "compute_unavailable",
    "compute_not_permitted": "restricted",
    "authorization_denied": "restricted",
    "timeout": "degraded",
    "rate_limited": "degraded",
    "limit_exceeded": "degraded",
}


class IntegrationService:
    def __init__(self, session: Session, workspaces: WorkspaceService, datasets: DatasetService, settings: Settings) -> None:
        self.session = session
        self.workspaces = workspaces
        self.datasets = datasets
        self.settings = settings
        sync_operator_bindings(session, settings)

    def list_bindings(self) -> list:
        rows = list(self.session.scalars(select(OperatorBindingRecord).order_by(OperatorBindingRecord.name)))
        return [binding_summary(item, self.settings) for item in rows]

    def list_connections(self, workspace_id: str, *, q: str = "", provider: str = "", status: str = "") -> list[ConnectionSummary]:
        workspace = self._member(workspace_id)
        rows = list(
            self.session.scalars(
                select(WorkspaceConnectionRecord)
                .where(WorkspaceConnectionRecord.workspace_id == workspace.id)
                .order_by(WorkspaceConnectionRecord.name)
            )
        )
        summaries = [self._summary(item) for item in rows]
        if q:
            needle = q.lower()
            summaries = [item for item in summaries if needle in item.name.lower() or needle in item.provider_type]
        if provider:
            summaries = [item for item in summaries if item.provider_type == provider]
        if status:
            summaries = [item for item in summaries if item.status == status]
        return summaries

    def get_connection(self, workspace_id: str, connection_id: str) -> ConnectionDetail:
        workspace = self._member(workspace_id)
        row = self._connection(workspace.id, connection_id)
        observations = list(
            self.session.scalars(
                select(ConnectionObservationRecord)
                .where(ConnectionObservationRecord.connection_id == row.id)
                .order_by(ConnectionObservationRecord.observed_at.desc())
                .limit(20)
            )
        )
        binding = self._binding(row.binding_id)
        summary = self._summary(row)
        limitations = []
        if row.provider_type in LIVE_PROVIDERS and not live_enabled(self.settings, row.provider_type):
            limitations.append("Adapter is implemented. Live Azure calls are disabled in this environment.")
        if row.provider_type == "delta_gold":
            limitations.append("Only owners of the RetailSur workspace may read this source.")
        if binding.compute_sensitive and not self.settings.databricks_allow_compute:
            limitations.append("Compute-sensitive operations require an explicit operator policy.")
        if row.provider_type == "synthetic":
            limitations.append("This connection is an explicit synthetic fixture.")
        return ConnectionDetail(
            **summary.model_dump(),
            policy=ConnectionPolicy(
                agent_access=row.agent_access,
                capabilities=list(row.capabilities_json or []),
                authorized_resources=list(row.authorized_resources_json or []),
                max_duration_ms=row.max_duration_ms,
                max_result_bytes=row.max_result_bytes,
                max_rows=row.max_rows,
            ),
            binding=binding_summary(binding, self.settings),
            last_success=row.last_success_json,
            last_failure=row.last_failure_json,
            observations=[self._observation(item) for item in observations],
            limitations=limitations,
        )

    def create_connection(self, workspace_id: str, payload: ConnectionWriteRequest) -> ConnectionDetail:
        workspace = self._editor(workspace_id)
        binding = self._binding(payload.binding_id)
        self._require_binding_scope(binding, workspace)
        capabilities = self._subset(payload.capabilities or list(binding.capabilities_json or []), list(binding.capabilities_json or []))
        resources = self._subset(payload.authorized_resources or list(binding.eligible_resources_json or []), list(binding.eligible_resources_json or []))
        row = WorkspaceConnectionRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            binding_id=binding.id,
            name=payload.name.strip(),
            provider_type=binding.provider_type,
            enabled=True,
            agent_access=payload.agent_access,
            capabilities_json=capabilities,
            authorized_resources_json=resources,
            max_duration_ms=payload.max_duration_ms,
            max_result_bytes=payload.max_result_bytes,
            max_rows=payload.max_rows,
            configuration_json={"binding_id": binding.id},
            created_by=self.workspaces.identity.id,
        )
        self.session.add(row)
        self.session.flush()
        self._audit(row, "configuration", "ok")
        return self.get_connection(workspace.id, row.id)

    def patch_connection(self, workspace_id: str, connection_id: str, payload: ConnectionPatchRequest) -> ConnectionDetail:
        workspace = self._editor(workspace_id)
        row = self._connection(workspace.id, connection_id)
        binding = self._binding(row.binding_id)
        if payload.name is not None:
            row.name = payload.name.strip()
        if payload.enabled is not None:
            row.enabled = payload.enabled
        if payload.agent_access is not None:
            row.agent_access = payload.agent_access
        if payload.capabilities is not None:
            row.capabilities_json = self._subset(payload.capabilities, list(binding.capabilities_json or []))
        if payload.authorized_resources is not None:
            row.authorized_resources_json = self._subset(payload.authorized_resources, list(binding.eligible_resources_json or []))
        if payload.max_duration_ms is not None:
            row.max_duration_ms = payload.max_duration_ms
        if payload.max_result_bytes is not None:
            row.max_result_bytes = payload.max_result_bytes
        if payload.max_rows is not None:
            row.max_rows = payload.max_rows
        row.configuration_revision += 1
        row.updated_at = utcnow()
        self._audit(row, "configuration" if payload.enabled is None else ("disable" if payload.enabled is False else "enable"), "ok")
        return self.get_connection(workspace.id, row.id)

    def verify_connection(self, workspace_id: str, connection_id: str) -> ConnectionDetail:
        workspace = self._editor(workspace_id)
        row = self._require_enabled(workspace.id, connection_id)
        started = monotonic()
        data: dict[str, Any] = {}
        try:
            result = self._call(row, "verify", lambda adapter, context: adapter.verify(context))
            result_ok, category, notes, data = result.ok, result.failure_category, result.notes, result.data
        except WorkspaceError as exc:
            result_ok, category, notes = False, exc.code, exc.message
        duration = round((monotonic() - started) * 1000)
        payload = {
            "observed_at": utcnow().isoformat(),
            "outcome": "ok" if result_ok else "failed",
            "capability": "verify",
            "data": data,
            "notes": notes,
        }
        row.last_verification_json = payload
        if result_ok:
            self._note_success(row, payload)
        else:
            row.last_failure_json = payload
        row.updated_at = utcnow()
        self._audit(row, "verify", "ok" if result_ok else "failed", capability="verify", failure=category, duration=duration)
        return self.get_connection(workspace.id, row.id)

    def discover(self, workspace_id: str, connection_id: str) -> list[AssetSummary]:
        workspace = self._member(workspace_id)
        row = self._require_enabled(workspace.id, connection_id)
        self._require_capability(row, "discover")
        assets = self._call(row, "discover", lambda adapter, context: adapter.discover(context))
        self._note_success(row, {"capability": "discover", "observed_at": utcnow().isoformat()})
        return assets

    def inspect(self, workspace_id: str, connection_id: str, asset_id: str) -> AssetDetail:
        workspace = self._member(workspace_id)
        row = self._require_enabled(workspace.id, connection_id)
        self._require_capability(row, "inspect")
        self._require_resource(row, asset_id)
        return self._call(row, "inspect", lambda adapter, context: adapter.inspect(context, asset_id))

    def register_asset(self, workspace_id: str, connection_id: str, payload: RegisterAssetRequest):
        workspace = self._editor(workspace_id)
        if not payload.data_policy_acknowledged:
            from app.datasets.errors import PolicyAcknowledgementError

            raise PolicyAcknowledgementError("Acknowledge the data policy before registering a dataset.")
        row = self._require_enabled(workspace.id, connection_id)
        self._require_capability(row, "inspect")
        asset = self.inspect(workspace.id, connection_id, payload.asset_id)
        source_type = "azure_data_lake" if row.provider_type == "adls_gen2" else (
            "other_external" if row.provider_type == "synthetic" else "azure_data_lake" if row.provider_type == "delta_gold" else "azure_databricks"
        )
        provider_kind = "external_reference"
        declared = [DeclaredColumn(name=str(item.get("name")), declared_type=str(item.get("type") or "unknown")) for item in asset.columns if item.get("name")]
        from app.datasets.service import _slugify

        dataset = self.datasets.create_dataset(
            workspace.id,
            DatasetCreateRequest(
                name=payload.name or f"{asset.name} · {row.name}",
                slug=payload.slug or f"{_slugify(asset.name)}-{row.id[:8]}",
                source=SourceCreateRequest(
                    name=f"{row.name} / {asset.name}",
                    source_type=source_type,
                    provider_kind=provider_kind,
                    description="Registered from the Integration Control Plane.",
                    configuration={"connection_id": row.id, "asset_id": asset.id, "provider_type": row.provider_type},
                ),
                classification=payload.classification,
                declared_columns=declared,
                data_policy_acknowledged=True,
            ),
        )
        if dataset.current_version_id:
            version = self.datasets.repo.get_version(workspace.id, dataset.id, dataset.current_version_id)
            version.provenance_json = {
                **(version.provenance_json or {}),
                "connection_id": row.id,
                "asset_id": asset.id,
                "provider_type": row.provider_type,
                "labelled_synthetic": row.provider_type == "synthetic",
                "notes": "Registered from authorized discovery. Publishing a semantic mapping is a separate step.",
            }
            if row.provider_type in TABLE_PROVIDERS and asset.kind in {"table", "file"}:
                version.storage_kind = "connection_asset"  # availability follows the connection on every read
            if row.provider_type == "synthetic":
                version.provenance_kind = "synthetic_demo"
                version.row_count = (asset.metadata or {}).get("row_count")
        self.session.flush()
        self._audit(row, "register_dataset", "ok", capability="inspect", evidence=dataset.id)
        return self.datasets.get_dataset(workspace.id, dataset.id)

    def query_asset(self, workspace_id: str, connection_id: str, asset_id: str, spec: SemanticQuerySpec) -> dict[str, Any]:
        workspace = self._member(workspace_id)
        row = self._require_enabled(workspace.id, connection_id)
        self._require_capability(row, "semantic_query")
        self._require_resource(row, asset_id)
        result = self._call(row, "semantic_query", lambda adapter, context: adapter.semantic_query(context, asset_id, spec))
        if not result.ok:
            raise ProviderUnavailable(result.notes or "Provider did not execute the semantic query.")
        data = result.data
        source = {
            "source_version": data.get("source_version"),
            "data_through": (data.get("coverage") or {}).get("date_to"),
            "observed_at": data.get("observed_at"),
        }
        sources = {**((row.last_success_json or {}).get("sources") or {}), asset_id: source}
        row.last_success_json = {
            "capability": "semantic_query",
            "observed_at": data.get("observed_at"),
            "sources": sources,
        }
        return data

    def operations(self, workspace_id: str, connection_id: str) -> dict[str, Any]:
        workspace = self._member(workspace_id)
        row = self._require_enabled(workspace.id, connection_id)
        self._require_capability(row, "operations_observe")
        result = self._call(row, "operations_observe", lambda adapter, context: adapter.operations(context))
        if not result.ok:
            raise ProviderUnavailable(result.notes or "Operational observations are unavailable.")
        return result.data

    def list_audit(self, workspace_id: str, *, connection_id: str | None = None, limit: int = 50, offset: int = 0) -> list[AuditEvent]:
        workspace = self._member(workspace_id)
        query = select(ConnectionAuditRecord).where(ConnectionAuditRecord.workspace_id == workspace.id)
        if connection_id:
            query = query.where(ConnectionAuditRecord.connection_id == connection_id)
        rows = list(self.session.scalars(query.order_by(ConnectionAuditRecord.created_at.desc()).offset(offset).limit(min(limit, 100))))
        return [
            AuditEvent(
                id=item.id,
                connection_id=item.connection_id,
                actor_id=item.actor_id,
                category=item.category,
                capability=item.capability,
                outcome=item.outcome,
                failure_category=item.failure_category,
                duration_ms=item.duration_ms,
                created_at=item.created_at,
                evidence_ref=item.evidence_ref,
            )
            for item in rows
        ]

    def execute_published_metric(self, version: DatasetVersionRecord, spec: SemanticQuerySpec) -> dict[str, Any]:
        access = source_access(self.session, self.settings, version)
        if access.code or access.connection is None or access.asset_id is None:
            raise ProviderUnavailable(access.message or "No authorized connection backs this dataset.")
        return self.query_asset(version.workspace_id, access.connection.id, access.asset_id, spec)

    def observe_pipelines(self, workspace_id: str) -> list[tuple[WorkspaceConnectionRecord, dict[str, Any] | None]]:
        """Asks each authorized provider for recent runs. None means that provider gave no answer."""
        workspace = self._editor(workspace_id)
        collected: list[tuple[WorkspaceConnectionRecord, dict[str, Any] | None]] = []
        for row in self.pipeline_connections(workspace.id):
            try:
                collected.append((row, self.operations(workspace.id, row.id)))
            except WorkspaceError:
                collected.append((row, None))  # recorded and logged by _call; other connections still report
        return collected

    def pipeline_connections(self, workspace_id: str) -> list[WorkspaceConnectionRecord]:
        rows = self.session.scalars(
            select(WorkspaceConnectionRecord)
            .where(
                WorkspaceConnectionRecord.workspace_id == workspace_id,
                WorkspaceConnectionRecord.provider_type.in_(("azure_data_factory", "synthetic")),
                WorkspaceConnectionRecord.enabled.is_(True),
            )
            .order_by(WorkspaceConnectionRecord.name)
        )
        return [row for row in rows if "operations_observe" in self._capabilities(row)]

    def readiness(self, row: WorkspaceConnectionRecord) -> list[CapabilityReadiness]:
        binding = self._binding(row.binding_id)
        latest: dict[str, ConnectionObservationRecord] = {}
        for capability in row.capabilities_json or []:
            found = self.session.scalar(
                select(ConnectionObservationRecord)
                .where(
                    ConnectionObservationRecord.connection_id == row.id,
                    ConnectionObservationRecord.capability == capability,
                )
                .order_by(ConnectionObservationRecord.observed_at.desc())
                .limit(1)
            )
            if found is not None:
                latest[capability] = found
        items = []
        for capability in row.capabilities_json or []:
            seen = self._observation(latest[capability]) if capability in latest else None
            state, notes = "unverified", None
            if not binding.capabilities_json:
                state, notes = "not_configured", "The operator binding is no longer configured."
            elif capability not in self._capabilities(row):
                state, notes = "unsupported", "The operator binding does not offer this capability."
            elif not row.enabled:
                state, notes = "restricted", "The connection is disabled."
            elif row.provider_type in LIVE_PROVIDERS and not live_enabled(self.settings, row.provider_type):
                state, notes = "restricted", "Live access is disabled by the operator."
            elif row.provider_type == "databricks_sql" and capability == "semantic_query" and not self.settings.databricks_allow_compute:
                state, notes = "restricted", "SQL Warehouse compute is not enabled by the operator."
            elif seen is not None:
                state = "verified" if seen.outcome == "ok" else READINESS_BY_FAILURE.get(seen.failure_category or "", "failed")
                notes = seen.notes
            items.append(
                CapabilityReadiness(
                    capability=capability,
                    state=state,  # type: ignore[arg-type]
                    last_observed_at=seen.observed_at if seen else None,
                    stale=bool(seen and seen.stale),
                    failure_category=seen.failure_category if seen else None,
                    notes=notes,
                )
            )
        return items

    def _call(
        self,
        row: WorkspaceConnectionRecord,
        capability: str,
        operation: Callable[[Any, AdapterContext], Any],
    ) -> Any:
        """Every provider call goes through here: budget, normalized errors, observation and log."""
        workspace = self.workspaces.get(row.workspace_id)
        self._require_binding_scope(self._binding(row.binding_id), workspace)
        context = self._context(row)
        live = row.provider_type in LIVE_PROVIDERS and live_enabled(self.settings, row.provider_type)
        if live and workspace.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot query live sources.")
        started = monotonic()
        failure: WorkspaceError | None = None
        result: Any = None
        self.session.commit()  # hold no database lock while waiting for the provider
        try:
            with expensive("provider_read", self.settings) if live else nullcontext():
                result = operation(adapter_for(row.provider_type), context)
        except Exception as exc:
            failure = normalize_provider_error(exc)
        duration = round((monotonic() - started) * 1000)
        ok, category, notes = failure is None, None, None
        if failure is not None:
            category, notes = failure.code, failure.message
        elif isinstance(result, AdapterResult):
            ok, category, notes = result.ok, result.failure_category, result.notes
        log_event(
            logger,
            "provider_call",
            level=logging.INFO if ok else logging.WARNING,
            provider=row.provider_type,
            capability=capability,
            connection_id=row.id,
            workspace_id=row.workspace_id,
            outcome="ok" if ok else "failed",
            error=category,
            duration_ms=duration,
        )
        self._record_observation(row, capability, "ok" if ok else "failed", category, duration, notes)
        self.session.commit()  # a raised failure rolls the request back; the observation must survive
        if failure is not None:
            raise failure
        return result

    def _capabilities(self, row: WorkspaceConnectionRecord) -> list[str]:
        return approved(row.capabilities_json, self._binding(row.binding_id).capabilities_json)

    def _resources(self, row: WorkspaceConnectionRecord) -> list[str]:
        return approved(row.authorized_resources_json, self._binding(row.binding_id).eligible_resources_json)

    def _require_binding_scope(self, binding: OperatorBindingRecord, workspace: WorkspaceDetail) -> None:
        """An operator may limit a binding to one workspace and a minimum role."""
        only = (binding.config_json or {}).get("workspace_id")
        minimum = (binding.config_json or {}).get("minimum_role", "viewer")
        if (only and only != workspace.id) or ROLE_RANK[workspace.role or "viewer"] < ROLE_RANK[minimum]:
            raise AuthorizationDenied("This source is not authorized for this workspace or role.")

    def _note_success(self, row: WorkspaceConnectionRecord, payload: dict[str, Any]) -> None:
        """Keeps what is known about each source; freshness reads it."""
        sources = (row.last_success_json or {}).get("sources")
        row.last_success_json = {**payload, **({"sources": sources} if sources else {})}

    def _summary(self, row: WorkspaceConnectionRecord) -> ConnectionSummary:
        status = self._status(row)
        verified_at = None
        stale = False
        if row.last_verification_json and row.last_verification_json.get("observed_at"):
            verified_at = datetime.fromisoformat(str(row.last_verification_json["observed_at"]).replace("Z", "+00:00"))
            if verified_at.tzinfo is None:
                verified_at = verified_at.replace(tzinfo=timezone.utc)
            stale = datetime.now(timezone.utc) - verified_at > STALE_AFTER
        binding = self.session.get(OperatorBindingRecord, row.binding_id)
        return ConnectionSummary(
            id=row.id,
            workspace_id=row.workspace_id,
            name=row.name,
            provider_type=row.provider_type,  # type: ignore[arg-type]
            binding_id=row.binding_id,
            status=status,  # type: ignore[arg-type]
            enabled=row.enabled,
            agent_access=row.agent_access,
            capabilities=list(row.capabilities_json or []),
            authorized_resources=list(row.authorized_resources_json or []),
            last_verified_at=verified_at,
            last_verified_stale=stale,
            compute_sensitive=bool(binding.compute_sensitive) if binding else False,
            labelled_synthetic=row.provider_type == "synthetic",
            readiness=self.readiness(row),
            configuration_revision=row.configuration_revision,
            updated_at=row.updated_at,
        )

    def _status(self, row: WorkspaceConnectionRecord) -> str:
        if not row.enabled:
            return "disabled"
        binding = self.session.get(OperatorBindingRecord, row.binding_id)
        if binding is None or not binding.capabilities_json:
            return "not_configured"
        if not row.last_verification_json:
            return "unverified"
        outcome = row.last_verification_json.get("outcome")
        if outcome == "ok":
            data = row.last_verification_json.get("data") or {}
            failed = set(data.get("failed") or [])
            authorized = set(row.capabilities_json or [])
            if failed & authorized:
                return "degraded"
            return "operational"
        return "unavailable"

    def _observation(self, row: ConnectionObservationRecord) -> Observation:
        observed = row.observed_at
        if observed.tzinfo is None:
            observed = observed.replace(tzinfo=timezone.utc)
        stale = datetime.now(timezone.utc) - observed > timedelta(seconds=row.stale_after_seconds)
        return Observation(
            id=row.id,
            capability=row.capability,
            outcome=row.outcome,
            failure_category=row.failure_category,
            duration_ms=row.duration_ms,
            observed_at=row.observed_at,
            stale=stale,
            notes=row.notes,
        )

    def _record_observation(self, row: WorkspaceConnectionRecord, capability: str, outcome: str, failure: str | None, duration: int | None, notes: str | None) -> None:
        self.session.add(
            ConnectionObservationRecord(
                id=str(uuid4()),
                workspace_id=row.workspace_id,
                connection_id=row.id,
                capability=capability,
                outcome=outcome,
                failure_category=failure,
                duration_ms=duration,
                notes=notes,
            )
        )
        self.session.flush()

    def _audit(self, row: WorkspaceConnectionRecord, category: str, outcome: str, *, capability: str | None = None, failure: str | None = None, duration: int | None = None, evidence: str | None = None) -> None:
        self.session.add(
            ConnectionAuditRecord(
                id=str(uuid4()),
                workspace_id=row.workspace_id,
                connection_id=row.id,
                actor_id=self.workspaces.identity.id,
                category=category,
                capability=capability,
                outcome=outcome,
                failure_category=failure,
                duration_ms=duration,
                evidence_ref=evidence,
            )
        )

    def _context(self, row: WorkspaceConnectionRecord) -> AdapterContext:
        binding = self._binding(row.binding_id)
        return AdapterContext(
            connection_id=row.id,
            workspace_id=row.workspace_id,
            provider_type=row.provider_type,
            binding_config=dict(binding.config_json or {}),
            authorized_resources=self._resources(row),
            capabilities=self._capabilities(row),
            max_duration_ms=row.max_duration_ms,
            max_result_bytes=row.max_result_bytes,
            max_rows=row.max_rows,
            live_enabled=live_enabled(self.settings, row.provider_type),
            allow_compute=self.settings.databricks_allow_compute,
            auth=self.settings.auth,
            deadline=monotonic() + min(4 * row.max_duration_ms / 1000, 90),
        )

    def _require_enabled(self, workspace_id: str, connection_id: str) -> WorkspaceConnectionRecord:
        row = self._connection(workspace_id, connection_id)
        if not row.enabled:
            raise ConnectionDisabled("This connection is disabled. Previous evidence remains available.")
        return row

    def _require_capability(self, row: WorkspaceConnectionRecord, capability: str) -> None:
        if capability not in self._capabilities(row):
            raise CapabilityUnsupported(f"Capability {capability} is not enabled on this connection.")

    def _require_resource(self, row: WorkspaceConnectionRecord, asset_id: str) -> None:
        allowed = self._resources(row)
        if not allowed:
            raise AuthorizationDenied("No authorized resources are configured for this connection.")
        if in_scope(asset_id, allowed):
            return
        raise AuthorizationDenied("The requested asset is outside the authorized resource scope.")

    def _subset(self, requested: list[str], allowed: list[str]) -> list[str]:
        if not allowed:
            raise InvalidConnectionConfig("The operator binding has no eligible resources or capabilities.")
        extra = [item for item in requested if item not in allowed]
        if extra:
            raise InvalidConnectionConfig("Workspace settings cannot expand operator-approved scope.")
        return requested

    def _connection(self, workspace_id: str, connection_id: str) -> WorkspaceConnectionRecord:
        row = self.session.get(WorkspaceConnectionRecord, connection_id)
        if row is None or row.workspace_id != workspace_id:
            raise ConnectionNotFound("Connection is not available in this workspace.")
        return row

    def _binding(self, binding_id: str) -> OperatorBindingRecord:
        row = self.session.get(OperatorBindingRecord, binding_id)
        if row is None:
            raise BindingNotFound("Operator binding is not available.")
        return row

    def _member(self, workspace_id: str):
        return self.workspaces.get(workspace_id)

    def _editor(self, workspace_id: str):
        detail = self.workspaces.get(workspace_id)
        if ROLE_RANK[detail.role or "viewer"] < ROLE_RANK["editor"]:
            raise WorkspaceForbidden("Editor access is required to change connections.")
        if detail.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot be modified until restored.")
        return detail
