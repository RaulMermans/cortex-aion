"""Authoritative evidence resolution. Client-supplied metric values are ignored."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from json import dumps
from typing import Any, Optional

from sqlalchemy import select

from app.db.models import (
    DataContractRecord,
    DataContractValidationRecord,
    DataProfileRecord,
    DatasetRecord,
    DatasetVersionRecord,
    OperationalObservationRecord,
    utcnow,
)
from app.entities.schemas import RelatedQueryRequest
from app.intelligence.schemas import AnalyticalQuery, AnalyticalResult
from app.investigations.errors import EvidenceResolutionError
from app.investigations.schemas import EvidenceAttachRequest
from app.operations.service import PIPELINE_RUN, ops_provenance

MAX_SNAPSHOT_CHARS = 32_000
MAX_SERIES = 100
MAX_COLUMNS = 24
MAX_PROPERTIES = 8


@dataclass
class ResolvedEvidence:
    kind: str
    title: str
    source_reference: Optional[str]
    provenance: str
    observed_at: Optional[datetime]
    evaluated_at: Optional[datetime]
    ontology_revision_id: Optional[str]
    dataset_version_id: Optional[str]
    snapshot: dict[str, Any]
    limitations: list[str] = field(default_factory=list)
    user_provided: bool = False
    source_available: bool = True
    href: Optional[str] = None
    content_hash: str = ""

    def __post_init__(self) -> None:
        self.snapshot = bound_snapshot(self.snapshot)
        payload = dumps(self.snapshot, sort_keys=True, default=str)
        self.content_hash = sha256(payload.encode()).hexdigest()


def mark_truncated(payload: dict[str, Any], *, original_count: int, capture_limit: int, field: str) -> None:
    payload["truncated"] = True
    payload["original_count"] = original_count
    payload["capture_limit"] = capture_limit
    payload["truncated_field"] = field
    payload["sample_vs_complete"] = "sampled"
    payload["truncation_explanation"] = (
        f"This snapshot includes at most {capture_limit} {field} item(s). "
        f"{original_count} were available. It is a sample, not the complete result."
    )


def bound_list(items: list[Any], limit: int, *, latest: bool = False) -> tuple[list[Any], bool]:
    """Ranked lists keep their beginning; a series over time keeps its most recent points."""
    if len(items) <= limit:
        return items, False
    return items[-limit:] if latest else items[:limit], True


def bound_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    trimmed = dict(payload)
    for key, limit in (("series", MAX_SERIES), ("columns", MAX_COLUMNS), ("properties", MAX_PROPERTIES), ("results", 12), ("identities", 5)):
        value = trimmed.get(key)
        if isinstance(value, list) and len(value) > limit:
            original = int(trimmed.get("original_count") or len(value))
            trimmed[key] = value[:limit]
            mark_truncated(trimmed, original_count=original, capture_limit=limit, field=key)
    encoded = dumps(trimmed, default=str)
    if len(encoded) <= MAX_SNAPSHOT_CHARS:
        return trimmed
    if not trimmed.get("truncated"):
        mark_truncated(trimmed, original_count=1, capture_limit=1, field="snapshot")
    compact = {
        "summary": trimmed.get("summary") or trimmed.get("title") or "Bounded evidence snapshot",
        "truncated": True,
        "original_count": trimmed.get("original_count"),
        "capture_limit": MAX_SNAPSHOT_CHARS,
        "sample_vs_complete": "sampled",
        "truncation_explanation": (
            f"Evidence snapshot exceeded {MAX_SNAPSHOT_CHARS} characters and was reduced. "
            "This is a sample, not exhaustive evidence."
        ),
        "keys": sorted(payload.keys())[:20],
    }
    return compact


def _result_provenance(result: AnalyticalResult) -> str:
    """A read that failed is evidence of unavailability, not of the source it could not reach."""
    if result.execution_mode in {"unavailable", "blocked", "definition_only"}:
        return "unavailable"
    return ops_provenance(result.provenance.provenance_kind)


def _result_source(result: AnalyticalResult) -> dict[str, Any]:
    """What identifies the exact data behind the value, so later reads can be told apart from it."""
    source = result.provenance
    return {
        "currency": result.currency,
        "execution_mode": result.execution_mode,
        "source_resource": source.source_resource,
        "source_version": source.source_version,
        "data_from": source.data_from,
        "data_through": source.data_through,
    }


class EvidenceResolver:
    def __init__(self, service: Any) -> None:
        self.service = service
        self.session = service.session
        self.intelligence = service.intelligence
        self.entities = service.entities
        self.datasets = service.datasets
        self.operations = service.operations

    def resolve(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        kind = payload.kind
        if kind in {"manual_note", "documented_source"}:
            return self._manual(payload)
        if kind in {"analytical_metric", "analytical_grouped", "analytical_timeseries"}:
            return self._analytical(workspace_id, payload)
        if kind == "analytical_view":
            return self._view(workspace_id, payload)
        if kind == "entity_type":
            return self._entity_type(workspace_id, payload)
        if kind == "entity_record":
            return self._entity_record(workspace_id, payload)
        if kind == "related_records":
            return self._related(workspace_id, payload)
        if kind == "contextual_metric":
            return self._contextual(workspace_id, payload)
        if kind == "dataset":
            return self._dataset(workspace_id, payload)
        if kind == "dataset_version":
            return self._version(workspace_id, payload)
        if kind == "schema_observation":
            return self._schema(workspace_id, payload)
        if kind == "profile_summary":
            return self._profile(workspace_id, payload)
        if kind in {"contract_result", "quality_result"}:
            return self._contract(workspace_id, payload)
        if kind == "pipeline_run":
            return self._run(workspace_id, payload)
        if kind == "operational_observation":
            return self._observation(workspace_id, payload)
        if kind == "freshness":
            return self._freshness(workspace_id, payload)
        if kind == "operational_alert":
            return self._alert(workspace_id, payload)
        if kind == "lineage_dependency":
            return self._lineage(workspace_id, payload)
        raise EvidenceResolutionError(f"Unsupported evidence kind: {kind}")

    def _manual(self, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        note = (payload.note or "").strip()
        if not note:
            raise EvidenceResolutionError("Manual evidence requires a user-authored note.")
        title = payload.title or ("Documented source note" if payload.kind == "documented_source" else "User-provided note")
        return ResolvedEvidence(
            kind=payload.kind,
            title=title,
            source_reference=payload.source_reference,
            provenance="unavailable",
            observed_at=None,
            evaluated_at=None,
            ontology_revision_id=None,
            dataset_version_id=None,
            snapshot={
                "user_provided": True,
                "note": note,
                "source_reference": payload.source_reference,
                "not_verified_application_observation": True,
            },
            limitations=[
                "This is user-provided text. It is not a verified application observation.",
                *(payload.limitations or []),
            ],
            user_provided=True,
            source_available=False,
        )

    def _analytical(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        query = payload.query
        if query is None:
            raise EvidenceResolutionError("Analytical evidence requires a query the server can execute.")
        result = self.intelligence.query(workspace_id, query)
        series_payload, series_truncated = bound_list(
            [point.model_dump(mode="json") for point in result.series], MAX_SERIES, latest=bool(query.time_granularity)
        )
        kind = payload.kind
        if result.series and query.time_granularity:
            kind = "analytical_timeseries"
        elif result.series:
            kind = "analytical_grouped"
        else:
            kind = "analytical_metric"
        limitations = list(result.warnings)
        if result.message:
            limitations.append(result.message)
        if result.provenance.workspace_kind == "synthetic":
            limitations.append("This calculation used synthetic demonstration data. It is not an enterprise business result.")
        limitations.extend(payload.limitations or [])
        return ResolvedEvidence(
            kind=kind,
            title=payload.title or result.metric_name or "Metric result",
            source_reference=f"intelligence:{result.metric_id}",
            provenance=_result_provenance(result),
            observed_at=result.provenance.observed_at,
            evaluated_at=result.computed_at,
            ontology_revision_id=result.ontology_revision_id,
            dataset_version_id=result.dataset_version_id,
            snapshot={
                "metric_id": result.metric_id,
                "metric_name": result.metric_name,
                "status": result.status,
                "value": result.value,
                "unit": result.unit,
                **_result_source(result),
                "series": series_payload,
                **(
                    {
                        "truncated": True,
                        "original_count": len(result.series),
                        "capture_limit": MAX_SERIES,
                        "truncated_field": "series",
                        "sample_vs_complete": "sampled",
                        "truncation_explanation": (
                            f"{MAX_SERIES} of {len(result.series)} points were captured, the most recent ones for a series over time. "
                            "This sample is not the complete analytical result."
                        ),
                    }
                    if series_truncated
                    else {}
                ),
                "filters": result.applied_filters,
                "group_by": query.group_by_property_ids,
                "time_granularity": query.time_granularity,
                "matching_row_count": result.matching_row_count,
                "evaluated_row_count": result.evaluated_row_count,
                "dataset_id": result.dataset_id,
                "content_hash": result.content_hash,
                "query": query.model_dump(mode="json"),
            },
            limitations=limitations,
            source_available=result.status not in {"missing_dataset", "provider_unavailable", "unpublished"},
            href=f"/intelligence",
        )

    def _view(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        view_id = payload.resource_id
        if not view_id:
            raise EvidenceResolutionError("Analytical view evidence requires resource_id.")
        view = self.intelligence.get_view(workspace_id, view_id)
        query_payload = dict(view.query or {})
        query_payload["metric_id"] = view.metric_id
        query_payload["ontology_revision_id"] = view.ontology_revision_id
        allowed = {key: query_payload[key] for key in query_payload if key in AnalyticalQuery.model_fields}
        query = AnalyticalQuery.model_validate(allowed)
        title = view.name
        revision = view.ontology_revision_id
        metric_id = view.metric_id
        result = self.intelligence.query(workspace_id, query)
        series_payload, series_truncated = bound_list(
            [point.model_dump(mode="json") for point in result.series], MAX_SERIES, latest=bool(query.time_granularity)
        )
        snapshot: dict[str, Any] = {
            "view_id": view_id,
            "metric_id": metric_id,
            "status": result.status,
            "value": result.value,
            **_result_source(result),
            "series": series_payload,
            "query": query.model_dump(mode="json"),
        }
        if series_truncated:
            mark_truncated(snapshot, original_count=len(result.series), capture_limit=MAX_SERIES, field="series")
        return ResolvedEvidence(
            kind="analytical_view",
            title=payload.title or title,
            source_reference=f"analytical_views:{view_id}",
            provenance=_result_provenance(result),
            observed_at=result.provenance.observed_at,
            evaluated_at=result.computed_at,
            ontology_revision_id=revision or result.ontology_revision_id,
            dataset_version_id=result.dataset_version_id,
            snapshot=snapshot,
            limitations=[*result.warnings, *([result.message] if result.message else []), *(payload.limitations or [])],
            href="/intelligence",
        )

    def _entity_type(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        catalog = self.entities.list_entities(workspace_id, payload.ontology_revision_id)
        entity_id = payload.entity_type_id or payload.resource_id
        if not entity_id:
            raise EvidenceResolutionError("Entity evidence requires entity_type_id.")
        match = next((item for item in catalog.get("entities") or [] if item.id == entity_id or item.slug == entity_id), None)
        if match is None:
            raise EvidenceResolutionError("Entity type is not available in this workspace.")
        return ResolvedEvidence(
            kind="entity_type",
            title=payload.title or match.name,
            source_reference=f"entities:{match.id}",
            provenance=ops_provenance(match.provenance.provenance_kind),
            observed_at=None,
            evaluated_at=None,
            ontology_revision_id=match.ontology_revision_id,
            dataset_version_id=match.provenance.dataset_version_id,
            snapshot={
                "entity_type_id": match.id,
                "slug": match.slug,
                "name": match.name,
                "readiness": match.readiness,
                "record_count": match.record_count,
            },
            limitations=list(match.warnings) + (payload.limitations or []),
            source_available=match.readiness == "available",
            href=f"/customers/{match.slug}",
        )

    def _entity_record(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        entity_id = payload.entity_type_id or payload.resource_id
        identity = payload.record_identity
        if not entity_id or not identity:
            raise EvidenceResolutionError("Record evidence requires entity_type_id and record_identity.")
        detail = self.entities.get_record(workspace_id, entity_id, identity, payload.ontology_revision_id)
        property_payload, properties_truncated = bound_list(
            [
                {"slug": item.slug, "name": item.name, "formatted": item.formatted, "semantic_type": item.semantic_type}
                for item in detail.record.properties
            ],
            MAX_PROPERTIES,
        )
        snapshot = {
            "entity_type_id": detail.entity.id,
            "entity_slug": detail.entity.slug,
            "record_identity": detail.record.record_identity,
            "display_label": detail.record.display_label,
            "properties": property_payload,
        }
        if properties_truncated:
            mark_truncated(
                snapshot,
                original_count=len(detail.record.properties),
                capture_limit=MAX_PROPERTIES,
                field="properties",
            )
        return ResolvedEvidence(
            kind="entity_record",
            title=payload.title or detail.record.display_label or identity,
            source_reference=f"entities:{detail.entity.id}:{identity}",
            provenance=ops_provenance(detail.record.provenance.provenance_kind),
            observed_at=None,
            evaluated_at=None,
            ontology_revision_id=detail.record.ontology_revision_id,
            dataset_version_id=detail.record.dataset_version_id,
            snapshot=snapshot,
            limitations=list(detail.limitations) + (payload.limitations or []),
            href=f"/customers/{detail.entity.slug}/records/{identity}",
        )

    def _related(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        if not payload.entity_type_id or not payload.record_identity or not payload.relationship_id:
            raise EvidenceResolutionError("Related-record evidence requires entity, identity and relationship_id.")
        related = self.entities.query_related(
            workspace_id,
            payload.entity_type_id,
            payload.record_identity,
            RelatedQueryRequest(
                relationship_id=payload.relationship_id,
                ontology_revision_id=payload.ontology_revision_id,
                direction=payload.relationship_direction,
                page=1,
                page_size=5,
            ),
        )
        identities = [item.record_identity for item in related.records]
        original = related.total if related.total is not None else len(identities)
        snapshot = {
            "relationship_id": related.relationship.relationship_id,
            "name": related.relationship.name,
            "related_count": related.total,
            "status": related.relationship.status,
            "direction": related.relationship.direction,
            "ontology_revision_id": payload.ontology_revision_id or related.relationship.provenance.ontology_revision_id,
            "identities": identities,
        }
        if original > len(identities):
            mark_truncated(snapshot, original_count=original, capture_limit=5, field="identities")
        return ResolvedEvidence(
            kind="related_records",
            title=payload.title or related.relationship.name,
            source_reference=f"relationships:{payload.relationship_id}",
            provenance=ops_provenance(related.relationship.provenance.provenance_kind),
            observed_at=None,
            evaluated_at=None,
            ontology_revision_id=payload.ontology_revision_id or related.relationship.provenance.ontology_revision_id,
            dataset_version_id=related.relationship.provenance.dataset_version_id,
            snapshot=snapshot,
            limitations=list(related.warnings) + (payload.limitations or []),
            source_available=related.total is not None,
        )

    def _contextual(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        if not payload.entity_type_id or not payload.record_identity:
            raise EvidenceResolutionError("Contextual metric evidence requires a record identity.")
        detail = self.entities.get_record(workspace_id, payload.entity_type_id, payload.record_identity, payload.ontology_revision_id)
        metric_id = (payload.resource_id or "").strip()
        if not metric_id:
            raise EvidenceResolutionError("Contextual metric evidence requires an explicit metric identity.")
        by_id = [item for item in detail.contextual_metrics if item.metric_id == metric_id]
        by_slug = [item for item in detail.contextual_metrics if item.slug == metric_id]
        by_name = [item for item in detail.contextual_metrics if item.name == metric_id]
        if len(by_id) > 1 or len(by_slug) > 1 or len(by_name) > 1:
            raise EvidenceResolutionError("The requested contextual metric identity is ambiguous.")
        if len(by_id) == 1:
            match = by_id[0]
        elif len(by_slug) == 1:
            match = by_slug[0]
        elif len(by_name) == 1:
            match = by_name[0]
        else:
            raise EvidenceResolutionError("The requested contextual metric is not available for this record.")
        result = match.result
        return ResolvedEvidence(
            kind="contextual_metric",
            title=payload.title or match.name,
            source_reference=f"contextual_metric:{match.metric_id}",
            provenance=ops_provenance(result.provenance.provenance_kind if result else "unavailable"),
            observed_at=None,
            evaluated_at=result.computed_at if result else None,
            ontology_revision_id=result.ontology_revision_id if result else detail.record.ontology_revision_id,
            dataset_version_id=result.dataset_version_id if result else detail.record.dataset_version_id,
            snapshot={
                "metric_id": match.metric_id,
                "metric_name": match.name,
                "value": result.value if result else None,
                "status": result.status if result else "unavailable",
                "record_identity": payload.record_identity,
            },
            limitations=list(detail.limitations) + (payload.limitations or []),
        )

    def _dataset(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        dataset_id = payload.dataset_id or payload.resource_id
        if not dataset_id:
            raise EvidenceResolutionError("Dataset evidence requires dataset_id.")
        dataset = self.datasets.get_dataset(workspace_id, dataset_id)
        version = None
        if dataset.current_version_id:
            version = self.datasets.repo.get_version(workspace_id, dataset.id, dataset.current_version_id)
        return ResolvedEvidence(
            kind="dataset",
            title=payload.title or dataset.name,
            source_reference=f"datasets:{dataset.id}",
            provenance=ops_provenance(dataset.provenance_kind),
            observed_at=version.created_at if version else None,
            evaluated_at=None,
            ontology_revision_id=None,
            dataset_version_id=dataset.current_version_id,
            snapshot={
                "dataset_id": dataset.id,
                "slug": dataset.slug,
                "name": dataset.name,
                "status": dataset.status,
                "availability": version.availability if version else "unknown",
                "row_count": version.row_count if version else None,
            },
            limitations=payload.limitations or [],
            source_available=bool(version and version.availability == "available"),
            href=f"/data/hub/{dataset.id}",
        )

    def _version(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        dataset_id = payload.dataset_id
        version_id = payload.version_id or payload.resource_id
        if not dataset_id or not version_id:
            version = self.session.get(DatasetVersionRecord, version_id) if version_id else None
            if version is None or version.workspace_id != workspace_id:
                raise EvidenceResolutionError("Dataset version evidence requires a workspace version.")
            dataset_id = version.dataset_id
        versions = self.datasets.list_versions(workspace_id, dataset_id)
        match = next((item for item in versions if item.id == version_id), None)
        if match is None:
            raise EvidenceResolutionError("Dataset version is not available in this workspace.")
        dataset = self.session.get(DatasetRecord, dataset_id)
        return ResolvedEvidence(
            kind="dataset_version",
            title=payload.title or f"{dataset.name if dataset else 'Dataset'} v{match.version_number}",
            source_reference=f"dataset_versions:{match.id}",
            provenance=ops_provenance(match.provenance.kind),
            observed_at=match.created_at,
            evaluated_at=None,
            ontology_revision_id=None,
            dataset_version_id=match.id,
            snapshot={
                "dataset_id": dataset_id,
                "version_id": match.id,
                "version_number": match.version_number,
                "row_count": match.row_count,
                "content_hash": match.content_hash,
                "availability": match.availability,
            },
            limitations=payload.limitations or [],
            source_available=match.availability == "available",
            href=f"/data/hub/{dataset_id}",
        )

    def _schema(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        dataset_id = payload.dataset_id or payload.resource_id
        if not dataset_id:
            raise EvidenceResolutionError("Schema evidence requires dataset_id.")
        schema = self.datasets.schema(workspace_id, dataset_id, payload.version_id)
        columns, columns_truncated = bound_list(
            [item.model_dump(mode="json") if hasattr(item, "model_dump") else item for item in schema.columns],
            MAX_COLUMNS,
        )
        snapshot = {"dataset_id": schema.dataset_id, "version_id": schema.version_id, "columns": columns, "notes": schema.notes}
        if columns_truncated:
            mark_truncated(snapshot, original_count=len(schema.columns), capture_limit=MAX_COLUMNS, field="columns")
        return ResolvedEvidence(
            kind="schema_observation",
            title=payload.title or "Schema observation",
            source_reference=f"dataset_versions:{schema.version_id}",
            provenance="locally_observed" if schema.columns else "unavailable",
            observed_at=None,
            evaluated_at=utcnow(),
            ontology_revision_id=None,
            dataset_version_id=schema.version_id,
            snapshot=snapshot,
            limitations=payload.limitations or [],
            href=f"/data/hub/{schema.dataset_id}",
        )

    def _profile(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        dataset_id = payload.dataset_id or payload.resource_id
        if not dataset_id:
            raise EvidenceResolutionError("Profile evidence requires dataset_id.")
        profile = self.datasets.profile(workspace_id, dataset_id, payload.version_id)
        version_id = profile.get("version_id")
        stored = self.session.get(DataProfileRecord, profile.get("id")) if profile.get("id") else None
        if stored is None and version_id:
            stored = self.session.scalar(select(DataProfileRecord).where(DataProfileRecord.version_id == version_id))
        summary = {
            "row_count": profile.get("row_count"),
            "column_count": profile.get("column_count"),
            "missing_value_count": profile.get("missing_value_count"),
            "duplicate_row_count": profile.get("duplicate_row_count"),
            "status": profile.get("status"),
            "version_id": version_id,
        }
        return ResolvedEvidence(
            kind="profile_summary",
            title=payload.title or "Profile summary",
            source_reference=f"data_profiles:{profile.get('id') or version_id}",
            provenance="locally_observed" if profile.get("status") not in {None, "unavailable", "missing_local_file"} else "unavailable",
            observed_at=stored.computed_at if stored else None,
            evaluated_at=stored.computed_at if stored else utcnow(),
            ontology_revision_id=None,
            dataset_version_id=version_id,
            snapshot=summary,
            limitations=payload.limitations or [],
            href=f"/data/hub/{dataset_id}",
        )

    def _contract(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        dataset_id = payload.dataset_id
        contract_id = payload.contract_id or payload.resource_id
        if not dataset_id or not contract_id:
            contract = self.session.get(DataContractRecord, contract_id) if contract_id else None
            if contract is None or contract.workspace_id != workspace_id:
                raise EvidenceResolutionError("Contract evidence requires a workspace contract.")
            dataset_id = contract.dataset_id
            contract_id = contract.id
        contracts = self.datasets.list_contracts(workspace_id, dataset_id)
        match = next((item for item in contracts if item.id == contract_id), None)
        if match is None:
            raise EvidenceResolutionError("Contract is not available in this workspace.")
        validation = match.latest_validation or {}
        all_results = validation.get("results") or []
        results, results_truncated = bound_list(all_results, 12)
        version_id = validation.get("version_id")
        evaluated_at = None
        stored = self.session.scalar(
            select(DataContractValidationRecord)
            .where(DataContractValidationRecord.contract_id == match.id)
            .order_by(DataContractValidationRecord.evaluated_at.desc())
        )
        if stored:
            evaluated_at = stored.evaluated_at
            version_id = stored.version_id
        failed = [item for item in all_results if item.get("status") == "fail"]
        snapshot = {
            "contract_id": match.id,
            "contract_name": match.name,
            "revision": match.revision,
            "failed_count": len(failed),
            "result_count": len(all_results),
            "results": results,
        }
        if results_truncated:
            mark_truncated(snapshot, original_count=len(all_results), capture_limit=12, field="results")
        return ResolvedEvidence(
            kind="contract_result",
            title=payload.title or match.name,
            source_reference=f"data_contracts:{match.id}",
            provenance="locally_observed" if all_results else "unavailable",
            observed_at=None,
            evaluated_at=evaluated_at,
            ontology_revision_id=None,
            dataset_version_id=version_id,
            snapshot=snapshot,
            limitations=payload.limitations or [],
            href=f"/data/hub/{dataset_id}",
        )

    def _run(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        run_id = payload.run_id or payload.resource_id
        if not run_id:
            raise EvidenceResolutionError("Pipeline run evidence requires run_id.")
        run = self.operations.get_run(workspace_id, run_id)
        return ResolvedEvidence(
            kind="pipeline_run",
            title=payload.title or f"Pipeline run {run.run_key}",
            source_reference=run.source_reference or f"pipeline_runs:{run.id}",
            provenance=run.provenance.provenance,
            observed_at=run.started_at,
            evaluated_at=run.completed_at,
            ontology_revision_id=None,
            dataset_version_id=None,
            snapshot={
                "run_id": run.id,
                "pipeline_id": run.pipeline_id,
                "status": run.status,
                "input_stats": run.input_stats,
                "output_stats": run.output_stats,
                "quality": run.quality_observations[:8],
                "started_at": run.started_at.isoformat() if run.started_at else None,
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            },
            limitations=list(run.limitations) + (payload.limitations or []),
            href=f"/data/pipelines",
        )

    def _observation(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        observation_id = payload.observation_id or payload.resource_id
        if not observation_id:
            raise EvidenceResolutionError("Observation evidence requires observation_id.")
        row = self.session.get(OperationalObservationRecord, observation_id)
        if row is None or row.workspace_id != workspace_id:
            raise EvidenceResolutionError("Observation is not available in this workspace.")
        return ResolvedEvidence(
            kind="operational_observation",
            title=payload.title or row.title,
            source_reference=row.evidence_reference,
            provenance=row.provenance_kind,
            observed_at=row.observed_at,
            evaluated_at=None,
            ontology_revision_id=None,
            dataset_version_id=None,
            snapshot={
                "observation_id": row.id,
                "category": row.category,
                "title": row.title,
                "description": row.description,
                "value": row.value_json,
            },
            limitations=payload.limitations or [],
            href="/data/pipelines" if row.category == PIPELINE_RUN else "/data/quality",
        )

    def _freshness(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        dataset_id = payload.dataset_id or payload.resource_id
        items = self.operations.freshness(workspace_id)
        match = next((item for item in items if item.dataset_id == dataset_id or item.dataset_slug == dataset_id), None)
        if match is None:
            raise EvidenceResolutionError("No freshness evaluation exists for that dataset.")
        return ResolvedEvidence(
            kind="freshness",
            title=payload.title or f"Freshness: {match.dataset_name}",
            source_reference=match.policy_id,
            provenance=match.provenance,
            observed_at=match.observed_at,
            evaluated_at=match.evaluated_at,
            ontology_revision_id=None,
            dataset_version_id=None,
            snapshot=match.model_dump(mode="json"),
            limitations=payload.limitations or [match.notes] if match.notes else payload.limitations or [],
            href="/data/quality",
        )

    def _alert(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        alert_id = payload.alert_id or payload.resource_id
        alerts = self.operations.alerts(workspace_id)
        match = next((item for item in alerts if item.id == alert_id), None)
        if match is None:
            raise EvidenceResolutionError("Alert is not available in this workspace.")
        return ResolvedEvidence(
            kind="operational_alert",
            title=payload.title or match.title,
            source_reference=match.evidence_reference,
            provenance=match.provenance,
            observed_at=match.evaluated_at,
            evaluated_at=match.evaluated_at,
            ontology_revision_id=None,
            dataset_version_id=None,
            snapshot=match.model_dump(mode="json"),
            limitations=payload.limitations
            or ["An alert is a derived observation. Acknowledgement does not clear the condition."],
            href="/data/quality",
        )

    def _lineage(self, workspace_id: str, payload: EvidenceAttachRequest) -> ResolvedEvidence:
        asset_id = payload.asset_id or payload.resource_id
        graph = self.operations.lineage(workspace_id, asset_id)
        selected = next((item for item in graph.nodes if item.id == graph.selected_id), None)
        return ResolvedEvidence(
            kind="lineage_dependency",
            title=payload.title or (selected.label if selected else "Lineage"),
            source_reference=graph.selected_id,
            provenance=selected.provenance if selected else "unavailable",
            observed_at=None,
            evaluated_at=utcnow(),
            ontology_revision_id=None,
            dataset_version_id=None,
            snapshot={
                "selected_id": graph.selected_id,
                "upstream": graph.upstream[:20],
                "downstream": graph.downstream[:20],
                "truncated": graph.truncated,
                "node_count": len(graph.nodes),
            },
            limitations=list(graph.limitations) + (payload.limitations or []),
            href="/data/quality",
        )
