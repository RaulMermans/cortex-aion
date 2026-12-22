from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha1
from hashlib import sha256
from typing import TYPE_CHECKING, Any, Optional
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import load_settings
from app.db.models import (
    AnalyticalViewRecord,
    DataContractRecord,
    DataContractValidationRecord,
    DataProfileRecord,
    DataSourceRecord,
    DatasetRecord,
    DatasetVersionRecord,
    EntityDatasetMappingRecord,
    EntitySegmentRecord,
    EntityTypeRecord,
    FreshnessPolicyRecord,
    OntologyRecord,
    OntologyRevisionRecord,
    OperationalAlertAckRecord,
    OperationalObservationRecord,
    PipelineDefinitionRecord,
    PipelineRunRecord,
    WorkspaceConnectionRecord,
    utcnow,
)
from app.datasets.models import SECRET_KEYS
from app.datasets.service import DatasetService
from app.integrations.access import source_access
from app.operations.errors import (
    AlertNotFound,
    InvalidOperationsRequest,
    PipelineNotFound,
    PipelineRunNotFound,
)
from app.operations.evidence import INTERPRETATION, QUARANTINED_LINES, README_SOURCE
from app.operations.providers import UnconnectedAzureMonitorProvider
from app.operations.schemas import (
    AssetRef,
    ConnectedSourceQuality,
    EvidenceRef,
    FreshnessPolicyWrite,
    FreshnessStatus,
    LineageEdge,
    LineageGraph,
    LineageNode,
    ObservedRun,
    ObservedRuns,
    ObservedSource,
    OperationalAlert,
    OperationsContext,
    OperationsOverview,
    PipelineDetail,
    PipelinePatchRequest,
    PipelineRunDetail,
    PipelineRunSummary,
    PipelineSummary,
    PipelineTopology,
    PipelineWriteRequest,
    ProviderHealthItem,
    QualityOverview,
    QualityRuleResult,
    QuarantineEvidence,
    StageObservation,
    TopologyEdge,
    TopologyNode,
)
from app.workspaces.errors import ArchivedWorkspaceError, WorkspaceForbidden
from app.workspaces.service import WorkspaceService
from app.security.local_identity import ROLE_RANK

if TYPE_CHECKING:
    from app.integrations.service import IntegrationService

MAX_LINEAGE_NODES = 80
MAX_LINEAGE_DEPTH = 6

# Runs reported by a provider, stored as observations and listed apart from documented evidence.
PIPELINE_RUN = "pipeline_run"


def _sortable(value: Optional[datetime]) -> datetime:
    """SQLite returns times without a zone and PostgreSQL with one; both are UTC."""
    if value is None:
        return datetime.min.replace(tzinfo=timezone.utc)
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def ops_provenance(kind: str | None) -> str:
    mapping = {
        "synthetic_demo": "synthetic_demonstration",
        "synthetic_demonstration": "synthetic_demonstration",
        "authorized_local_upload": "locally_observed",
        "locally_observed": "locally_observed",
        "historical_documented": "historical_documented",
        "historical_evidence": "historical_documented",
        "external_unverified": "unavailable",
        "verified_live": "verified_live",
        "unavailable": "unavailable",
        "n/a": "locally_observed",
    }
    return mapping.get(kind or "", "unavailable")


