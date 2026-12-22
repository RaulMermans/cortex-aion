from __future__ import annotations

import csv
import io
from datetime import date, datetime
import logging
import re
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.compare import apply_typed_filter, cell_key, parse_decimal, parse_source_date
from app.config import Settings
from app.datasets.preview import preview_records
from app.datasets.service import AGGREGATE_ONLY
from app.db.models import AnalyticalViewRecord, DatasetVersionRecord, utcnow
from app.integrations.access import SourceAccess, source_access
from app.integrations.errors import ProviderUnavailable
from app.integrations.schemas import SemanticQuerySpec
from app.intelligence.errors import DuplicateViewSlugError, InvalidAnalyticalQuery, ViewNotFound
from app.intelligence.execution import (
    ISO_WEEK_NOTE,
    aggregate_group,
    execution_mode,
    format_value,
    in_date_range,
    time_bucket,
)
from app.intelligence.providers import provider_for_availability
from app.intelligence import live_gold, reuse
from app.workspaces.models import RETAILSUR_ID
from app.intelligence.schemas import (
    AnalyticalFilter,
    AnalyticalProvenance,
    AnalyticalQuery,
    AnalyticalResult,
    AnalyticalView,
    CompatibleProperty,
    DrilldownRequest,
    ExportRequest,
    OverviewResponse,
    PublishedMetric,
    SeriesPoint,
    ViewPatchRequest,
    ViewWriteRequest,
)
from app.limits import LimitExceeded, expensive
from app.observability import log_event
from app.ontology.models import NUMERIC_SEMANTIC
from app.ontology.service import OntologyService, _slugify
from app.ontology.validation import filter_operator_compatible
from app.security.local_identity import ROLE_RANK
from app.workspaces.errors import ArchivedWorkspaceError, WorkspaceError, WorkspaceForbidden

logger = logging.getLogger("cortex.intelligence")
CURRENCY_CODE = re.compile(r"[A-Z]{3}")
MAX_BUCKETS = 400
# Six colours stay distinguishable; everything after that is combined.
MAX_SPLITS = 6
OTHER = "Other"
# The one connected source that returns rows, which this engine then aggregates.
ROW_SOURCE = "delta_gold"
FORMULA_PREFIX = ("=", "+", "-", "@", "\t", "\r")


