from __future__ import annotations

import json
from typing import Any, Optional
from uuid import uuid4

from app.agent.citations import assign_evidence_ids
from app.agent.errors import InvalidAgentRequest, ToolExecutionError, ToolLimitError, UnknownToolError
from app.agent.schemas import EvidenceReference, ToolDefinition, ToolResult
from app.datasets.errors import VersionNotFound
from app.db.models import utcnow
from app.entities.schemas import ObjectSearchRequest, RelatedQueryRequest
from app.intelligence.schemas import AnalyticalQuery
from app.investigations.service import captured_values
from app.workspaces.errors import WorkspaceError

TOOL_CATALOG: tuple[ToolDefinition, ...] = (
    ToolDefinition(
        name="get_workspace_overview",
        description="Workspace identity, provider readiness and published overview indicators.",
        required_capability="overview",
        input_schema={"type": "object", "properties": {}},
        output_schema={"type": "object", "properties": {"workspace": {}, "kpis": {}}},
    ),
    ToolDefinition(
        name="get_semantic_context",
        description="Published ontology revision, entity types, metrics and relationships.",
        required_capability="data.ontology",
        input_schema={"type": "object", "properties": {"ontology_revision_id": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"status": {}, "revision": {}}},
    ),
    ToolDefinition(
        name="list_business_metrics",
        description="Published metric definitions with execution readiness.",
        required_capability="intelligence",
        input_schema={"type": "object", "properties": {"ontology_revision_id": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"metrics": {}}},
    ),
    ToolDefinition(
        name="query_metric",
        description="Execute a published semantic metric. Does not invent values.",
        required_capability="intelligence",
        input_schema={
            "type": "object",
            "required": ["metric_id"],
            "properties": {
                "metric_id": {"type": "string"},
                "ontology_revision_id": {"type": "string"},
                "group_by_property_ids": {"type": "array", "items": {"type": "string"}},
                "filters": {"type": "array"},
            },
        },
        output_schema={"type": "object", "properties": {"status": {}, "value": {}, "series": {}}},
    ),
    ToolDefinition(
        name="search_entities",
        description="Search published entity records by identity or display text.",
        required_capability="customers",
        input_schema={"type": "object", "required": ["query"], "properties": {"query": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"hits": {}}},
    ),
    ToolDefinition(
        name="get_entity_record",
        description="Fetch one published entity record by type and identity.",
        required_capability="customers",
        input_schema={
            "type": "object",
            "required": ["entity_type_id", "record_identity"],
            "properties": {
                "entity_type_id": {"type": "string"},
                "record_identity": {"type": "string"},
                "ontology_revision_id": {"type": "string"},
            },
        },
        output_schema={"type": "object", "properties": {"record": {}}},
    ),
    ToolDefinition(
        name="get_related_records",
        description="Navigate one published relationship from a record.",
        required_capability="customers",
        input_schema={
            "type": "object",
            "required": ["entity_type_id", "record_identity", "relationship_id"],
            "properties": {
                "entity_type_id": {"type": "string"},
                "record_identity": {"type": "string"},
                "relationship_id": {"type": "string"},
                "ontology_revision_id": {"type": "string"},
                "direction": {"type": "string"},
            },
        },
        output_schema={"type": "object", "properties": {"records": {}, "total": {}}},
    ),
    ToolDefinition(
        name="inspect_dataset",
        description="Inspect a workspace dataset version without returning raw rows.",
        required_capability="data.hub",
        input_schema={
            "type": "object",
            "required": ["dataset_id"],
            "properties": {"dataset_id": {"type": "string"}, "version_id": {"type": "string"}},
        },
        output_schema={"type": "object", "properties": {"dataset": {}}},
    ),
    ToolDefinition(
        name="get_data_quality",
        description="Aggregated quality, contract and freshness observations.",
        required_capability="data.quality",
        input_schema={"type": "object", "properties": {}},
        output_schema={"type": "object", "properties": {"quality": {}}},
    ),
    ToolDefinition(
        name="get_data_operations_overview",
        description="Pipeline catalog counts, recent run evidence and provider health.",
        required_capability="data.pipelines",
        input_schema={"type": "object", "properties": {}},
        output_schema={"type": "object", "properties": {"overview": {}}},
    ),
    ToolDefinition(
        name="get_investigation_context",
        description="Bounded investigation context for a case the caller can access.",
        required_capability="investigations",
        input_schema={
            "type": "object",
            "required": ["investigation_id"],
            "properties": {"investigation_id": {"type": "string"}},
        },
        output_schema={"type": "object", "properties": {"context": {}}},
    ),
    ToolDefinition(
        name="list_investigation_evidence",
        description="Bounded list of captured investigation evidence references.",
        required_capability="investigations",
        input_schema={
            "type": "object",
            "required": ["investigation_id"],
            "properties": {"investigation_id": {"type": "string"}},
        },
        output_schema={"type": "object", "properties": {"evidence": {}}},
    ),
)