class OperationsService:
    def __init__(self, session: Session, workspaces: WorkspaceService, datasets: DatasetService) -> None:
        self.session = session
        self.workspaces = workspaces
        self.datasets = datasets
        self.azure = UnconnectedAzureMonitorProvider()

    def overview(self, workspace_id: str, *, for_agent: bool = False) -> OperationsOverview:
        workspace = self._member(workspace_id)
        observed = self.observed_runs(workspace.id, for_agent=for_agent, limit=5)
        pipelines = self.list_pipelines(workspace.id)
        runs = [self._run_summary(row) for row in self._runs(workspace.id)]
        quality = self.quality(workspace.id)
        alerts = [item for item in self.alerts(workspace.id) if item.active and not item.acknowledged]
        freshness = self.freshness(workspace.id)
        latest = sorted(runs, key=lambda item: _sortable(item.completed_at), reverse=True)[:5]
        return OperationsOverview(
            pipelines=len([item for item in pipelines if item.status == "active"]),
            runs_with_evidence=len(runs),
            latest_outcomes=latest,
            quality_failed_rules=quality.rules_failed,
            active_alerts=len(alerts),
            freshness_unknown=len([item for item in freshness if item.state == "unknown"]),
            # A successful answer from Data Factory within a day; past runs alone never set this.
            azure_live=any(item.provenance == "verified_live" and item.state == "verified" for item in observed.sources),
            observed=observed,
            provenance_notes=[
                "Local, historical and synthetic evidence are listed separately.",
                "Azure execution remains in Data Factory. Cortex Aion only shows authorized observations.",
            ],
        )

    def observed_runs(self, workspace_id: str, *, for_agent: bool = False, limit: int = 50) -> ObservedRuns:
        """The last answers from providers. Reading them never contacts Azure."""
        workspace = self._member(workspace_id)
        integrations = self._integrations()
        sources: list[ObservedSource] = []
        for row in integrations.pipeline_connections(workspace.id):
            if for_agent and not row.agent_access:
                continue
            ready = next(item for item in integrations.readiness(row) if item.capability == "operations_observe")
            sources.append(
                ObservedSource(
                    connection_id=row.id,
                    name=row.name,
                    provenance="synthetic_demonstration" if row.provider_type == "synthetic" else "verified_live",
                    state="stale" if ready.state == "verified" and ready.stale else ready.state,
                    last_observed_at=ready.last_observed_at,
                    message=ready.notes,
                )
            )
        rows = self.session.scalars(
            select(OperationalObservationRecord)
            .where(
                OperationalObservationRecord.workspace_id == workspace.id,
                OperationalObservationRecord.category == PIPELINE_RUN,
                OperationalObservationRecord.resource_id.in_([item.connection_id for item in sources]),
            )
            .order_by(OperationalObservationRecord.observed_at.desc())
            .limit(500)
        )
        runs = [
            ObservedRun(
                observation_id=row.id,
                connection_id=row.resource_id or "",
                observed_at=row.observed_at,  # type: ignore[arg-type]
                provenance=row.provenance_kind,  # type: ignore[arg-type]
                **row.value_json,
            )
            for row in rows
        ]
        runs.sort(key=lambda item: _sortable(item.started_at), reverse=True)
        return ObservedRuns(sources=sources, runs=runs[:limit])

    def refresh_observed_runs(self, workspace_id: str) -> ObservedRuns:
        """Asks the authorized providers now and stores what they answer. It never starts or changes a run."""
        workspace = self._editor(workspace_id)
        for connection, payload in self._integrations().observe_pipelines(workspace.id):
            for run in (payload or {}).get("runs") or []:
                self._store_run(workspace.id, connection, run, (payload or {})["observed_at"])
        self.session.flush()
        return self.observed_runs(workspace.id)

    def _store_run(self, workspace_id: str, connection: WorkspaceConnectionRecord, run: dict[str, Any], observed_at: str) -> None:
        # shortcut: observations are never pruned, add retention if a factory runs hundreds of times a day
        key = "run:" + sha256(f"{connection.id}:{run['run_id']}".encode()).hexdigest()
        row = self.session.scalar(
            select(OperationalObservationRecord).where(
                OperationalObservationRecord.workspace_id == workspace_id, OperationalObservationRecord.seed_key == key
            )
        )
        if row is None:
            row = OperationalObservationRecord(
                id=str(uuid4()), workspace_id=workspace_id, seed_key=key, category=PIPELINE_RUN, resource_kind="pipeline"
            )
            self.session.add(row)
        synthetic = connection.provider_type == "synthetic"
        value = ObservedRun(
            observation_id=row.id,
            connection_id=connection.id,
            pipeline_name=run["name"],
            observed_at=observed_at,  # type: ignore[arg-type]
            provenance="synthetic_demonstration" if synthetic else "verified_live",
            **{key: run.get(key) for key in ("run_id", "status", "started_at", "completed_at", "duration_ms", "error")},
        )
        row.resource_id = connection.id
        row.severity = "error" if value.status == "failed" else "info"
        row.title = f"{value.pipeline_name}: {value.status}"[:200]
        row.description = "Pipeline run reported by a synthetic fixture." if synthetic else "Pipeline run reported by Azure Data Factory."
        row.observed_at = value.observed_at
        row.provenance_kind = value.provenance
        row.evidence_reference = f"pipeline_run:{value.run_id}"[:240]
        row.value_json = value.model_dump(
            mode="json", include={"pipeline_name", "run_id", "status", "started_at", "completed_at", "duration_ms", "error"}
        )

    def _source_note(self, version: DatasetVersionRecord) -> dict[str, Any]:
        """What the last successful read said about this source."""
        access = source_access(self.session, self.datasets.settings, version)
        noted = (access.connection.last_success_json or {}).get("sources") if access.connection else None
        return (noted or {}).get(access.asset_id) or {}

    def _integrations(self) -> IntegrationService:
        from app.integrations.service import IntegrationService

        return IntegrationService(self.session, self.workspaces, self.datasets, self.datasets.settings)

    def _connected_sources(self, workspace_id: str, datasets: list[DatasetRecord]) -> list[ConnectedSourceQuality]:
        integrations = self._integrations()
        items = []
        for dataset in datasets:
            version = self.session.get(DatasetVersionRecord, dataset.current_version_id or "")
            if version is None or version.storage_kind != "connection_asset":
                continue
            access = source_access(self.session, self.datasets.settings, version)
            ready = None
            source = self._source_note(version)
            if access.connection is not None:
                ready = next((item for item in integrations.readiness(access.connection) if item.capability == "semantic_query"), None)
            items.append(
                ConnectedSourceQuality(
                    dataset_id=dataset.id,
                    dataset_name=dataset.name,
                    availability="available" if access.code is None else "registered_not_connected",
                    state=ready.state if ready else "not_configured",
                    last_observed_at=ready.last_observed_at if ready else None,
                    failure_category=ready.failure_category if ready else access.code,
                    source_version=source.get("source_version"),
                    data_through=source.get("data_through"),
                    notes=access.message or "Schema contracts can be checked. Row-level rules are not evaluated on connected sources.",
                )
            )
        return items

    def list_pipelines(self, workspace_id: str, *, include_archived: bool = False) -> list[PipelineSummary]:
        workspace = self._member(workspace_id)
        stmt = select(PipelineDefinitionRecord).where(PipelineDefinitionRecord.workspace_id == workspace.id)
        if not include_archived:
            stmt = stmt.where(PipelineDefinitionRecord.status == "active")
        rows = list(self.session.scalars(stmt.order_by(PipelineDefinitionRecord.name.asc())))
        return [self._pipeline_summary(row) for row in rows]

    def get_pipeline(self, workspace_id: str, pipeline_id: str) -> PipelineDetail:
        workspace = self._member(workspace_id)
        row = self._pipeline(workspace.id, pipeline_id)
        summary = self._pipeline_summary(row)
        topology = PipelineTopology.model_validate(row.topology_json or {"nodes": [], "edges": []})
        limitations = list((row.provenance_json or {}).get("limitations") or [])
        limitations.append("This catalog does not execute, retry or cancel pipelines.")
        if row.category in {"azure_databricks", "azure_data_factory", "lakehouse_transformation"}:
            limitations.append("Azure owns execution. This application only stores monitoring metadata.")
        return PipelineDetail(**summary.model_dump(), topology=topology, limitations=limitations)

    def register_pipeline(self, workspace_id: str, payload: PipelineWriteRequest) -> PipelineDetail:
        workspace = self._editor(workspace_id)
        self._reject_secrets(payload.model_dump())
        now = utcnow()
        topology = payload.topology or PipelineTopology(
            nodes=[TopologyNode(id="source", label="Source", kind="source"), TopologyNode(id="output", label="Output", kind="asset")],
            edges=[TopologyEdge(id="e1", source="source", target="output")],
        )
        record = PipelineDefinitionRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            name=payload.name.strip(),
            description=payload.description,
            provider_kind=payload.provider_kind,
            category=payload.category,
            external_reference=payload.external_reference,
            source_assets_json=[item.model_dump() for item in payload.source_assets],
            output_assets_json=[item.model_dump() for item in payload.output_assets],
            topology_json=topology.model_dump(),
            provenance_kind="locally_observed",
            provenance_json={"notes": payload.notes or "Registered as an application-level reference.", "limitations": []},
            status="active",
            created_at=now,
            updated_at=now,
        )
        self.session.add(record)
        self.session.flush()
        return self.get_pipeline(workspace.id, record.id)

    def patch_pipeline(self, workspace_id: str, pipeline_id: str, payload: PipelinePatchRequest) -> PipelineDetail:
        workspace = self._editor(workspace_id)
        row = self._pipeline(workspace.id, pipeline_id)
        if payload.name is not None:
            row.name = payload.name.strip()
        if payload.description is not None:
            row.description = payload.description
        if payload.status == "archived":
            row.status = "archived"
            row.archived_at = utcnow()
        elif payload.status == "active":
            row.status = "active"
            row.archived_at = None
        if payload.notes:
            meta = dict(row.provenance_json or {})
            meta["notes"] = payload.notes
            row.provenance_json = meta
        row.updated_at = utcnow()
        return self.get_pipeline(workspace.id, row.id)

    def list_runs(self, workspace_id: str, pipeline_id: str | None = None) -> list[PipelineRunSummary]:
        workspace = self._member(workspace_id)
        if pipeline_id:
            self._pipeline(workspace.id, pipeline_id)
        return [self._run_summary(row) for row in self._runs(workspace.id, pipeline_id)]

    def get_run(self, workspace_id: str, run_id: str) -> PipelineRunDetail:
        workspace = self._member(workspace_id)
        row = self.session.get(PipelineRunRecord, run_id)
        if row is None or row.workspace_id != workspace.id:
            raise PipelineRunNotFound("Pipeline run not found in this workspace.")
        pipeline = self._pipeline(workspace.id, row.pipeline_id)
        summary = self._run_summary(row, pipeline.name)
        stages = [StageObservation.model_validate(item) for item in (row.stages_json or [])]
        return PipelineRunDetail(
            **summary.model_dump(),
            stages=stages,
            input_stats=row.input_stats_json or {},
            output_stats=row.output_stats_json or {},
            quality_observations=row.quality_json or [],
            limitations=list(row.limitations_json or []),
        )

    def lineage(self, workspace_id: str, asset_id: str | None = None) -> LineageGraph:
        workspace = self._member(workspace_id)
        nodes: dict[str, LineageNode] = {}
        edges: list[LineageEdge] = []
        truncated_refs: list[str] = []

        def add_node(node: LineageNode) -> bool:
            if node.id in nodes:
                return True
            if len(nodes) >= MAX_LINEAGE_NODES:
                truncated_refs.append(node.id)
                return False
            nodes[node.id] = node
            return True

        def add_version_node(version_id: str | None, *, current: bool = False) -> None:
            if not version_id:
                return
            if f"version:{version_id}" in nodes:
                return
            version = self.session.get(DatasetVersionRecord, version_id)
            if version is None or version.workspace_id != workspace.id:
                add_node(
                    LineageNode(
                        id=f"version:{version_id}",
                        kind="dataset_version",
                        label="Unavailable dataset version",
                        href=None,
                        provenance="unavailable",
                        status="unavailable",
                        details={"version_id": version_id, "missing": True},
                    )
                )
                return
            dataset = self.session.get(DatasetRecord, version.dataset_id)
            added = add_node(
                LineageNode(
                    id=f"version:{version.id}",
                    kind="dataset_version",
                    label=f"{dataset.name if dataset else 'Dataset'} v{version.version_number}",
                    href=f"/w/{workspace.slug}/data/hub/{version.dataset_id}",
                    provenance=ops_provenance(version.provenance_kind),  # type: ignore[arg-type]
                    status=version.availability,
                    details={
                        "version_id": version.id,
                        "content_hash": version.content_hash,
                        "current": current,
                    },
                )
            )
            if added:
                edges.append(
                    LineageEdge(
                        id=f"e-ver-{version.id}",
                        source=f"dataset:{version.dataset_id}",
                        target=f"version:{version.id}",
                        edge_type="physical_processing" if version.storage_kind == "local_file" else "declared_pipeline",
                        label="current version" if current else "referenced version",
                    )
                )

        sources = list(self.session.scalars(select(DataSourceRecord).where(DataSourceRecord.workspace_id == workspace.id)))
        datasets = list(
            self.session.scalars(
                select(DatasetRecord).where(DatasetRecord.workspace_id == workspace.id, DatasetRecord.status == "active")
            )
        )
        for source in sources:
            add_node(
                LineageNode(
                    id=f"source:{source.id}",
                    kind="source",
                    label=source.name,
                    href=f"/w/{workspace.slug}/data/hub/sources",
                    provenance=ops_provenance(_source_provenance(source)),  # type: ignore[arg-type]
                    status=source.status,
                    details={"source_type": source.source_type, "provider_kind": source.provider_kind},
                )
            )
        for dataset in datasets:
            current = self.datasets.repo.get_version(workspace.id, dataset.id, dataset.current_version_id) if dataset.current_version_id else None
            add_node(
                LineageNode(
                    id=f"dataset:{dataset.id}",
                    kind="dataset",
                    label=dataset.name,
                    href=f"/w/{workspace.slug}/data/hub/{dataset.id}",
                    provenance=ops_provenance(current.provenance_kind if current else "unavailable"),  # type: ignore[arg-type]
                    status=dataset.status,
                    details={"slug": dataset.slug, "availability": current.availability if current else "unknown"},
                )
            )
            edges.append(
                LineageEdge(
                    id=f"e-source-{dataset.id}",
                    source=f"source:{dataset.source_id}",
                    target=f"dataset:{dataset.id}",
                    edge_type="physical_processing" if current and current.storage_kind == "local_file" else "declared_pipeline",
                    label="originates from",
                )
            )
            add_version_node(dataset.current_version_id, current=True)

        for pipeline in self.session.scalars(
            select(PipelineDefinitionRecord).where(
                PipelineDefinitionRecord.workspace_id == workspace.id,
                PipelineDefinitionRecord.status == "active",
            )
        ):
            add_node(
                LineageNode(
                    id=f"pipeline:{pipeline.id}",
                    kind="pipeline",
                    label=pipeline.name,
                    href=f"/w/{workspace.slug}/data/pipelines/{pipeline.id}",
                    provenance=pipeline.provenance_kind,  # type: ignore[arg-type]
                    status=pipeline.status,
                    details={"category": pipeline.category},
                )
            )
            for asset in pipeline.output_assets_json or []:
                target = asset.get("id")
                if target:
                    edges.append(
                        LineageEdge(
                            id=f"e-pipe-out-{pipeline.id}-{target}",
                            source=f"pipeline:{pipeline.id}",
                            target=f"dataset:{target}",
                            edge_type="declared_pipeline",
                            label="declared output",
                        )
                    )
            for asset in pipeline.source_assets_json or []:
                source_id = asset.get("id")
                if source_id:
                    edges.append(
                        LineageEdge(
                            id=f"e-pipe-in-{pipeline.id}-{source_id}",
                            source=f"dataset:{source_id}",
                            target=f"pipeline:{pipeline.id}",
                            edge_type="declared_pipeline",
                            label="declared input",
                        )
                    )

        views = list(
            self.session.scalars(
                select(AnalyticalViewRecord).where(
                    AnalyticalViewRecord.workspace_id == workspace.id,
                    AnalyticalViewRecord.status == "active",
                )
            )
        )
        segments = list(
            self.session.scalars(
                select(EntitySegmentRecord).where(
                    EntitySegmentRecord.workspace_id == workspace.id,
                    EntitySegmentRecord.status == "active",
                )
            )
        )
        ontology = self.session.scalar(select(OntologyRecord).where(OntologyRecord.workspace_id == workspace.id))
        revision_ids: set[str] = set()
        if ontology and ontology.current_revision_id:
            revision_ids.add(ontology.current_revision_id)
        revision_ids.update(view.ontology_revision_id for view in views)
        revision_ids.update(segment.ontology_revision_id for segment in segments)
        revisions = [
            row
            for row_id in revision_ids
            if (row := self.session.get(OntologyRevisionRecord, row_id)) is not None and row.workspace_id == workspace.id
        ]
        for missing_id in revision_ids - {row.id for row in revisions}:
            add_node(
                LineageNode(
                    id=f"revision:{missing_id}",
                    kind="ontology_revision",
                    label="Unavailable ontology revision",
                    href=f"/w/{workspace.slug}/data/ontology",
                    provenance="unavailable",
                    status="unavailable",
                    details={"revision_id": missing_id, "missing": True},
                )
            )
        for revision in revisions:
            add_node(
                LineageNode(
                    id=f"revision:{revision.id}",
                    kind="ontology_revision",
                    label=f"Ontology revision {revision.revision_number}",
                    href=f"/w/{workspace.slug}/data/ontology",
                    provenance="locally_observed",
                    status=revision.validation_status,
                    details={"revision_id": revision.id, "revision_number": revision.revision_number},
                )
            )
            snapshot = revision.snapshot_json or {}
            for entity in snapshot.get("entities") or []:
                mapping = entity.get("dataset_mapping") or {}
                version_id = mapping.get("dataset_version_id")
                dataset_id = mapping.get("dataset_id")
                if not dataset_id:
                    continue
                add_version_node(version_id)
                node_id = f"mapping:{revision.id}:{entity.get('id')}"
                add_node(
                    LineageNode(
                        id=node_id,
                        kind="entity_mapping",
                        label=f"{entity.get('name')} mapping (r{revision.revision_number})",
                        href=f"/w/{workspace.slug}/data/ontology",
                        provenance="locally_observed",
                        status=mapping.get("mapping_status"),
                        details={
                            "entity_slug": entity.get("slug"),
                            "ontology_revision_id": revision.id,
                            "dataset_version_id": version_id,
                        },
                    )
                )
                if version_id:
                    edges.append(
                        LineageEdge(
                            id=f"e-map-{revision.id}-{entity.get('id')}",
                            source=f"version:{version_id}",
                            target=node_id,
                            edge_type="semantic_mapping",
                            label="maps to",
                        )
                    )
                edges.append(
                    LineageEdge(
                        id=f"e-map-rev-{revision.id}-{entity.get('id')}",
                        source=node_id,
                        target=f"revision:{revision.id}",
                        edge_type="semantic_mapping",
                        label="published in",
                    )
                )
            for metric in snapshot.get("metrics") or []:
                metric_id = metric.get("id")
                metric_node = f"metric:{revision.id}:{metric_id}"
                add_node(
                    LineageNode(
                        id=metric_node,
                        kind="metric",
                        label=metric.get("name") or metric.get("slug") or "Metric",
                        href=f"/w/{workspace.slug}/intelligence",
                        provenance="locally_observed",
                        status=metric.get("definition_status"),
                        details={
                            "slug": metric.get("slug"),
                            "metric_id": metric_id,
                            "ontology_revision_id": revision.id,
                        },
                    )
                )
                entity_id = metric.get("entity_type_id")
                if entity_id:
                    edges.append(
                        LineageEdge(
                            id=f"e-metric-{revision.id}-{metric_id}",
                            source=f"mapping:{revision.id}:{entity_id}",
                            target=metric_node,
                            edge_type="analytical_consumption",
                            label="measures",
                        )
                    )
                edges.append(
                    LineageEdge(
                        id=f"e-metric-rev-{revision.id}-{metric_id}",
                        source=f"revision:{revision.id}",
                        target=metric_node,
                        edge_type="analytical_consumption",
                        label="published metric",
                    )
                )

        for view in views:
            metric_node = f"metric:{view.ontology_revision_id}:{view.metric_id}"
            if metric_node not in nodes:
                add_node(
                    LineageNode(
                        id=metric_node,
                        kind="metric",
                        label="Unavailable metric definition",
                        href=f"/w/{workspace.slug}/intelligence",
                        provenance="unavailable",
                        status="unavailable",
                        details={
                            "metric_id": view.metric_id,
                            "ontology_revision_id": view.ontology_revision_id,
                            "missing": True,
                        },
                    )
                )
            add_node(
                LineageNode(
                    id=f"view:{view.id}",
                    kind="analytical_view",
                    label=view.name,
                    href=f"/w/{workspace.slug}/intelligence",
                    provenance="locally_observed",
                    status=view.status,
                    details={
                        "metric_id": view.metric_id,
                        "ontology_revision_id": view.ontology_revision_id,
                    },
                )
            )
            edges.append(
                LineageEdge(
                    id=f"e-view-{view.id}",
                    source=metric_node,
                    target=f"view:{view.id}",
                    edge_type="analytical_consumption",
                    label="saved view",
                )
            )

        for segment in segments:
            mapping_node = f"mapping:{segment.ontology_revision_id}:{segment.entity_type_id}"
            if mapping_node not in nodes:
                add_node(
                    LineageNode(
                        id=mapping_node,
                        kind="entity_mapping",
                        label="Unavailable entity mapping",
                        href=f"/w/{workspace.slug}/customers",
                        provenance="unavailable",
                        status="unavailable",
                        details={
                            "entity_type_id": segment.entity_type_id,
                            "ontology_revision_id": segment.ontology_revision_id,
                            "missing": True,
                        },
                    )
                )
            add_node(
                LineageNode(
                    id=f"segment:{segment.id}",
                    kind="entity_segment",
                    label=segment.name,
                    href=f"/w/{workspace.slug}/customers",
                    provenance="locally_observed",
                    status=segment.status,
                    details={
                        "entity_type_id": segment.entity_type_id,
                        "ontology_revision_id": segment.ontology_revision_id,
                    },
                )
            )
            edges.append(
                LineageEdge(
                    id=f"e-seg-{segment.id}",
                    source=mapping_node,
                    target=f"segment:{segment.id}",
                    edge_type="analytical_consumption",
                    label="saved segment",
                )
            )

        valid_ids = set(nodes)
        edges = [edge for edge in edges if edge.source in valid_ids and edge.target in valid_ids]
        selected = asset_id if asset_id and asset_id in valid_ids else None
        if asset_id and asset_id not in valid_ids:
            for key in valid_ids:
                if key.endswith(f":{asset_id}") or key == asset_id:
                    selected = key
                    break
        upstream, downstream = [], []
        if selected:
            upstream = _walk(edges, selected, "up", MAX_LINEAGE_DEPTH)
            downstream = _walk(edges, selected, "down", MAX_LINEAGE_DEPTH)
        limitations = [
            "Lineage is limited to explicit application references in this workspace.",
            "Entity mappings are semantic, not physical transformation lineage.",
            "Impact inspection is not comprehensive enterprise analysis.",
            "Semantic nodes are qualified by ontology revision. Historical versions are not substituted with the current dataset version.",
        ]
        if truncated_refs:
            limitations.append("Some lineage nodes were omitted because the graph size limit was reached.")
        return LineageGraph(
            nodes=list(nodes.values()),
            edges=edges,
            selected_id=selected,
            upstream=upstream,
            downstream=downstream,
            truncated=len(nodes) >= MAX_LINEAGE_NODES or bool(truncated_refs),
            limitations=limitations,
        )

    def quality(self, workspace_id: str) -> QualityOverview:
        workspace = self._member(workspace_id)
        datasets = list(
            self.session.scalars(
                select(DatasetRecord).where(DatasetRecord.workspace_id == workspace.id, DatasetRecord.status == "active")
            )
        )
        with_profile = 0
        without_profile = 0
        for dataset in datasets:
            if not dataset.current_version_id:
                without_profile += 1
                continue
            profile = self.session.scalar(
                select(DataProfileRecord).where(DataProfileRecord.version_id == dataset.current_version_id)
            )
            if profile and profile.status not in {"unavailable", "missing_local_file"}:
                with_profile += 1
            else:
                without_profile += 1
        contracts = list(self.session.scalars(select(DataContractRecord).where(DataContractRecord.workspace_id == workspace.id)))
        latest_by_name: dict[tuple[str, str], DataContractRecord] = {}
        for row in contracts:
            key = (row.dataset_id, row.name)
            current = latest_by_name.get(key)
            if current is None or row.revision > current.revision:
                latest_by_name[key] = row
        rules: list[QualityRuleResult] = []
        validations_used = 0
        for contract in latest_by_name.values():
            dataset = self.session.get(DatasetRecord, contract.dataset_id)
            if dataset is None:
                continue
            validation = self.session.scalar(
                select(DataContractValidationRecord)
                .where(DataContractValidationRecord.contract_id == contract.id)
                .order_by(DataContractValidationRecord.evaluated_at.desc())
            )
            payload = validation.results_json if validation else None
            if validation:
                validations_used += 1
            results = (payload or {}).get("results") or []
            evaluated_count = (payload or {}).get("evaluated_record_count") or (payload or {}).get("evaluated_records")
            if not results:
                for rule in contract.rules_json or []:
                    rules.append(
                        QualityRuleResult(
                            contract_id=contract.id,
                            contract_name=contract.name,
                            dataset_id=dataset.id,
                            dataset_name=dataset.name,
                            dataset_slug=dataset.slug,
                            version_id=None,
                            rule_id=str(rule.get("id") or rule.get("kind")),
                            kind=str(rule.get("kind")),
                            column=rule.get("column"),
                            status="not_evaluated",
                            provenance="unavailable",
                            description=rule.get("description"),
                        )
                    )
                continue
            for item in results:
                rules.append(
                    QualityRuleResult(
                        contract_id=contract.id,
                        contract_name=contract.name,
                        dataset_id=dataset.id,
                        dataset_name=dataset.name,
                        dataset_slug=dataset.slug,
                        version_id=(payload or {}).get("version_id"),
                        rule_id=str(item.get("rule_id") or item.get("id") or item.get("kind")),
                        kind=str(item.get("kind")),
                        column=item.get("column"),
                        status=str(item.get("status") or "not_evaluated"),
                        violation_count=item.get("violation_count"),
                        evaluated_record_count=item.get("evaluated_records") if item.get("evaluated_records") is not None else evaluated_count,
                        evaluated_at=validation.evaluated_at if validation else None,
                        evaluation_scope=(payload or {}).get("scope") or "current_version",
                        provenance="locally_observed" if item.get("status") != "not_evaluated" else "unavailable",
                        source_reference=f"data_contract_validations:{validation.id}" if validation else None,
                        description=item.get("description") or item.get("message"),
                    )
                )
        mapping_observations = 0
        ontology = self.session.scalar(select(OntologyRecord).where(OntologyRecord.workspace_id == workspace.id))
        if ontology and ontology.current_revision_id:
            revision = self.session.get(OntologyRevisionRecord, ontology.current_revision_id)
            snapshot = (revision.snapshot_json or {}) if revision else {}
            mapping_observations = len(
                [
                    entity
                    for entity in snapshot.get("entities") or []
                    if (entity.get("dataset_mapping") or {}).get("mapping_status")
                    in {"invalid", "needs_review", "unavailable_for_validation"}
                ]
            )
        passed = len([item for item in rules if item.status == "pass"])
        failed = len([item for item in rules if item.status == "fail"])
        unevaluated = len([item for item in rules if item.status == "not_evaluated"])
        schema_changes = []
        for dataset in datasets:
            versions = list(
                self.session.scalars(
                    select(DatasetVersionRecord)
                    .where(DatasetVersionRecord.dataset_id == dataset.id)
                    .order_by(DatasetVersionRecord.version_number.asc())
                )
            )
            if len(versions) >= 2:
                schema_changes.append(
                    {
                        "dataset_id": dataset.id,
                        "dataset_name": dataset.name,
                        "from_version": versions[-2].version_number,
                        "to_version": versions[-1].version_number,
                        "href": f"/w/{workspace.slug}/data/hub/{dataset.id}",
                    }
                )
        return QualityOverview(
            datasets_total=len(datasets),
            datasets_with_profiles=with_profile,
            datasets_without_profiles=without_profile,
            contracts_defined=len(latest_by_name),
            latest_validations=validations_used,
            rules_evaluated=passed + failed,
            rules_passed=passed,
            rules_failed=failed,
            rules_not_evaluated=unevaluated,
            mapping_observations=mapping_observations,
            denominators={
                "datasets_with_profiles": "active datasets whose current version has an accessible profile",
                "rules_failed": "latest contract revision rules with status fail",
                "rules_not_evaluated": "rules on the latest contract revision that were not evaluated",
                "contracts_defined": "distinct contract names on active datasets",
            },
            rules=rules,
            quarantine=self._quarantine(workspace.id, workspace.slug, datasets),
            schema_changes=schema_changes,
            connected_sources=self._connected_sources(workspace.id, datasets),
            limitations=[
                "A failed structural rule does not by itself establish fraud, operational failure or commercial impact.",
                "A record that violates a contract is not necessarily a quarantined record.",
                INTERPRETATION if workspace.slug == "retailsur" else "Counts are derived from application state in this workspace.",
            ],
        )

    def upsert_freshness(self, workspace_id: str, payload: FreshnessPolicyWrite) -> FreshnessStatus:
        workspace = self._editor(workspace_id)
        dataset = self.datasets.repo.get_dataset(workspace.id, payload.dataset_id)
        if payload.warning_threshold_seconds > payload.expected_interval_seconds:
            raise InvalidOperationsRequest("Warning threshold cannot exceed the expected interval.")
        if payload.basis == "last_verified_source_update":
            raise InvalidOperationsRequest(
                "last_verified_source_update cannot be resolved without a verified live source."
            )
        existing = self.session.scalar(
            select(FreshnessPolicyRecord).where(
                FreshnessPolicyRecord.workspace_id == workspace.id,
                FreshnessPolicyRecord.dataset_id == dataset.id,
            )
        )
        now = utcnow()
        if existing is None:
            existing = FreshnessPolicyRecord(
                id=str(uuid4()),
                workspace_id=workspace.id,
                dataset_id=dataset.id,
                basis=payload.basis,
                expected_interval_seconds=payload.expected_interval_seconds,
                warning_threshold_seconds=payload.warning_threshold_seconds,
                enabled=payload.enabled,
                created_at=now,
                updated_at=now,
            )
            self.session.add(existing)
        else:
            existing.basis = payload.basis
            existing.expected_interval_seconds = payload.expected_interval_seconds
            existing.warning_threshold_seconds = payload.warning_threshold_seconds
            existing.enabled = payload.enabled
            existing.updated_at = now
        self.session.flush()
        return next(item for item in self.freshness(workspace.id) if item.dataset_id == dataset.id)

    def freshness(self, workspace_id: str) -> list[FreshnessStatus]:
        workspace = self._member(workspace_id)
        datasets = list(
            self.session.scalars(
                select(DatasetRecord).where(DatasetRecord.workspace_id == workspace.id, DatasetRecord.status == "active")
            )
        )
        policies = {
            row.dataset_id: row
            for row in self.session.scalars(
                select(FreshnessPolicyRecord).where(FreshnessPolicyRecord.workspace_id == workspace.id)
            )
        }
        now = utcnow()
        results: list[FreshnessStatus] = []
        for dataset in datasets:
            policy = policies.get(dataset.id)
            version = self.datasets.repo.get_version(workspace.id, dataset.id, dataset.current_version_id) if dataset.current_version_id else None
            if policy is None or not policy.enabled:
                results.append(
                    FreshnessStatus(
                        dataset_id=dataset.id,
                        dataset_name=dataset.name,
                        dataset_slug=dataset.slug,
                        policy_id=None if policy is None else policy.id,
                        state="no_policy",
                        evaluated_at=now,
                        provenance="locally_observed",
                        notes="No enabled freshness policy is configured. Historical datasets are not auto-classified as stale.",
                    )
                )
                continue
            observed = None
            provenance: str = "locally_observed"
            if version and version.storage_kind == "connection_asset":
                # Its version row dates from registration, which says nothing about the data.
                provenance = "unavailable"
                through = self._source_note(version).get("data_through")
                if policy.basis == "last_verified_source_update" and through:
                    provenance = ops_provenance(source_access(self.session, self.datasets.settings, version).provenance)
                    observed = datetime.fromisoformat(through)
            elif policy.basis in {"last_local_import", "last_dataset_version"}:
                if version and version.storage_kind == "local_file":
                    observed = version.created_at
                elif version and version.availability == "registered_not_connected":
                    provenance = "unavailable"
                elif version:
                    observed = version.created_at
            if observed is not None and observed.tzinfo is None:
                observed = observed.replace(tzinfo=timezone.utc)
            if observed is None:
                results.append(
                    FreshnessStatus(
                        dataset_id=dataset.id,
                        dataset_name=dataset.name,
                        dataset_slug=dataset.slug,
                        policy_id=policy.id,
                        state="unknown",
                        basis=policy.basis,
                        evaluated_at=now,
                        expected_interval_seconds=policy.expected_interval_seconds,
                        warning_threshold_seconds=policy.warning_threshold_seconds,
                        provenance="unavailable",  # type: ignore[arg-type]
                        notes="The configured timestamp cannot be resolved. Unconnected Azure datasets are not treated as fresh.",
                    )
                )
                continue
            age = int((now - observed).total_seconds())
            state = "fresh"
            if age > policy.expected_interval_seconds:
                state = "stale"
            elif age > policy.warning_threshold_seconds:
                state = "approaching"
            results.append(
                FreshnessStatus(
                    dataset_id=dataset.id,
                    dataset_name=dataset.name,
                    dataset_slug=dataset.slug,
                    policy_id=policy.id,
                    state=state,  # type: ignore[arg-type]
                    basis=policy.basis,
                    evaluated_at=now,
                    observed_at=observed,
                    age_seconds=age,
                    expected_interval_seconds=policy.expected_interval_seconds,
                    warning_threshold_seconds=policy.warning_threshold_seconds,
                    provenance=provenance,  # type: ignore[arg-type]
                    notes=f"Evaluated from {policy.basis} at request time. Not a background monitor.",
                )
            )
        return results

    def alerts(self, workspace_id: str) -> list[OperationalAlert]:
        workspace = self._member(workspace_id)
        acks = {
            row.alert_id: row
            for row in self.session.scalars(
                select(OperationalAlertAckRecord).where(OperationalAlertAckRecord.workspace_id == workspace.id)
            )
        }
        derived: list[OperationalAlert] = []
        quality = self.quality(workspace.id)
        failed_contracts = {item.contract_id: item for item in quality.rules if item.status == "fail"}
        for item in failed_contracts.values():
            derived.append(
                self._alert(
                    workspace.id,
                    category="contract_failed",
                    title=f"Structural contract failed: {item.contract_name}",
                    severity="error",
                    resource_kind="dataset",
                    resource_id=item.dataset_id,
                    resource_label=item.dataset_name,
                    evidence_reference=item.source_reference,
                    evaluated_at=item.evaluated_at,
                    provenance=item.provenance,
                    action=f"Inspect Data Hub contracts for {item.dataset_slug}.",
                )
            )
        datasets = list(
            self.session.scalars(
                select(DatasetRecord).where(DatasetRecord.workspace_id == workspace.id, DatasetRecord.status == "active")
            )
        )
        for dataset in datasets:
            version = self.datasets.repo.get_version(workspace.id, dataset.id, dataset.current_version_id) if dataset.current_version_id else None
            if version and version.availability == "missing_local_file":
                derived.append(
                    self._alert(
                        workspace.id,
                        category="missing_local_file",
                        title=f"Local file missing: {dataset.name}",
                        severity="error",
                        resource_kind="dataset",
                        resource_id=dataset.id,
                        resource_label=dataset.name,
                        evidence_reference=f"dataset_versions:{version.id}",
                        evaluated_at=version.created_at,
                        provenance="locally_observed",
                        action="Restore the local file or register a new version in Data Hub.",
                    )
                )
        for item in self.freshness(workspace.id):
            if item.state == "stale":
                derived.append(
                    self._alert(
                        workspace.id,
                        category="stale_dataset",
                        title=f"Dataset stale according to policy: {item.dataset_name}",
                        severity="warning",
                        resource_kind="dataset",
                        resource_id=item.dataset_id,
                        resource_label=item.dataset_name,
                        evidence_reference=item.policy_id,
                        evaluated_at=item.evaluated_at,
                        provenance=item.provenance,
                        action="Review the freshness policy and the timestamp it used.",
                    )
                )
        ontology = self.session.scalar(select(OntologyRecord).where(OntologyRecord.workspace_id == workspace.id))
        published_status: dict[str, str] = {}
        if ontology and ontology.current_revision_id:
            revision = self.session.get(OntologyRevisionRecord, ontology.current_revision_id)
            snapshot = (revision.snapshot_json or {}) if revision else {}
            for entity in snapshot.get("entities") or []:
                mapping = entity.get("dataset_mapping") or {}
                entity_id = str(entity.get("id") or "")
                status = mapping.get("mapping_status")
                if entity_id:
                    published_status[entity_id] = str(status or "")
                if status in {"needs_review", "invalid", "unavailable_for_validation"}:
                    derived.append(
                        self._alert(
                            workspace.id,
                            category="mapping_review",
                            title=f"Published mapping requires review: {entity.get('name') or entity_id}",
                            severity="warning",
                            resource_kind="entity_mapping",
                            resource_id=entity_id,
                            resource_label=entity.get("name"),
                            evidence_reference=f"ontology_revisions:{ontology.current_revision_id}:entity:{entity_id}",
                            evaluated_at=revision.published_at if revision else None,
                            provenance="locally_observed",
                            action="Open Ontology and inspect the published mapping status.",
                        )
                    )
        draft_mappings = list(
            self.session.scalars(
                select(EntityDatasetMappingRecord).where(EntityDatasetMappingRecord.workspace_id == workspace.id)
            )
        )
        for mapping in draft_mappings:
            if mapping.mapping_status not in {"needs_review", "invalid", "draft", "unavailable_for_validation"}:
                continue
            if published_status.get(mapping.entity_type_id) == mapping.mapping_status and mapping.mapping_status != "draft":
                continue
            entity = self.session.get(EntityTypeRecord, mapping.entity_type_id)
            derived.append(
                self._alert(
                    workspace.id,
                    category="mapping_draft",
                    title=f"Draft mapping observation: {entity.name if entity else mapping.entity_type_id}",
                    severity="info",
                    resource_kind="entity_mapping_draft",
                    resource_id=mapping.id,
                    resource_label=entity.name if entity else mapping.entity_type_id,
                    evidence_reference=f"ontology_entity_dataset_mappings:{mapping.id}",
                    evaluated_at=mapping.updated_at,
                    provenance="locally_observed",
                    action="Draft mapping edits are not published evidence. Publish a revision before treating them as current.",
                )
            )
        for run in self._runs(workspace.id):
            if run.status == "failed":
                pipeline = self.session.get(PipelineDefinitionRecord, run.pipeline_id)
                derived.append(
                    self._alert(
                        workspace.id,
                        category="pipeline_failed",
                        title=f"Pipeline run failed: {pipeline.name if pipeline else run.pipeline_id}",
                        severity="error",
                        resource_kind="pipeline_run",
                        resource_id=run.id,
                        resource_label=pipeline.name if pipeline else run.run_key,
                        evidence_reference=run.source_reference,
                        evaluated_at=run.completed_at or run.started_at,
                        provenance=run.provenance_kind,  # type: ignore[arg-type]
                        action="Inspect the run evidence. Execution is not retried from this application.",
                    )
                )
        out = []
        for alert in derived:
            ack = acks.get(alert.id)
            if ack:
                alert.acknowledged = True
                alert.acknowledged_at = ack.acknowledged_at
                alert.acknowledged_by = ack.acknowledged_by
            out.append(alert)
        return out

    def acknowledge_alert(self, workspace_id: str, alert_id: str, note: str | None = None) -> OperationalAlert:
        workspace = self._editor(workspace_id)
        current = next((item for item in self.alerts(workspace.id) if item.id == alert_id), None)
        if current is None:
            raise AlertNotFound("Operational alert not found for this workspace.")
        existing = self.session.scalar(
            select(OperationalAlertAckRecord).where(
                OperationalAlertAckRecord.workspace_id == workspace.id,
                OperationalAlertAckRecord.alert_id == alert_id,
            )
        )
        if existing is None:
            self.session.add(
                OperationalAlertAckRecord(
                    id=str(uuid4()),
                    workspace_id=workspace.id,
                    alert_id=alert_id,
                    acknowledged_by=self.workspaces.identity.id,
                    acknowledged_at=utcnow(),
                    note=note,
                )
            )
            self.session.flush()
        return next(item for item in self.alerts(workspace.id) if item.id == alert_id)

    def providers(self, workspace_id: str) -> list[ProviderHealthItem]:
        workspace = self._member(workspace_id)
        detail = self.workspaces.get(workspace.id)
        azure_items = self.azure.get_provider_health(workspace.id)
        foundry = detail.agent_provider
        return [
            ProviderHealthItem(
                id="local.dataset_storage",
                title="Local dataset storage",
                implementation_status="implemented",
                configuration_status="configured",
                connectivity="verified" if self.datasets.settings.data_storage_path.exists() else "unverified",
                provenance="locally_observed",
                notes="Bounded local files under CORTEX_DATA_STORAGE_PATH.",
            ),
            ProviderHealthItem(
                id="local.application_persistence",
                title="Application persistence",
                implementation_status="implemented",
                configuration_status="configured",
                connectivity="verified",
                provenance="locally_observed",
                notes="Application state database. Not the enterprise lakehouse.",
            ),
            ProviderHealthItem(
                id="local.analytical_execution",
                title="Local analytical execution",
                implementation_status="implemented",
                configuration_status="configured",
                connectivity="verified",
                provenance="locally_observed",
                notes="Published metric execution over accessible local datasets.",
            ),
            ProviderHealthItem(
                id="local.data_validation",
                title="Local data validation",
                implementation_status="implemented",
                configuration_status="configured",
                connectivity="verified",
                provenance="locally_observed",
                notes="Structural contracts from the Data Hub. No second validation engine.",
            ),
            ProviderHealthItem(
                id="azure.data_lake.reference",
                title="Azure Data Lake reference",
                implementation_status="adapter",
                configuration_status="reference_only" if detail.data_provider.kind == "historical_evidence" else detail.data_provider.kind,
                connectivity="unverified",
                provenance="historical_documented" if detail.data_provider.kind == "historical_evidence" else "unavailable",
                notes="ADLS adapter is implemented. Live reads stay disabled until an operator binding and CORTEX_LIVE_INTEGRATIONS=1.",
            ),
            ProviderHealthItem(
                id="azure.databricks.reference",
                title="Azure Databricks reference",
                implementation_status="adapter",
                configuration_status="reference_only",
                connectivity="unverified",
                provenance="historical_documented" if workspace.slug == "retailsur" else "unavailable",
                notes="Databricks SQL and Unity Catalog adapters are implemented. Warehouses are never started automatically.",
            ),
            *self._connection_health(workspace.id),
            *azure_items,
            ProviderHealthItem(
                id="foundry.agent",
                title="Microsoft Foundry",
                implementation_status="adapter",
                configuration_status=foundry.kind,
                connectivity="unverified",
                provenance="unavailable",
                notes=foundry.notes,
            ),
        ]

    def _connection_health(self, workspace_id: str) -> list[ProviderHealthItem]:
        integrations = self._integrations()
        items: list[ProviderHealthItem] = []
        for connection in integrations.list_connections(workspace_id):
            if connection.provider_type not in {"azure_data_factory", "synthetic", "databricks_sql", "adls_gen2", "unity_catalog", "delta_gold"}:
                continue
            provenance = "synthetic_demonstration" if connection.labelled_synthetic else "unavailable"
            if connection.status == "operational" and not connection.labelled_synthetic:
                provenance = "verified_live"
            items.append(
                ProviderHealthItem(
                    id=f"connection.{connection.id}",
                    title=connection.name,
                    implementation_status="implemented",
                    configuration_status="enabled" if connection.enabled else "disabled",
                    connectivity=connection.status,
                    last_observed=connection.last_verified_at,
                    provenance=provenance,  # type: ignore[arg-type]
                    notes=(
                        "Synthetic fixture."
                        if connection.labelled_synthetic
                        else "Application-governed connection. Azure remains the execution owner."
                    ),
                )
            )
        return items

    def context(self, workspace_id: str) -> OperationsContext:
        workspace = self._member(workspace_id)
        pipelines = self.list_pipelines(workspace.id)
        quality = self.quality(workspace.id)
        alerts = [item for item in self.alerts(workspace.id) if item.active]
        freshness = self.freshness(workspace.id)
        observations = list(
            self.session.scalars(
                select(OperationalObservationRecord)
                .where(
                    OperationalObservationRecord.workspace_id == workspace.id,
                    OperationalObservationRecord.category != PIPELINE_RUN,
                )
                .order_by(OperationalObservationRecord.created_at.desc())
                .limit(12)
            )
        )
        providers = self.providers(workspace.id)
        lineage = self.lineage(workspace.id)
        return OperationsContext(
            workspace_id=workspace.id,
            pipelines=[
                {
                    "id": item.id,
                    "name": item.name,
                    "provenance": item.provenance.provenance,
                    "latest_run_status": item.latest_run_status,
                    "provider_availability": item.provider_availability,
                }
                for item in pipelines
            ],
            recent_observations=[
                {
                    "id": item.id,
                    "title": item.title,
                    "category": item.category,
                    "provenance": item.provenance_kind,
                    "value": item.value_json,
                    "evidence_reference": item.evidence_reference,
                }
                for item in observations
            ],
            latest_quality=[
                {
                    "contract_id": item.contract_id,
                    "dataset_slug": item.dataset_slug,
                    "status": item.status,
                    "rule_id": item.rule_id,
                    "provenance": item.provenance,
                }
                for item in quality.rules[:40]
            ],
            failed_contracts=[
                {"contract_id": item.contract_id, "dataset_slug": item.dataset_slug, "rule_id": item.rule_id}
                for item in quality.rules
                if item.status == "fail"
            ],
            freshness_limitations=[
                f"{item.dataset_slug}: {item.state}" + (f" ({item.notes})" if item.state in {"unknown", "no_policy"} else "")
                for item in freshness
                if item.state in {"stale", "unknown", "approaching"}
            ],
            provider_availability=[
                {"id": item.id, "connectivity": item.connectivity, "provenance": item.provenance}
                for item in providers
            ],
            lineage_references=[
                {"id": node.id, "kind": node.kind, "label": node.label}
                for node in lineage.nodes
                if node.kind in {"dataset_version", "metric", "pipeline"}
            ][:30],
            active_alerts=[
                {
                    "id": item.id,
                    "title": item.title,
                    "severity": item.severity,
                    "provenance": item.provenance,
                    "acknowledged": item.acknowledged,
                }
                for item in alerts
            ],
            evidence_provenance=sorted({item.provenance.provenance for item in pipelines} | {row.provenance_kind for row in observations}),
            limitations=[
                "Operational context is assembled on request. Continuous monitoring is not implemented.",
                "Source descriptions and operational messages are untrusted author or system text.",
            ],
            agent_status=load_settings().agent_status,
        )

    def observations(self, workspace_id: str) -> list[OperationalObservationRecord]:
        workspace = self._member(workspace_id)
        return list(
            self.session.scalars(
                select(OperationalObservationRecord)
                .where(
                    OperationalObservationRecord.workspace_id == workspace.id,
                    OperationalObservationRecord.category != PIPELINE_RUN,
                )
                .order_by(OperationalObservationRecord.title.asc())
            )
        )

    def _quarantine(self, workspace_id: str, slug: str, datasets: list[DatasetRecord]) -> list[QuarantineEvidence]:
        items: list[QuarantineEvidence] = []
        if slug == "retailsur":
            items.append(
                QuarantineEvidence(
                    kind="historical_summary",
                    title="RetailSur quarantine_ventas",
                    record_count=QUARANTINED_LINES,
                    accessible=False,
                    provenance="historical_documented",
                    source_reference=README_SOURCE,
                    notes=(
                        f"Documented historical quarantine count is {QUARANTINED_LINES:,}. "
                        "Individual rejected records are unavailable because no quarantine dataset is connected."
                    ),
                )
            )
        quality = next((item for item in datasets if item.slug == "quality-issues"), None)
        if quality:
            items.append(
                QuarantineEvidence(
                    kind="contract_violations",
                    title="Horizon quality-issues structural violations",
                    record_count=None,
                    accessible=True,
                    provenance="locally_observed",
                    dataset_id=quality.id,
                    hub_href=f"/w/{slug}/data/hub/{quality.id}",
                    notes=(
                        "Rows that fail the structural contract are still in the source fixture. "
                        "They are not quarantined records. Inspect them in Data Hub; they are not copied here."
                    ),
                )
            )
        return items

    def _pipeline_summary(self, row: PipelineDefinitionRecord) -> PipelineSummary:
        runs = self._runs(row.workspace_id, row.id)
        latest = runs[0] if runs else None
        availability = "local"
        if row.provider_kind in {"azure_databricks", "azure_data_factory", "external_reference"}:
            availability = "unverified_reference"
        if row.provenance_kind == "synthetic_demonstration":
            availability = "synthetic"
        return PipelineSummary(
            id=row.id,
            workspace_id=row.workspace_id,
            name=row.name,
            description=row.description,
            provider_kind=row.provider_kind,
            category=row.category,
            external_reference=row.external_reference,
            provenance=EvidenceRef(
                provenance=row.provenance_kind,  # type: ignore[arg-type]
                source=(row.provenance_json or {}).get("source"),
                notes=(row.provenance_json or {}).get("notes"),
                details=row.provenance_json or {},
            ),
            status=row.status,
            latest_run_status=latest.status if latest else None,
            latest_run_id=latest.id if latest else None,
            latest_run_completed_at=latest.completed_at if latest else None,
            provider_availability=availability,
            source_assets=[AssetRef.model_validate(item) for item in (row.source_assets_json or [])],
            output_assets=[AssetRef.model_validate(item) for item in (row.output_assets_json or [])],
        )

    def _run_summary(self, row: PipelineRunRecord, pipeline_name: str | None = None) -> PipelineRunSummary:
        pipeline = self.session.get(PipelineDefinitionRecord, row.pipeline_id)
        return PipelineRunSummary(
            id=row.id,
            workspace_id=row.workspace_id,
            pipeline_id=row.pipeline_id,
            pipeline_name=pipeline_name or (pipeline.name if pipeline else row.pipeline_id),
            run_key=row.run_key,
            status=row.status,  # type: ignore[arg-type]
            started_at=row.started_at,
            completed_at=row.completed_at,
            duration_ms=row.duration_ms,
            provenance=EvidenceRef(
                provenance=row.provenance_kind,  # type: ignore[arg-type]
                source=row.source_reference,
                notes=(row.provenance_json or {}).get("notes"),
                details=row.provenance_json or {},
            ),
            source_reference=row.source_reference,
        )

    def _runs(self, workspace_id: str, pipeline_id: str | None = None) -> list[PipelineRunRecord]:
        stmt = select(PipelineRunRecord).where(PipelineRunRecord.workspace_id == workspace_id)
        if pipeline_id:
            stmt = stmt.where(PipelineRunRecord.pipeline_id == pipeline_id)
        return list(self.session.scalars(stmt.order_by(PipelineRunRecord.created_at.desc())))

    def _pipeline(self, workspace_id: str, pipeline_id: str) -> PipelineDefinitionRecord:
        row = self.session.get(PipelineDefinitionRecord, pipeline_id)
        if row is None or row.workspace_id != workspace_id:
            raise PipelineNotFound("Pipeline not found in this workspace.")
        return row

    def _alert(
        self,
        workspace_id: str,
        *,
        category: str,
        title: str,
        severity: str,
        resource_kind: str,
        resource_id: str | None,
        resource_label: str | None,
        evidence_reference: str | None,
        evaluated_at: datetime | None,
        provenance: str,
        action: str,
    ) -> OperationalAlert:
        identity = sha1(
            f"{workspace_id}:{category}:{resource_kind}:{resource_id or ''}:{evidence_reference or ''}".encode()
        ).hexdigest()[:24]
        return OperationalAlert(
            id=identity,
            title=title,
            severity=severity,  # type: ignore[arg-type]
            category=category,
            resource_kind=resource_kind,
            resource_id=resource_id,
            resource_label=resource_label,
            evidence_reference=evidence_reference,
            evaluated_at=evaluated_at,
            provenance=provenance,  # type: ignore[arg-type]
            recommended_action=action,
        )

    def _member(self, workspace_id: str):
        return self.workspaces.get(workspace_id)

    def _editor(self, workspace_id: str):
        workspace = self.workspaces.get(workspace_id)
        if ROLE_RANK.get(workspace.role or "viewer", 0) < ROLE_RANK["editor"]:
            raise WorkspaceForbidden("Viewers cannot change operational configuration.")
        if workspace.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot be modified until restored.")
        return workspace

    def _reject_secrets(self, payload: dict[str, Any]) -> None:
        blob = str(payload).lower()
        if "http://" in blob or "https://" in blob or "sig=" in blob:
            raise InvalidOperationsRequest("Operational metadata must not include URLs or signed tokens.")
        if any(token in blob for token in SECRET_KEYS):
            raise InvalidOperationsRequest("Operational metadata must not include credentials.")


def _source_provenance(source: DataSourceRecord) -> str:
    if source.provider_kind == "synthetic_fixture":
        return "synthetic_demonstration"
    if source.provider_kind == "external_reference":
        config = source.configuration_json or {}
        documented = config.get("historical_source") or config.get("documented_reference")
        if documented:
            return "historical_documented"
        return "unavailable"
    return "locally_observed"


def _walk(edges: list[LineageEdge], start: str, direction: str, depth: int) -> list[str]:
    found: list[str] = []
    frontier = [start]
    seen = {start}
    for _ in range(depth):
        nxt = []
        for node in frontier:
            for edge in edges:
                other = None
                if direction == "up" and edge.target == node:
                    other = edge.source
                elif direction == "down" and edge.source == node:
                    other = edge.target
                if other and other not in seen:
                    seen.add(other)
                    found.append(other)
                    nxt.append(other)
        frontier = nxt
        if not frontier:
            break
    return found