class IntelligenceService:
    def __init__(self, session: Session, ontology: OntologyService, settings: Settings) -> None:
        self.session = session
        self.ontology = ontology
        self.datasets = ontology.datasets
        self.workspaces = ontology.workspaces
        self.settings = settings
        # One instance serves one request or agent turn, so a dashboard of several metrics reads each source once.
        self._source_results: dict[str, dict[str, Any] | WorkspaceError] = {}
        self._records: dict[str, tuple[str, list[dict[str, Any]] | None]] = {}
        # Dashboards and exploration may reuse a recent provider answer. Evidence and agent tools always read again.
        self.reuse_recent = False

    def connect_live_gold(self, workspace_id: str, *, agent_access: bool) -> dict[str, Any]:
        from app.intelligence import gold_semantics

        self._require_gold_owner(workspace_id)
        if not self.settings.retailsur_live_enabled:
            raise ProviderUnavailable("Live Gold is disabled by the operator.")
        return gold_semantics.connect(self, workspace_id, agent_access=agent_access)

    def live_gold_state(self, workspace_id: str) -> str:
        from app.intelligence import gold_semantics

        return gold_semantics.semantic_state(self, workspace_id)

    def _require_gold_owner(self, workspace_id: str) -> None:
        workspace = self._member(workspace_id)
        if workspace.id != RETAILSUR_ID or workspace.role != "owner":
            raise WorkspaceForbidden("This live source is not authorized for this workspace or role.")
        if workspace.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot query live sources.")

    def live_retailsur(self, workspace_id: str) -> dict[str, Any]:
        """Owner-only check of the raw Gold totals. Published metrics are the business-facing path."""
        self._require_gold_owner(workspace_id)
        if not self.settings.retailsur_live_enabled:
            return live_gold.unavailable("not_configured", "Live Gold is disabled by the operator.")
        if self.settings.auth != "managed_identity" or not self.settings.retailsur_storage_account:
            return live_gold.unavailable("not_configured", "Managed Identity and a storage account are required.")
        try:
            with expensive("live_gold", self.settings):
                result = live_gold.read_azure_gold(
                    self.settings.retailsur_storage_account,
                    max_rows=min(self.settings.max_tabular_rows, live_gold.MAX_ROWS),
                )
            log_event(logger, "live_gold_read", outcome=result["status"], delta_version=result["delta_version"])
            return result
        except LimitExceeded as exc:
            return live_gold.unavailable("unavailable", exc.message)
        except live_gold.LiveGoldUnavailable as exc:
            log_event(logger, "live_gold_read", level=logging.WARNING, outcome="refused")
            return live_gold.unavailable("unavailable", str(exc))
        except Exception as exc:
            # SDK exceptions can contain endpoints and credentials. Do not expose them.
            log_event(logger, "live_gold_read", level=logging.WARNING, outcome="failed", error=type(exc).__name__)
            return live_gold.unavailable("unavailable", "Live Delta query failed. Check identity, permissions and table compatibility.")

    def list_metrics(self, workspace_id: str, revision_id: str | None = None) -> list[PublishedMetric]:
        context = self.ontology.context(workspace_id, revision_id)
        if context.status != "published":
            return []
        entities = {item["id"]: item for item in context.entities}
        result = []
        for metric in context.metrics:
            entity = entities.get(metric.get("entity_type_id"))
            mapping = (entity or {}).get("dataset_mapping") or {}
            availability = mapping.get("availability") or context.data_availability.get((entity or {}).get("slug", ""), "unmapped")
            definition_only = metric.get("definition_status") == "definition_only"
            version, access = self._mapped_source(workspace_id, mapping)
            executable = (
                not definition_only
                and availability == "available"
                and metric.get("validation_status") != "invalid"
                and (access is not None or bool(metric.get("executable")))
            )
            reason = None
            status = "unavailable"
            if definition_only:
                status = "incomplete_definition"
                reason = metric.get("execution_note") or "Definition only."
            elif availability != "available":
                reason = access.message if access else f"Pinned dataset is {availability}."
            elif executable:
                status = "available"
            props = list((entity or {}).get("properties") or [])
            dimensions = [
                CompatibleProperty(
                    id=prop["id"],
                    name=prop["name"],
                    slug=prop["slug"],
                    semantic_type=prop["semantic_type"],
                )
                for prop in props
                if prop.get("semantic_type") in {"category", "identifier", "text", "boolean", "integer"}
            ]
            dates = [
                CompatibleProperty(
                    id=prop["id"],
                    name=prop["name"],
                    slug=prop["slug"],
                    semantic_type=prop["semantic_type"],
                )
                for prop in props
                if prop.get("semantic_type") in {"date", "timestamp"}
            ]
            result.append(
                PublishedMetric(
                    id=metric["id"],
                    name=metric["name"],
                    slug=metric["slug"],
                    description=metric.get("description"),
                    entity_type_id=metric["entity_type_id"],
                    entity_name=metric.get("entity_name") or (entity or {}).get("name"),
                    aggregation=metric["aggregation"],
                    measure_property_id=metric.get("measure_property_id"),
                    filters=list(metric.get("filters") or []),
                    unit=metric.get("unit"),
                    currency_property_id=metric.get("currency_property_id"),
                    null_treatment=metric.get("null_treatment") or "skip",
                    definition_status=metric.get("definition_status") or "executable",
                    executable=executable,
                    status=status,
                    execution_mode=execution_mode(  # type: ignore[arg-type]
                        "incomplete_definition" if definition_only else "ok" if executable else "provider_unavailable",
                        access.provenance if access else version.provenance_kind if version else None,
                        access.code if access else None,
                    ),
                    availability_reason=reason,
                    ontology_revision_id=context.ontology_revision_id,
                    source_rows=version.row_count if version else None,
                    compatible_dimensions=dimensions,
                    compatible_date_properties=dates,
                )
            )
        return result

    def overview(self, workspace_id: str, *, for_agent: bool = False) -> OverviewResponse:
        workspace = self._member(workspace_id)
        context = self.ontology.context(workspace_id)
        readiness = []
        if context.status != "published":
            readiness.append("Publish an ontology revision before calculating indicators.")
            return OverviewResponse(
                workspace_id=workspace.id,
                ontology_status="unpublished",
                kpis=[],
                readiness=readiness,
                next_action="Open Ontology to define entities and publish a revision.",
            )
        metrics = self.list_metrics(workspace_id, context.ontology_revision_id)
        if not metrics:
            readiness.append("No published metrics are available.")
        kpis = []
        featured = None
        for metric in metrics[:8]:
            query = AnalyticalQuery(metric_id=metric.id, ontology_revision_id=context.ontology_revision_id)
            result = self.query(workspace_id, query, for_agent=for_agent)
            kpis.append(result)
            dimension = next(
                (item for item in metric.compatible_dimensions if item.semantic_type == "category"),
                None,
            )
            if featured is None and result.status == "ok" and dimension:
                featured = self.query(
                    workspace_id,
                    AnalyticalQuery(
                        metric_id=metric.id,
                        ontology_revision_id=context.ontology_revision_id,
                        group_by_property_ids=[dimension.id],
                        limit=8,
                    ),
                    for_agent=for_agent,
                )
        if any(item.status in {"provider_unavailable", "missing_dataset", "unverified_mapping"} for item in kpis):
            readiness.append("Published metrics are waiting on authorized data connectivity.")
        if any(item.status == "incomplete_definition" for item in kpis):
            readiness.append("Some indicators are definition-only and will not be calculated.")
        if any(item.status == "ok" for item in kpis):
            readiness.append("Indicators are calculated from the published ontology and its mapped sources.")
        next_action = None
        if not any(item.status == "ok" for item in kpis):
            next_action = "Register and map datasets in Data Hub, then publish executable metric definitions."
        return OverviewResponse(
            workspace_id=workspace.id,
            ontology_status="published",
            ontology_revision_id=context.ontology_revision_id,
            published_revision=context.published_revision,
            kpis=kpis,
            featured=featured,
            readiness=readiness,
            next_action=next_action,
        )

    def query(self, workspace_id: str, query: AnalyticalQuery, *, for_agent: bool = False) -> AnalyticalResult:
        """The one path for every consumer: overview, Intelligence, saved views, evidence and agent tools."""
        result = self._execute(workspace_id, query, for_agent=for_agent)
        result.execution_mode = execution_mode(  # type: ignore[assignment]
            result.status, result.provenance.provenance_kind, result.reason_code
        )
        if result.metric_slug:
            result.evidence_reference = f"intelligence:{result.metric_id}"
        return result

    def _execute(self, workspace_id: str, query: AnalyticalQuery, *, for_agent: bool) -> AnalyticalResult:
        workspace = self._member(workspace_id)
        computed = utcnow()
        if query.group_by_property_ids and query.time_granularity:
            raise InvalidAnalyticalQuery("Choose either a categorical grouping or a time series, not both.")
        if query.time_granularity and not query.date_property_id:
            raise InvalidAnalyticalQuery("time_granularity requires date_property_id.")
        if query.split_by_property_id and not (query.time_granularity or query.group_by_property_ids):
            raise InvalidAnalyticalQuery("A split needs a time or category grouping.")
        if (query.date_from or query.date_to) and not query.date_property_id:
            raise InvalidAnalyticalQuery("Date bounds require an explicit date_property_id.")
        context = self.ontology.context(workspace_id, query.ontology_revision_id)
        base = AnalyticalResult(
            metric_id=query.metric_id,
            status="unpublished",
            provenance=AnalyticalProvenance(
                provider="none",
                workspace_kind=workspace.kind,
            ),
            computed_at=computed,
        )
        if context.status != "published" or not context.ontology_revision_id:
            base.message = "No published ontology revision is available. Draft definitions are not executed."
            return base
        metric = next((item for item in context.metrics if item.get("id") == query.metric_id), None)
        if metric is None:
            base.status = "invalid_metric"
            base.ontology_revision_id = context.ontology_revision_id
            base.message = "Metric is not present in the selected published revision."
            return base
        metric = self.ontology._published_metric_view(metric, workspace.id)
        entity = next((item for item in context.entities if item.get("id") == metric.get("entity_type_id")), None)
        base.metric_name = metric.get("name")
        base.metric_slug = metric.get("slug")
        base.aggregation = metric.get("aggregation")
        base.unit = metric.get("unit")
        base.description = metric.get("description")
        base.entity_type_id = metric.get("entity_type_id")
        base.ontology_revision_id = context.ontology_revision_id
        base.definition_status = metric.get("definition_status")
        if metric.get("definition_status") == "definition_only":
            base.status = "incomplete_definition"
            base.message = "This metric is definition-only and cannot be executed."
            return base
        if entity is None:
            base.status = "invalid_metric"
            base.message = "The metric entity is missing from the published revision."
            return base
        mapping = entity.get("dataset_mapping") or {}
        dataset_id = mapping.get("dataset_id")
        version_id = mapping.get("dataset_version_id")
        if not dataset_id or not version_id:
            base.status = "unverified_mapping"
            base.message = "The published entity has no pinned dataset version."
            return base
        try:
            version = self.datasets.repo.get_version(workspace.id, dataset_id, version_id)
        except Exception:
            base.status = "missing_dataset"
            base.dataset_id = dataset_id
            base.dataset_version_id = version_id
            base.message = "The pinned dataset version is not available in this workspace."
            return base
        provider_id, provider_ok, provider_reason = provider_for_availability(version.availability, version.storage_kind)
        base.dataset_id = dataset_id
        base.dataset_version_id = version_id
        base.content_hash = version.content_hash
        base.provenance = AnalyticalProvenance(
            provider=provider_id,
            ontology_revision_id=context.ontology_revision_id,
            ontology_revision_number=context.published_revision,
            entity_type_id=entity.get("id"),
            dataset_id=dataset_id,
            dataset_version_id=version_id,
            content_hash=version.content_hash,
            provenance_kind=version.provenance_kind,
            availability=version.availability,
            workspace_kind=workspace.kind,
        )
        access = source_access(self.session, self.settings, version) if version.storage_kind == "connection_asset" else None
        if access:
            base.provenance.connection_id = access.connection.id if access.connection else None
            base.provenance.source_resource = access.asset_id
            if for_agent and access.connection is not None and not access.connection.agent_access:
                access.code, access.message = "agent_access_denied", "This connection is not authorized for Aion agent access."
        if not provider_ok or (access and access.code):
            base.status = "provider_unavailable"
            base.reason_code = access.code if access else None
            base.message = access.message if access else provider_reason
            return base
        properties = {item["id"]: item for item in entity.get("properties") or []}
        measure = properties.get(metric.get("measure_property_id")) or {}
        if measure.get("semantic_type") == "currency_amount" and not metric.get("currency_property_id"):
            # The definition states the currency instead of a column.
            base.currency = base.unit if CURRENCY_CODE.fullmatch(base.unit or "") else None
        if access:
            if query.split_by_property_id and access.connection and access.connection.provider_type != ROW_SOURCE:
                base.status = "filter_incompatible"
                base.message = "This source answers one grouping at a time, so a second grouping is not available."
                return base
            data = self._read_source(base, query, metric, properties, version, context)
            if data is None or "records" not in data:
                return base if data is None else self._pushdown_result(base, query, metric, measure, data)
            availability, records = "available", data["records"]
        else:
            availability, records = self._local_records(workspace.id, dataset_id, version_id)
        if records is None:
            base.status = "provider_unavailable" if availability != "missing_local_file" else "missing_dataset"
            base.message = f"Records are not available ({availability})."
            return base
        if len(records) > self.settings.max_tabular_rows:
            base.status = "limit_exceeded"
            base.source_row_count = len(records)
            base.message = "Dataset exceeds the bounded analytics row limit."
            return base
        resolved_filters, error = self._resolve_filters(metric, query, properties)
        if error:
            base.status = error[0]  # type: ignore[assignment]
            base.message = error[1]
            return base
        column_by_prop, missing_map = self._property_columns(properties, records)
        required_ids = [item.property_id for item in resolved_filters]
        if query.date_property_id:
            required_ids.append(query.date_property_id)
        required_ids.extend(query.group_by_property_ids)
        if query.split_by_property_id:
            required_ids.append(query.split_by_property_id)
        if metric.get("measure_property_id"):
            required_ids.append(metric["measure_property_id"])
        if metric.get("currency_property_id"):
            required_ids.append(metric["currency_property_id"])
        if any(prop_id not in column_by_prop for prop_id in required_ids):
            base.status = "unverified_mapping"
            base.message = "A required property is not mapped on the published entity."
            _ = missing_map
            return base
        if query.date_property_id:
            days = [day for day in (parse_source_date(row.get(column_by_prop[query.date_property_id])) for row in records) if day]
            if days:
                first, last, recorded = min(days), max(days), set(days)
                base.provenance.data_from, base.provenance.data_through = first.isoformat(), last.isoformat()
                base.recorded_share = len(recorded) / ((last - first).days + 1)
                base.recorded_days = sum(in_date_range(day, query.date_from, query.date_to) for day in recorded)
        filtered = []
        for row in records:
            if not self._row_matches(row, resolved_filters, properties, column_by_prop):
                continue
            if query.date_property_id:
                date_col = column_by_prop[query.date_property_id]
                if not in_date_range(row.get(date_col), query.date_from, query.date_to):
                    continue
            filtered.append(row)
        applied = [item.model_dump() for item in resolved_filters]
        if query.date_property_id:
            applied.append(_date_filter(query))
        base.applied_filters = applied
        base.source_row_count = len(records)
        base.matching_row_count = len(filtered)
        warnings: list[str] = list(base.warnings)
        currency = base.currency
        currency_prop = metric.get("currency_property_id")
        if currency_prop:
            col = column_by_prop.get(currency_prop)
            present: set[str] = set()
            missing = 0
            for row in filtered:
                code = cell_key(row.get(col)) if col else None
                if code is None:
                    missing += 1
                else:
                    present.add(code)
            if not _single_currency(base, len(present), missing, sorted(present)):
                return base
            if present:
                currency = next(iter(present))
                base.currency = currency
        measure_id = metric.get("measure_property_id")
        measure_name = column_by_prop.get(measure_id) if measure_id else None
        measure_prop = properties.get(measure_id) if measure_id else None
        monetary = bool(measure_prop and measure_prop.get("semantic_type") == "currency_amount")
        aggregation = metric["aggregation"]
        null_treatment = metric.get("null_treatment") or "skip"
        if query.time_granularity or query.group_by_property_ids:
            over_time = query.time_granularity
            key_col = column_by_prop[query.date_property_id if over_time else query.group_by_property_ids[0]]  # type: ignore[index]
            split_col = column_by_prop[query.split_by_property_id] if query.split_by_property_id else None

            def total(rows: list[dict[str, Any]]):
                return aggregate_group(
                    rows, aggregation=aggregation, measure_name=measure_name, null_treatment=null_treatment, monetary=monetary
                )

            grouped: dict[str, list[dict[str, Any]]] = {}
            labels: dict[str, str] = {}
            splits: dict[str, list[dict[str, Any]]] = {}
            bucket_days: dict[str, set[date]] = {}
            skipped = 0
            for row in filtered:
                if over_time:
                    day = parse_source_date(row.get(key_col))
                    if day is None:
                        skipped += 1
                        continue
                    key, label = time_bucket(day, over_time)
                    bucket_days.setdefault(key, set()).add(day)
                else:
                    key = label = cell_key(row.get(key_col)) or "(null)"
                grouped.setdefault(key, []).append(row)
                labels[key] = label
                if split_col:
                    splits.setdefault(cell_key(row.get(split_col)) or "(null)", []).append(row)
            if over_time == "week":
                warnings.append(ISO_WEEK_NOTE)
            if skipped:
                warnings.append(f"{skipped} row(s) had an unparsable date and were excluded from time buckets.")
            named = sorted(splits, key=lambda name: (-(total(splits[name])[0] or 0), name))
            if len(named) > MAX_SPLITS:
                warnings.append(f"Showing the {MAX_SPLITS} largest of {len(named)} groups. The rest are combined as Other.")
                named = [*named[:MAX_SPLITS], OTHER]

            def point(key: str, rows: list[dict[str, Any]], split: str | None = None) -> SeriesPoint:
                value, matching, evaluated, nulls = total(rows)
                return SeriesPoint(
                    key=key,
                    label=labels[key],
                    split=split,
                    value=format_value(value, aggregation=aggregation, monetary=monetary),
                    matching_row_count=matching,
                    evaluated_row_count=evaluated,
                    null_count=nulls,
                    currency=currency,
                    recorded_days=len(bucket_days[key]) if over_time else None,
                )

            series = self._sort_series(
                [point(key, rows) for key, rows in grouped.items()], query.sort or ("key_asc" if over_time else "value_desc")
            )
            limit = query.limit or (MAX_BUCKETS if over_time else 250)
            if over_time and not query.limit and len(series) > limit:
                base.status = "limit_exceeded"
                base.message = f"This range has {len(series)} time buckets; the limit is {MAX_BUCKETS}. Choose a longer time unit or a shorter range."
                return base
            if len(series) > limit:
                base.truncated = True
                warnings.append(f"Returning the first {limit} groups of {len(series)}.")
                series = series[:limit]
            if split_col:
                parts: dict[tuple[str, str], list[dict[str, Any]]] = {}
                for key, rows in grouped.items():
                    for row in rows:
                        name = cell_key(row.get(split_col)) or "(null)"
                        parts.setdefault((key, name if name in named else OTHER), []).append(row)
                series = [
                    point(item.key, parts[item.key, name], name) for item in series for name in named if (item.key, name) in parts
                ]
            return self._finish_result(
                base,
                aggregation=aggregation,
                monetary=monetary,
                filtered=filtered,
                series=series,
                warnings=warnings,
                null_treatment=null_treatment,
                measure_name=measure_name,
            )
        value, matching, evaluated, nulls = aggregate_group(
            filtered,
            aggregation=aggregation,
            measure_name=measure_name,
            null_treatment=null_treatment,
            monetary=monetary,
        )
        base.matching_row_count = matching
        base.evaluated_row_count = evaluated
        base.null_count = nulls
        base.warnings = warnings
        if aggregation == "average" and value is None:
            base.status = "undefined"
            base.value = None
            base.message = "Average is undefined for an empty numeric population."
            return base
        if matching == 0:
            base.status = "empty"
            base.value = format_value(value if aggregation == "count" else value, aggregation=aggregation, monetary=monetary)
            if aggregation == "count":
                base.value = "0"
                base.status = "ok"
            else:
                base.message = "No qualifying records matched the published filters."
            return base
        base.status = "ok"
        base.value = format_value(value, aggregation=aggregation, monetary=monetary)
        if aggregation == "count_distinct":
            base.warnings.append("Distinct counts may be contributed by multiple source rows.")
        return base

    def batch(self, workspace_id: str, queries: list[AnalyticalQuery]) -> list[AnalyticalResult]:
        if len(queries) > 8:
            raise InvalidAnalyticalQuery("A batch may contain at most 8 analytical queries.")
        return [self.query(workspace_id, item) for item in queries]

    def qualifying_records(
        self, workspace_id: str, request: DrilldownRequest
    ) -> tuple[list[dict[str, Any]], list[str], dict[str, Any], str | None, DatasetVersionRecord, str]:
        """Rows behind a result, all source columns, the metric, its measure column, the version and the revision id."""
        workspace = self._member(workspace_id)
        query = AnalyticalQuery(
            metric_id=request.metric_id,
            ontology_revision_id=request.ontology_revision_id,
            group_by_property_ids=request.group_by_property_ids,
            filters=request.filters,
            date_property_id=request.date_property_id,
            date_from=request.date_from,
            date_to=request.date_to,
            time_granularity=request.time_granularity,
        )
        context = self.ontology.context(workspace_id, query.ontology_revision_id)
        if context.status != "published":
            raise InvalidAnalyticalQuery("Drill-down requires a published ontology revision.")
        metric = next((item for item in context.metrics if item.get("id") == query.metric_id), None)
        if metric is None:
            raise InvalidAnalyticalQuery("Metric is not present in the selected published revision.")
        metric = self.ontology._published_metric_view(metric, workspace.id)
        if metric.get("definition_status") == "definition_only":
            raise InvalidAnalyticalQuery("Definition-only metrics have no qualifying source records.")
        entity = next((item for item in context.entities if item.get("id") == metric.get("entity_type_id")), None)
        if entity is None:
            raise InvalidAnalyticalQuery("Metric entity is missing from the published revision.")
        mapping = entity.get("dataset_mapping") or {}
        dataset_id = mapping.get("dataset_id")
        version_id = mapping.get("dataset_version_id")
        if not dataset_id or not version_id:
            raise InvalidAnalyticalQuery("The published entity has no pinned dataset version.")
        version = self.datasets.repo.get_version(workspace.id, dataset_id, version_id)
        availability, records = self._local_records(workspace.id, dataset_id, version_id)
        if records is None:
            raise InvalidAnalyticalQuery(
                AGGREGATE_ONLY if availability == "aggregate_only" else f"Records are not available ({availability})."
            )
        properties = {item["id"]: item for item in entity.get("properties") or []}
        resolved, error = self._resolve_filters(metric, query, properties)
        if error:
            raise InvalidAnalyticalQuery(error[1])
        columns, _missing = self._property_columns(properties, records)
        required_ids = [item.property_id for item in resolved]
        if query.date_property_id:
            required_ids.append(query.date_property_id)
        required_ids.extend(query.group_by_property_ids)
        if any(prop_id not in columns for prop_id in required_ids):
            raise InvalidAnalyticalQuery("A required property is not mapped on the published entity.")
        qualifying = []
        for row in records:
            if not self._row_matches(row, resolved, properties, columns):
                continue
            if query.date_property_id:
                if not in_date_range(row.get(columns[query.date_property_id]), query.date_from, query.date_to):
                    continue
            if request.group_key:
                if query.time_granularity and query.date_property_id:
                    day = parse_source_date(row.get(columns[query.date_property_id]))
                    if day is None or time_bucket(day, query.time_granularity)[0] != request.group_key:
                        continue
                elif query.group_by_property_ids:
                    group_col = columns[query.group_by_property_ids[0]]
                    key = cell_key(row.get(group_col)) or "(null)"
                    if key != request.group_key:
                        continue
            qualifying.append(row)
        measure = columns.get(metric.get("measure_property_id") or "")
        return qualifying, list(records[0].keys()) if records else [], metric, measure, version, context.ontology_revision_id

    def drilldown(self, workspace_id: str, request: DrilldownRequest) -> dict[str, Any]:
        qualifying, names, metric, _measure, version, revision_id = self.qualifying_records(workspace_id, request)
        schema_cols = [
            {"name": name, "inferred_type": "string"}
            for name in names
        ]
        preview = preview_records(
            qualifying,
            schema_cols,
            settings=self.settings,
            page=request.page,
            page_size=request.page_size,
        )
        warnings = []
        if metric.get("aggregation") == "count_distinct":
            warnings.append("Displayed source rows can outnumber the distinct metric result.")
        preview["warnings"] = warnings
        preview["matching_row_count"] = len(qualifying)
        preview["dataset_id"] = version.dataset_id
        preview["dataset_version_id"] = version.id
        preview["ontology_revision_id"] = revision_id
        preview["metric_id"] = metric["id"]
        preview["content_hash"] = version.content_hash
        return preview

    def export(self, workspace_id: str, request: ExportRequest) -> tuple[bytes, str, str]:
        result = self.query(workspace_id, request)
        if request.format == "json":
            payload = result.model_dump_json(indent=2).encode("utf-8")
            filename = _safe_filename(result.metric_slug or result.metric_id, "json")
            return payload, "application/json", filename
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["key", "label", "value", "matching_row_count", "metric_id", "revision_id", "dataset_version_id", "computed_at", "execution_mode", "unit", "source_version"])
        rows = result.series or [
            SeriesPoint(
                key="scalar",
                label=result.metric_name or result.metric_id,
                value=result.value,
                matching_row_count=result.matching_row_count,
            )
        ]
        for point in rows:
            writer.writerow(
                [
                    _csv_cell(point.key),
                    _csv_cell(point.label),
                    _csv_cell(point.value),
                    point.matching_row_count,
                    result.metric_id,
                    result.ontology_revision_id or "",
                    result.dataset_version_id or "",
                    result.computed_at.isoformat(),
                    result.execution_mode,
                    _csv_cell(result.currency or result.unit),
                    _csv_cell(result.provenance.source_version),
                ]
            )
        filename = _safe_filename(result.metric_slug or result.metric_id, "csv")
        return buffer.getvalue().encode("utf-8"), "text/csv; charset=utf-8", filename

    def list_views(self, workspace_id: str) -> list[AnalyticalView]:
        workspace = self._member(workspace_id)
        rows = list(
            self.session.scalars(
                select(AnalyticalViewRecord)
                .where(AnalyticalViewRecord.workspace_id == workspace.id)
                .order_by(AnalyticalViewRecord.updated_at.desc())
            )
        )
        current = self.ontology.context(workspace_id).ontology_revision_id
        return [self._view_schema(item, current) for item in rows if item.status != "archived"]

    def get_view(self, workspace_id: str, view_id: str) -> AnalyticalView:
        workspace = self._member(workspace_id)
        row = self._get_view(workspace.id, view_id)
        current = self.ontology.context(workspace_id).ontology_revision_id
        return self._view_schema(row, current)

    def create_view(self, workspace_id: str, payload: ViewWriteRequest) -> AnalyticalView:
        workspace = self._editor(workspace_id)
        context = self.ontology.context(workspace_id, payload.ontology_revision_id)
        if context.status != "published" or not context.ontology_revision_id:
            raise InvalidAnalyticalQuery("Saved views require a published ontology revision.")
        if not any(item.get("id") == payload.metric_id for item in context.metrics):
            raise InvalidAnalyticalQuery("Metric is not present in the selected published revision.")
        slug = payload.slug or _slugify(payload.name)
        existing = self.session.scalar(
            select(AnalyticalViewRecord).where(
                AnalyticalViewRecord.workspace_id == workspace.id,
                AnalyticalViewRecord.slug == slug,
            )
        )
        if existing is not None:
            raise DuplicateViewSlugError(f"View slug '{slug}' is already used in this workspace.")
        query = payload.query.model_dump(mode="json")
        query["metric_id"] = payload.metric_id
        query["ontology_revision_id"] = context.ontology_revision_id
        record = AnalyticalViewRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            owner_identity_id=self.workspaces.identity.id,
            slug=slug,
            name=payload.name.strip(),
            description=payload.description,
            metric_id=payload.metric_id,
            ontology_revision_id=context.ontology_revision_id,
            query_json=query,
            chart_type=payload.chart_type,
            status="active",
        )
        self.session.add(record)
        self.session.flush()
        return self._view_schema(record, context.ontology_revision_id)

    def patch_view(self, workspace_id: str, view_id: str, payload: ViewPatchRequest) -> AnalyticalView:
        workspace = self._editor(workspace_id)
        row = self._get_view(workspace.id, view_id)
        current_context = self.ontology.context(workspace_id)
        if payload.adopt_current_revision:
            if current_context.status != "published" or not current_context.ontology_revision_id:
                raise InvalidAnalyticalQuery("No current published revision to adopt.")
            if not any(item.get("id") == row.metric_id for item in current_context.metrics):
                raise InvalidAnalyticalQuery("The saved metric is not present in the current published revision.")
            row.ontology_revision_id = current_context.ontology_revision_id
            query = dict(row.query_json)
            query["ontology_revision_id"] = row.ontology_revision_id
            row.query_json = query
        if payload.name is not None:
            row.name = payload.name.strip()
        if payload.description is not None:
            row.description = payload.description
        if payload.metric_id is not None:
            row.metric_id = payload.metric_id
        if payload.ontology_revision_id is not None:
            revision_context = self.ontology.context(workspace_id, payload.ontology_revision_id)
            if revision_context.status != "published":
                raise InvalidAnalyticalQuery("Selected ontology revision is not published.")
            row.ontology_revision_id = payload.ontology_revision_id
        if payload.query is not None:
            query = payload.query.model_dump(mode="json")
            query["metric_id"] = payload.metric_id or row.metric_id
            query["ontology_revision_id"] = row.ontology_revision_id
            row.query_json = query
        if payload.chart_type is not None:
            row.chart_type = payload.chart_type
        if payload.status is not None:
            row.status = payload.status
        row.updated_at = utcnow()
        return self._view_schema(row, current_context.ontology_revision_id)

    def duplicate_view(self, workspace_id: str, view_id: str) -> AnalyticalView:
        source = self.get_view(workspace_id, view_id)
        payload = ViewWriteRequest(
            name=f"{source.name} copy",
            slug=_slugify(f"{source.slug}-copy-{uuid4().hex[:6]}"),
            description=source.description,
            metric_id=source.metric_id,
            ontology_revision_id=source.ontology_revision_id,
            query=AnalyticalQuery.model_validate(source.query),
            chart_type=source.chart_type,  # type: ignore[arg-type]
        )
        return self.create_view(workspace_id, payload)

    def delete_view(self, workspace_id: str, view_id: str) -> None:
        workspace = self._editor(workspace_id)
        row = self._get_view(workspace.id, view_id)
        self.session.delete(row)
        self.session.flush()

    def _finish_result(
        self,
        base: AnalyticalResult,
        *,
        aggregation: str,
        monetary: bool,
        filtered: list[dict[str, Any]],
        series: list[SeriesPoint],
        warnings: list[str],
        null_treatment: str,
        measure_name: str | None,
    ) -> AnalyticalResult:
        value, matching, evaluated, nulls = aggregate_group(
            filtered,
            aggregation=aggregation,
            measure_name=measure_name,
            null_treatment=null_treatment,
            monetary=monetary,
        )
        base.series = series
        base.matching_row_count = matching
        base.evaluated_row_count = evaluated
        base.null_count = nulls
        base.warnings = warnings
        if matching == 0:
            base.status = "empty"
            base.message = "No qualifying records matched the published filters."
            return base
        if aggregation == "average" and value is None:
            base.status = "undefined"
            base.message = "Average is undefined for an empty numeric population."
            return base
        base.status = "ok"
        base.value = format_value(value, aggregation=aggregation, monetary=monetary)
        if aggregation == "count_distinct":
            base.warnings.append("Distinct counts may be contributed by multiple source rows.")
        return base

    def _resolve_filters(
        self,
        metric: dict[str, Any],
        query: AnalyticalQuery,
        properties: dict[str, dict[str, Any]],
    ) -> tuple[list[AnalyticalFilter], tuple[str, str] | None]:
        combined: list[AnalyticalFilter] = []
        for item in metric.get("filters") or []:
            if not item.get("property_id"):
                return [], ("unverified_mapping", "A metric-defined filter is missing a property.")
            combined.append(AnalyticalFilter.model_validate(item))
        for item in query.filters:
            prop = properties.get(item.property_id)
            if prop is None:
                return [], ("filter_incompatible", f"Filter property {item.property_id} is not on this metric's entity.")
            if not filter_operator_compatible(prop["semantic_type"], item.operator):
                return [], ("filter_incompatible", f"Operator {item.operator} is not valid for {prop['semantic_type']}.")
            combined.append(item)
        if query.date_property_id:
            prop = properties.get(query.date_property_id)
            if prop is None or prop.get("semantic_type") not in {"date", "timestamp"}:
                return [], ("filter_incompatible", "date_property_id must be a date or timestamp on this metric's entity.")
        for group_id in [*query.group_by_property_ids, *([query.split_by_property_id] if query.split_by_property_id else [])]:
            if group_id not in properties:
                return [], ("filter_incompatible", "A group-by property is not on this metric's entity.")
        return combined, None

    def _property_columns(
        self, properties: dict[str, dict[str, Any]], records: list[dict[str, Any]]
    ) -> tuple[dict[str, str], list[str]]:
        columns: dict[str, str] = {}
        missing = []
        for prop_id, prop in properties.items():
            mapping = prop.get("mapping") or {}
            name = mapping.get("column_name")
            if name:
                columns[prop_id] = name
            else:
                missing.append(prop_id)
        _ = records
        return columns, missing

    def _row_matches(
        self,
        row: dict[str, Any],
        filters: list[AnalyticalFilter],
        properties: dict[str, dict[str, Any]],
        columns: dict[str, str],
    ) -> bool:
        for item in filters:
            prop = properties[item.property_id]
            name = columns[item.property_id]
            if not apply_typed_filter(
                row.get(name),
                item.operator,
                item.value,
                semantic_type=prop.get("semantic_type"),
            ):
                return False
        return True

    def _sort_series(self, series: list[SeriesPoint], sort: str) -> list[SeriesPoint]:
        def numeric(point: SeriesPoint) -> float:
            try:
                return float(point.value) if point.value is not None else 0.0
            except ValueError:
                return 0.0

        if sort == "value_asc":
            return sorted(series, key=numeric)
        if sort == "value_desc":
            return sorted(series, key=numeric, reverse=True)
        if sort == "key_desc":
            return sorted(series, key=lambda item: item.key, reverse=True)
        return sorted(series, key=lambda item: item.key)

    def _get_view(self, workspace_id: str, view_id: str) -> AnalyticalViewRecord:
        row = self.session.get(AnalyticalViewRecord, view_id)
        if row is None or row.workspace_id != workspace_id:
            raise ViewNotFound("Analytical view not found in this workspace.")
        return row

    def _view_schema(self, row: AnalyticalViewRecord, current_revision_id: str | None) -> AnalyticalView:
        return AnalyticalView(
            id=row.id,
            workspace_id=row.workspace_id,
            owner_identity_id=row.owner_identity_id,
            slug=row.slug,
            name=row.name,
            description=row.description,
            metric_id=row.metric_id,
            ontology_revision_id=row.ontology_revision_id,
            current_revision_id=current_revision_id,
            uses_current_revision=row.ontology_revision_id == current_revision_id,
            query=row.query_json,
            chart_type=row.chart_type,
            status=row.status,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _mapped_source(
        self, workspace_id: str, mapping: dict[str, Any]
    ) -> tuple[DatasetVersionRecord | None, SourceAccess | None]:
        """The pinned version and, when a connection backs it, whether that connection can answer."""
        version = self.session.get(DatasetVersionRecord, mapping.get("dataset_version_id") or "")
        if version is None or version.workspace_id != workspace_id:
            return None, None
        return version, source_access(self.session, self.settings, version) if version.storage_kind == "connection_asset" else None

    def date_bounds(
        self, workspace_id: str, metric: PublishedMetric, date_property_id: str, *, for_agent: bool = False
    ) -> tuple[date | None, date | None]:
        """First and last day in the source. A source that aggregates remotely does not report them, and is not asked."""
        context = self.ontology.context(workspace_id, metric.ontology_revision_id)
        entity = next((item for item in context.entities if item.get("id") == metric.entity_type_id), None)
        _version, access = self._mapped_source(workspace_id, (entity or {}).get("dataset_mapping") or {})
        if not metric.executable or (access and access.connection and access.connection.provider_type != ROW_SOURCE):
            return None, None
        found = self.query(
            workspace_id,
            AnalyticalQuery(metric_id=metric.id, ontology_revision_id=metric.ontology_revision_id, date_property_id=date_property_id),
            for_agent=for_agent,
        ).provenance
        return (
            date.fromisoformat(found.data_from) if found.data_from else None,
            date.fromisoformat(found.data_through) if found.data_through else None,
        )

    def _local_records(self, workspace_id: str, dataset_id: str, version_id: str) -> tuple[str, list[dict[str, Any]] | None]:
        if version_id not in self._records:
            self._records[version_id] = self.datasets.try_load_records(workspace_id, dataset_id, version_id)
        return self._records[version_id]

    def _read_source(self, base, query, metric, properties, version, context) -> dict[str, Any] | None:
        """Runs the published definition on its connection. None means the reason is already on the result."""
        from app.integrations.service import IntegrationService

        resolved_filters, error = self._resolve_filters(metric, query, properties)
        if error:
            base.status, base.message = error
            return None
        columns, _missing = self._property_columns(properties, [])
        used = [item.property_id for item in resolved_filters] + list(query.group_by_property_ids)
        used += [item for item in (query.date_property_id, metric.get("measure_property_id"), metric.get("currency_property_id")) if item]
        if any(item not in columns for item in used):
            base.status = "unverified_mapping"
            base.message = "A required property is not mapped on the published entity."
            return None
        spec = SemanticQuerySpec(
            aggregation=metric["aggregation"],
            measure_column=columns.get(metric.get("measure_property_id")),
            filters=[
                {
                    "column": columns[item.property_id],
                    "operator": item.operator,
                    "value": item.value,
                    "semantic_type": properties[item.property_id].get("semantic_type"),
                }
                for item in resolved_filters
            ],
            group_by_columns=[columns[item] for item in query.group_by_property_ids],
            date_column=columns.get(query.date_property_id),
            date_from=query.date_from.isoformat() if query.date_from else None,
            date_to=query.date_to.isoformat() if query.date_to else None,
            time_granularity=query.time_granularity,
            currency_column=columns.get(metric.get("currency_property_id")),
            null_treatment=metric.get("null_treatment") or "skip",
            sort=query.sort,
            limit=query.limit,
        )
        # Row sources answer every metric with the same rows; the others answer one specification at a time.
        whole_source = f"{version.id}:rows"
        key = f"{version.id}:{spec.model_dump_json()}"
        data = self._source_results.get(whole_source) or self._source_results.get(key)
        if data is None and self.reuse_recent:
            data = reuse.recall(whole_source) or reuse.recall(key)
        if data is None:
            integrations = IntegrationService(self.session, self.workspaces, self.datasets, self.settings)
            try:
                data = integrations.execute_published_metric(version, spec)
            except WorkspaceError as exc:
                data = exc
            # A provider that is down stays down for this request. An invalid query concerns only itself.
            shared = getattr(data, "code", None) != "invalid_connection_config" if isinstance(data, WorkspaceError) else "records" in data
            self._source_results[whole_source if shared else key] = data
            if not isinstance(data, WorkspaceError):
                reuse.remember(whole_source if shared else key, data)
        if isinstance(data, WorkspaceError):
            base.status = "provider_unavailable"
            base.reason_code = data.code
            base.message = data.message
            return None
        live = data.get("provenance") == "live_azure"
        coverage = data.get("coverage") or {}
        base.provenance.provenance_kind = "verified_live" if live else "synthetic_demo"
        base.provenance.source_version = data.get("source_version")
        base.provenance.observed_at = datetime.fromisoformat(data["observed_at"]) if data.get("observed_at") else None
        base.provenance.data_from = coverage.get("date_from")
        base.provenance.data_through = coverage.get("date_to")
        base.applied_filters = [item.model_dump() for item in resolved_filters]
        if not live:
            base.warnings.append("Result is labelled synthetic. It is not live Azure data.")
        elif not data.get("source_version"):
            base.warnings.append("The provider does not report which table version it read.")
        if coverage.get("incomplete_days"):
            dates = coverage.get("incomplete_dates") or []
            named = f": {', '.join(dates)}" if 0 < len(dates) <= 5 else ""
            base.warnings.append(
                f"{coverage['incomplete_days']} of {coverage['recorded_days']} recorded days have incomplete store coverage{named}. "
                "Missing records are not zero sales."
            )
        return data

    def _pushdown_result(self, base, query, metric, measure, data) -> AnalyticalResult:
        """The provider aggregated; the same rules as local execution decide what may be shown."""
        aggregation = metric["aggregation"]
        monetary = measure.get("semantic_type") == "currency_amount"
        total = data.get("total") or {"value": None, "matching": 0, "measured": 0, "currencies": 0, "currency_rows": 0}

        def shown(row: dict[str, Any]) -> str | None:
            return format_value(parse_decimal(row["value"]), aggregation=aggregation, monetary=monetary)

        if query.date_property_id:
            base.applied_filters.append(_date_filter(query))
        base.source_row_count = None
        base.matching_row_count = total["matching"]
        base.evaluated_row_count = total["measured"]
        base.null_count = total["matching"] - total["measured"]
        if metric.get("currency_property_id"):
            if not _single_currency(base, total["currencies"], total["matching"] - total["currency_rows"]):
                return base
            base.currency = total.get("currency")
        for row in data.get("groups") or []:
            if query.time_granularity and row["key"] is None:
                base.warnings.append(f"{row['matching']} row(s) had no date and were excluded from time buckets.")
                continue
            key, label = str(row["key"]), str(row["key"])
            if query.time_granularity:
                key, label = time_bucket(date.fromisoformat(key), query.time_granularity)
            base.series.append(
                SeriesPoint(
                    key=key,
                    label=label,
                    value=shown(row),
                    matching_row_count=row["matching"],
                    evaluated_row_count=row["measured"],
                    null_count=row["matching"] - row["measured"],
                    currency=base.currency,
                )
            )
        if query.time_granularity == "week":
            base.warnings.append(ISO_WEEK_NOTE)
        if data.get("truncated"):
            base.truncated = True
            base.warnings.append(f"Returning the first {len(base.series)} groups. More exist.")
        if aggregation == "count":
            base.status, base.value = "ok", str(total["matching"])
        elif total["matching"] == 0:
            base.status, base.message = "empty", "No qualifying records matched the published filters."
        elif total["value"] is None and aggregation == "average":
            base.status, base.message = "undefined", "Average is undefined for an empty numeric population."
        else:
            base.status, base.value = "ok", shown(total)
        return base

    def _member(self, workspace_id: str):
        return self.workspaces.get(workspace_id)

    def _editor(self, workspace_id: str):
        detail = self.workspaces.get(workspace_id)
        if detail.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot be modified until restored.")
        if ROLE_RANK.get(detail.role or "viewer", 0) < ROLE_RANK["editor"]:
            raise WorkspaceForbidden("Local identity is not authorized for this workspace operation.")
        return detail


def _single_currency(base: AnalyticalResult, currencies: int, missing: int, names: list[str] | None = None) -> bool:
    """Amounts in unknown or different currencies are never added together."""
    if missing and currencies:
        base.status = "unresolved_currency"
        base.message = (
            "Qualifying rows mix known currency codes with missing or unknown currencies. "
            "They are not aggregated as a single monetary amount."
        )
    elif missing:
        base.status = "unresolved_currency"
        base.message = "Monetary rows have no currency code. A currency is not invented."
    elif currencies > 1:
        base.status = "mixed_currency"
        base.message = f"Qualifying rows mix currencies {names or currencies}. Mixed currencies are not aggregated."
    else:
        return True
    return False


def _date_filter(query: AnalyticalQuery) -> dict[str, Any]:
    return {
        "property_id": query.date_property_id,
        "operator": "between",
        "value": {
            "from": query.date_from.isoformat() if query.date_from else None,
            "to": query.date_to.isoformat() if query.date_to else None,
        },
    }


def _safe_filename(slug: str, extension: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", slug).strip("-")[:48] or "metric"
    return f"{cleaned}.{extension}"


def _csv_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    if text[:1] in FORMULA_PREFIX:
        return f"'{text}"
    return text