_BY_NAME = {item.name: item for item in TOOL_CATALOG}
MAX_TOOL_ITEMS = 24


def catalog() -> list[ToolDefinition]:
    return list(TOOL_CATALOG)


class ToolDispatcher:
    def __init__(self, service: Any) -> None:
        self.service = service

    def execute(self, workspace_id: str, tool_name: str, arguments: Optional[dict[str, Any]] = None) -> ToolResult:
        definition = _BY_NAME.get(tool_name)
        if definition is None:
            raise UnknownToolError(f"Unknown tool: {tool_name}")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise InvalidAgentRequest("Tool arguments must be an object.")
        encoded = json.dumps(arguments, default=str)
        if len(encoded.encode("utf-8")) > definition.max_input_bytes:
            raise ToolLimitError(f"Tool {tool_name} arguments exceed the input size limit.")
        if arguments.get("workspace_id") and arguments["workspace_id"] != workspace_id:
            raise InvalidAgentRequest("Tool arguments cannot select another workspace.")
        if "actor_identity" in arguments or "owner_identity" in arguments:
            raise InvalidAgentRequest("Tool arguments cannot select an identity.")
        self.service.require_module(workspace_id, definition.required_capability)
        handler = getattr(self, f"_tool_{tool_name}", None)
        if handler is None:
            raise UnknownToolError(f"Unknown tool: {tool_name}")
        try:
            result = handler(workspace_id, arguments)
        except WorkspaceError:
            raise
        except Exception as exc:
            raise ToolExecutionError(f"Tool {tool_name} failed: {type(exc).__name__}") from exc
        return self._bounded_result(result, definition)

    def _ok(
        self,
        name: str,
        data: dict[str, Any],
        *,
        evidence: list[EvidenceReference] | None = None,
        provenance: str | None = None,
        limitations: list[str] | None = None,
        truncated: bool = False,
        status: str = "ok",
    ) -> ToolResult:
        execution_id = str(uuid4())
        return ToolResult(
            tool_name=name,
            execution_id=execution_id,
            status=status,  # type: ignore[arg-type]
            data=data,
            evidence_references=assign_evidence_ids(evidence or [], execution_id),
            provenance=provenance,
            limitations=limitations or [],
            truncated=truncated,
            computed_at=utcnow(),
        )

    def _bounded_result(self, result: ToolResult, definition: ToolDefinition) -> ToolResult:
        item_keys = [key for key, value in result.data.items() if isinstance(value, list)]
        for key in item_keys:
            values = result.data[key]
            if len(values) > definition.max_output_items:
                result.data[key] = values[: definition.max_output_items]
                result.truncated = True
        limit = getattr(self.service.settings, "agent_max_tool_result_bytes", 12_288)
        encoded = json.dumps(result.model_dump(mode="json"), default=str)
        if len(encoded.encode("utf-8")) <= limit:
            return result
        result.data = {"truncated": True, "keys": list(result.data)[:8]}
        result.evidence_references = result.evidence_references[:4]
        result.truncated = True
        result.limitations = [*result.limitations, "Tool result exceeded the configured size limit."]
        encoded = json.dumps(result.model_dump(mode="json"), default=str)
        if len(encoded.encode("utf-8")) > limit:
            result.evidence_references = []
            result.data = {"truncated": True}
            encoded = json.dumps(result.model_dump(mode="json"), default=str)
        if len(encoded.encode("utf-8")) > limit:
            result.limitations = ["Tool result exceeded the configured size limit."]
        return result

    def failed(self, name: str, code: str, detail: str, *, status: str = "failed") -> ToolResult:
        return ToolResult(
            tool_name=name,
            execution_id=str(uuid4()),
            status=status,  # type: ignore[arg-type]
            data={},
            evidence_references=[],
            limitations=[detail],
            computed_at=utcnow(),
            error_code=code,
            error_detail=detail,
        )

    def _tool_get_workspace_overview(self, workspace_id: str, _arguments: dict[str, Any]) -> ToolResult:
        detail = self.service.workspaces.get(workspace_id)
        overview = self.service.intelligence.overview(workspace_id, for_agent=True)
        kpis = [
            {
                "metric_id": item.metric_id,
                "name": item.metric_name,
                "status": item.status,
                "value": item.value,
                "unit": item.unit,
                "execution_mode": item.execution_mode,
                **({"source_version": item.provenance.source_version} if item.provenance.source_version else {}),
                **({"message": item.message} if item.message else {}),
            }
            for item in overview.kpis[:8]
        ]
        connections = [
            {
                "name": item.name,
                "provider": item.provider_type,
                "synthetic": item.labelled_synthetic,
                "agent_access": item.agent_access,
                "capabilities": {entry.capability: entry.state for entry in item.readiness},
            }
            for item in self.service.integrations.list_connections(workspace_id)[:8]
        ]
        live = {}
        from app.workspaces.models import RETAILSUR_ID
        if (
            # Once Gold metrics are published they are among the KPIs, so the raw block would only repeat the read.
            detail.id == RETAILSUR_ID and detail.role == "owner"
            and self.service.intelligence.live_gold_state(workspace_id) != "published"
            and detail.status != "archived"
            and self.service.intelligence.settings.retailsur_live_enabled
        ):
            live["live_gold"] = self.service.intelligence.live_retailsur(workspace_id)
        return self._ok(
            "get_workspace_overview",
            {
                **live,
                "workspace_id": detail.id,
                "name": detail.name,
                "industry": detail.industry,
                "data_provider": detail.data_provider.kind,
                "agent_provider": detail.agent_provider.kind,
                "ontology_status": overview.ontology_status,
                "kpis": kpis,
                "connections": connections,
                "readiness": overview.readiness,
            },
            evidence=[
                EvidenceReference(
                    kind="workspace_overview",
                    resource_id=detail.id,
                    title=detail.name,
                    provenance=detail.data_provider.kind,
                )
            ],
            limitations=list(overview.readiness),
            truncated=len(overview.kpis) > 8,
        )

    def _tool_get_semantic_context(self, workspace_id: str, arguments: dict[str, Any]) -> ToolResult:
        context = self.service.ontology.context(workspace_id, arguments.get("ontology_revision_id"))
        entities = [
            {"id": item.get("id"), "slug": item.get("slug"), "name": item.get("name")}
            for item in (context.entities or [])[:MAX_TOOL_ITEMS]
        ]
        metrics = [
            {
                "id": item.get("id"),
                "slug": item.get("slug"),
                "name": item.get("name"),
                "definition_status": item.get("definition_status"),
            }
            for item in (context.metrics or [])[:MAX_TOOL_ITEMS]
        ]
        relationships = [
            {"id": item.get("id"), "name": item.get("name"), "cardinality": item.get("cardinality")}
            for item in (context.relationships or [])[:MAX_TOOL_ITEMS]
        ]
        truncated = (
            len(context.entities) > MAX_TOOL_ITEMS
            or len(context.metrics) > MAX_TOOL_ITEMS
            or len(context.relationships) > MAX_TOOL_ITEMS
        )
        return self._ok(
            "get_semantic_context",
            {
                "status": context.status,
                "ontology_revision_id": context.ontology_revision_id,
                "published_revision": context.published_revision,
                "entities": entities,
                "metrics": metrics,
                "relationships": relationships,
                "data_availability": context.data_availability,
            },
            evidence=[
                EvidenceReference(
                    kind="ontology_revision",
                    resource_id=context.ontology_revision_id,
                    ontology_revision_id=context.ontology_revision_id,
                    title="Published semantic context",
                )
            ]
            if context.ontology_revision_id
            else [],
            limitations=list(context.limitations),
            truncated=truncated,
            status="unavailable" if context.status != "published" else "ok",
        )

    def _tool_list_business_metrics(self, workspace_id: str, arguments: dict[str, Any]) -> ToolResult:
        metrics = self.service.intelligence.list_metrics(workspace_id, arguments.get("ontology_revision_id"))
        payload = [
            {
                "id": item.id,
                "name": item.name,
                "slug": item.slug,
                "status": item.status,
                "execution_mode": item.execution_mode,
                "unit": item.unit,
                "definition_status": item.definition_status,
                "group_by": {prop.slug: prop.id for prop in item.compatible_dimensions[:4]},
                "ontology_revision_id": item.ontology_revision_id,
                "availability_reason": item.availability_reason,
            }
            for item in metrics[:MAX_TOOL_ITEMS]
        ]
        revision = metrics[0].ontology_revision_id if metrics else None
        return self._ok(
            "list_business_metrics",
            {"metrics": payload, "total": len(metrics)},
            evidence=[
                EvidenceReference(
                    kind="metric_catalog",
                    ontology_revision_id=revision,
                    title="Published metrics",
                )
            ],
            truncated=len(metrics) > MAX_TOOL_ITEMS,
        )

    def _tool_query_metric(self, workspace_id: str, arguments: dict[str, Any]) -> ToolResult:
        metric_id = arguments.get("metric_id")
        if not metric_id:
            raise InvalidAgentRequest("query_metric requires metric_id.")
        allowed = {key: arguments[key] for key in arguments if key in AnalyticalQuery.model_fields}
        query = AnalyticalQuery.model_validate(allowed)
        result = self.service.intelligence.query(workspace_id, query, for_agent=True)
        series = [point.model_dump(mode="json") for point in result.series[:20]]
        truncated = len(result.series) > 20
        others = []
        if result.execution_mode == "definition_only":
            usable = [item for item in self.service.intelligence.list_metrics(workspace_id, query.ontology_revision_id) if item.executable]
            if usable:
                others = ["Metrics that can be calculated: " + "; ".join(f"{item.name} ({item.id})" for item in usable[:10]) + "."]
        return self._ok(
            "query_metric",
            {
                "metric_id": result.metric_id,
                "metric_name": result.metric_name,
                "description": result.description,
                "status": result.status,
                "execution_mode": result.execution_mode,
                "reason_code": result.reason_code,
                "value": result.value,
                "unit": result.unit,
                "currency": result.currency,
                "series": series,
                "ontology_revision_id": result.ontology_revision_id,
                "dataset_version_id": result.dataset_version_id,
                "matching_row_count": result.matching_row_count,
                "source": {
                    "resource": result.provenance.source_resource,
                    "version": result.provenance.source_version,
                    "observed_at": result.provenance.observed_at.isoformat() if result.provenance.observed_at else None,
                    "data_from": result.provenance.data_from,
                    "data_through": result.provenance.data_through,
                },
            },
            evidence=[
                EvidenceReference(
                    kind="analytical_metric",
                    resource_id=result.metric_id,
                    title=result.metric_name,
                    ontology_revision_id=result.ontology_revision_id,
                    dataset_version_id=result.dataset_version_id,
                    source_reference=result.evidence_reference,
                    provenance=result.provenance.provenance_kind,
                )
            ],
            provenance=result.provenance.provenance_kind,
            limitations=[*result.warnings, *([result.message] if result.message else []), *others],
            truncated=truncated or result.truncated,
            status="unavailable" if result.execution_mode in {"unavailable", "blocked", "definition_only"} else "ok",
        )

    def _tool_search_entities(self, workspace_id: str, arguments: dict[str, Any]) -> ToolResult:
        query = arguments.get("query")
        if not query:
            raise InvalidAgentRequest("search_entities requires query.")
        result = self.service.entities.search_objects(
            workspace_id,
            ObjectSearchRequest(query=str(query), ontology_revision_id=arguments.get("ontology_revision_id")),
        )
        hits = [item.model_dump(mode="json") for item in result.hits[:MAX_TOOL_ITEMS]]
        return self._ok(
            "search_entities",
            {"hits": hits, "truncated": result.truncated or len(result.hits) > MAX_TOOL_ITEMS},
            evidence=[EvidenceReference(kind="entity_search", title="Object search")],
            truncated=result.truncated or len(result.hits) > MAX_TOOL_ITEMS,
            limitations=list(result.warnings),
        )

    def _tool_get_entity_record(self, workspace_id: str, arguments: dict[str, Any]) -> ToolResult:
        entity_id = arguments.get("entity_type_id")
        identity = arguments.get("record_identity")
        if not entity_id or not identity:
            raise InvalidAgentRequest("get_entity_record requires entity_type_id and record_identity.")
        detail = self.service.entities.get_record(
            workspace_id, entity_id, identity, arguments.get("ontology_revision_id")
        )
        properties = [
            {"slug": item.slug, "name": item.name, "formatted": item.formatted, "semantic_type": item.semantic_type}
            for item in detail.record.properties[:8]
        ]
        return self._ok(
            "get_entity_record",
            {
                "entity_type_id": detail.entity.id,
                "entity_slug": detail.entity.slug,
                "record_identity": detail.record.record_identity,
                "display_label": detail.record.display_label,
                "ontology_revision_id": detail.record.ontology_revision_id,
                "properties": properties,
            },
            evidence=[
                EvidenceReference(
                    kind="entity_record",
                    resource_id=detail.record.record_identity,
                    title=detail.record.display_label,
                    ontology_revision_id=detail.record.ontology_revision_id,
                    dataset_version_id=detail.record.dataset_version_id,
                    provenance=detail.record.provenance.provenance_kind,
                )
            ],
            limitations=list(detail.limitations),
            truncated=len(detail.record.properties) > 8,
        )

    def _tool_get_related_records(self, workspace_id: str, arguments: dict[str, Any]) -> ToolResult:
        entity_id = arguments.get("entity_type_id")
        identity = arguments.get("record_identity")
        relationship_id = arguments.get("relationship_id")
        if not entity_id or not identity or not relationship_id:
            raise InvalidAgentRequest("get_related_records requires entity, identity and relationship_id.")
        related = self.service.entities.query_related(
            workspace_id,
            entity_id,
            identity,
            RelatedQueryRequest(
                relationship_id=relationship_id,
                ontology_revision_id=arguments.get("ontology_revision_id"),
                direction=arguments.get("direction"),
                page=1,
                page_size=8,
            ),
        )
        records = [
            {"record_identity": item.record_identity, "display_label": item.display_label} for item in related.records
        ]
        original = related.total if related.total is not None else len(records)
        return self._ok(
            "get_related_records",
            {
                "relationship_id": related.relationship.relationship_id,
                "name": related.relationship.name,
                "direction": related.relationship.direction,
                "status": related.relationship.status,
                "total": related.total,
                "records": records,
                "ontology_revision_id": related.relationship.provenance.ontology_revision_id,
            },
            evidence=[
                EvidenceReference(
                    kind="related_records",
                    resource_id=related.relationship.relationship_id,
                    title=related.relationship.name,
                    ontology_revision_id=related.relationship.provenance.ontology_revision_id,
                    dataset_version_id=related.relationship.provenance.dataset_version_id,
                    provenance=related.relationship.provenance.provenance_kind,
                )
            ],
            limitations=list(related.warnings),
            truncated=original > len(records),
        )

    def _tool_inspect_dataset(self, workspace_id: str, arguments: dict[str, Any]) -> ToolResult:
        dataset_id = arguments.get("dataset_id")
        if not dataset_id:
            raise InvalidAgentRequest("inspect_dataset requires dataset_id.")
        dataset = self.service.datasets.get_dataset(workspace_id, dataset_id)
        requested = arguments.get("version_id")
        if requested:
            try:
                version_row = self.service.datasets.repo.get_version(workspace_id, dataset.id, requested)
            except VersionNotFound:
                return self.failed(
                    "inspect_dataset",
                    "dataset_version_not_found",
                    "The requested dataset version is missing or unauthorized. The current version was not substituted.",
                    status="rejected",
                )
            version = next(
                (item for item in self.service.datasets.list_versions(workspace_id, dataset.id) if item.id == version_row.id),
                None,
            )
        else:
            version_id = dataset.current_version_id
            version = None
            if version_id:
                versions = self.service.datasets.list_versions(workspace_id, dataset.id)
                version = next((item for item in versions if item.id == version_id), None)
        return self._ok(
            "inspect_dataset",
            {
                "dataset_id": dataset.id,
                "name": dataset.name,
                "slug": dataset.slug,
                "status": dataset.status,
                "availability": dataset.availability,
                "provenance_kind": dataset.provenance_kind,
                "current_version_id": dataset.current_version_id,
                "version": {
                    "id": version.id,
                    "version_number": version.version_number,
                    "row_count": version.row_count,
                    "availability": version.availability,
                    "content_hash": version.content_hash,
                }
                if version
                else None,
            },
            evidence=[
                EvidenceReference(
                    kind="dataset",
                    resource_id=dataset.id,
                    title=dataset.name,
                    dataset_version_id=version.id if version else dataset.current_version_id,
                    provenance=dataset.provenance_kind,
                )
            ],
            limitations=list(dataset.warnings),
        )

    def _tool_get_data_quality(self, workspace_id: str, _arguments: dict[str, Any]) -> ToolResult:
        quality = self.service.operations.quality(workspace_id)
        rules = [item.model_dump(mode="json") for item in quality.rules[:MAX_TOOL_ITEMS]]
        return self._ok(
            "get_data_quality",
            {
                "datasets_total": quality.datasets_total,
                "rules_failed": quality.rules_failed,
                "rules_passed": quality.rules_passed,
                "rules_evaluated": quality.rules_evaluated,
                "rules": rules,
                "limitations": quality.limitations,
            },
            evidence=[EvidenceReference(kind="quality_overview", title="Data quality")],
            limitations=list(quality.limitations),
            truncated=len(quality.rules) > MAX_TOOL_ITEMS,
        )

    def _tool_get_data_operations_overview(self, workspace_id: str, _arguments: dict[str, Any]) -> ToolResult:
        overview = self.service.operations.overview(workspace_id, for_agent=True)
        return self._ok(
            "get_data_operations_overview",
            overview.model_dump(mode="json"),
            evidence=[EvidenceReference(kind="operations_overview", title="Data operations")],
            limitations=list(overview.provenance_notes),
            provenance="unavailable" if not overview.azure_live else "verified_live",
        )

    def _tool_get_investigation_context(self, workspace_id: str, arguments: dict[str, Any]) -> ToolResult:
        investigation_id = arguments.get("investigation_id")
        if not investigation_id:
            raise InvalidAgentRequest("get_investigation_context requires investigation_id.")
        context = self.service.investigations.context(workspace_id, investigation_id)
        payload = context.model_dump(mode="json")
        return self._ok(
            "get_investigation_context",
            payload,
            evidence=[
                EvidenceReference(
                    kind="investigation",
                    resource_id=context.investigation_id,
                    title=context.investigation_reference,
                )
            ],
            limitations=list(context.limitations)[:12],
            truncated=context.evidence_truncated,
        )

    def _tool_list_investigation_evidence(self, workspace_id: str, arguments: dict[str, Any]) -> ToolResult:
        investigation_id = arguments.get("investigation_id")
        if not investigation_id:
            raise InvalidAgentRequest("list_investigation_evidence requires investigation_id.")
        items = self.service.investigations.list_evidence(workspace_id, investigation_id)
        bounded = items[:12]
        values = captured_values(bounded)
        payload = [
            {
                "id": item.id,
                "kind": item.kind,
                "title": item.title,
                "provenance": item.provenance,
                "ontology_revision_id": item.ontology_revision_id,
                "dataset_version_id": item.dataset_version_id,
                "user_provided": item.user_provided,
                "source_reference": item.source_reference,
                "captured_at": item.captured_at.isoformat(),
                "captured": values[item.id],
            }
            for item in bounded
        ]
        return self._ok(
            "list_investigation_evidence",
            {
                "evidence": payload,
                "included": len(bounded),
                "total": len(items),
                "truncated": len(items) > 12,
                "captured_note": "Captured values are as stored at captured_at. null means withheld or not recorded.",
                "retrieve": f"/api/v1/workspaces/{workspace_id}/investigations/{investigation_id}/evidence",
            },
            evidence=[
                EvidenceReference(
                    kind=item.kind,
                    resource_id=item.id,
                    title=item.title,
                    provenance=item.provenance,
                    ontology_revision_id=item.ontology_revision_id,
                    dataset_version_id=item.dataset_version_id,
                    source_reference=item.source_reference,
                )
                for item in bounded
            ],
            truncated=len(items) > 12,
        )
