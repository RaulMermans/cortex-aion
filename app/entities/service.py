from __future__ import annotations

from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.compare import apply_typed_filter, cell_key, parse_source_date, sort_tuple
from app.config import Settings
from app.db.models import EntityPresentationRecord, EntitySegmentRecord, utcnow
from app.datasets.service import AGGREGATE_ONLY
from app.entities.errors import (
    DuplicateSegmentSlugError,
    EntityNotFound,
    InvalidEntityQuery,
    RecordNotFound,
    SegmentNotFound,
)
from app.entities.schemas import (
    AgentEntityContext,
    ContextualMetric,
    EntityPropertyDescriptor,
    EntityProvenance,
    EntitySegment,
    ObjectSearchHit,
    ObjectSearchRequest,
    ObjectSearchResponse,
    PublishedEntity,
    RecordDetail,
    RecordQueryRequest,
    RecordQueryResponse,
    RelatedQueryRequest,
    RelatedQueryResponse,
    RelationshipSummary,
    SegmentPatchRequest,
    SegmentWriteRequest,
    SemanticPropertyValue,
    SemanticRecord,
    TimelineEntry,
)
from app.intelligence.schemas import AnalyticalFilter, AnalyticalQuery
from app.intelligence.service import IntelligenceService
from app.ontology.service import OntologyService, _slugify
from app.ontology.validation import filter_operator_compatible
from app.security.local_identity import ROLE_RANK
from app.workspaces.errors import ArchivedWorkspaceError, WorkspaceForbidden

SEARCHABLE_TYPES = {"identifier", "text", "category", "currency_code"}
DEFAULT_VISIBLE = 6
MAX_TIMELINE = 40
MAX_CONTEXTUAL_METRICS = 6


class EntityService:
    def __init__(self, session: Session, ontology: OntologyService, intelligence: IntelligenceService, settings: Settings) -> None:
        self.session = session
        self.ontology = ontology
        self.intelligence = intelligence
        self.datasets = ontology.datasets
        self.workspaces = ontology.workspaces
        self.settings = settings
        self._record_cache: dict[tuple[str, str, str], tuple[str, list[dict[str, Any]] | None]] = {}

    def list_entities(self, workspace_id: str, revision_id: str | None = None) -> dict[str, Any]:
        workspace = self._member(workspace_id)
        context = self.ontology.context(workspace_id, revision_id)
        if context.status != "published" or not context.ontology_revision_id:
            return {
                "workspace_id": workspace.id,
                "status": "unpublished",
                "ontology_revision_id": None,
                "published_revision": None,
                "entities": [],
                "message": "Publish an ontology revision before exploring business objects. Draft definitions are not consumed.",
            }
        entities = [self._published_entity(workspace.id, context, item) for item in context.entities if item.get("status") != "archived"]
        return {
            "workspace_id": workspace.id,
            "status": "published",
            "ontology_revision_id": context.ontology_revision_id,
            "published_revision": context.published_revision,
            "entities": [item.model_dump(mode="json") for item in entities],
            "message": None,
        }

    def get_entity(self, workspace_id: str, entity_id: str, revision_id: str | None = None) -> PublishedEntity:
        context, entity = self._resolve_entity(workspace_id, entity_id, revision_id)
        return self._published_entity(self._member(workspace_id).id, context, entity)

    def query_records(self, workspace_id: str, entity_id: str, request: RecordQueryRequest) -> RecordQueryResponse:
        workspace = self._member(workspace_id)
        context, entity = self._resolve_entity(workspace_id, entity_id, request.ontology_revision_id)
        published = self._published_entity(workspace.id, context, entity)
        if published.readiness != "available":
            return RecordQueryResponse(
                entity=published,
                records=[],
                page=request.page,
                page_size=request.page_size,
                total=0,
                source_row_count=0,
                availability=published.readiness,
                warnings=[published.readiness_reason or "Records are not available for this entity."],
            )
        resolved = self._load_entity_rows(workspace.id, context, entity)
        matched, skipped, duplicates = self._filter_rows(resolved, request)
        total = len(matched)
        start = (request.page - 1) * request.page_size
        page_rows = matched[start : start + request.page_size]
        visible = request.visible_property_ids or published.default_visible_property_ids
        records = [self._semantic_record(workspace.id, context, entity, resolved, row, visible) for _, row in page_rows]
        warnings = list(published.warnings)
        if skipped:
            warnings.append(f"{skipped} row(s) lack a usable identity and cannot be opened individually.")
        if duplicates:
            warnings.append(f"{duplicates} identity value(s) appear on more than one row. Individual navigation is withheld for those identities.")
        return RecordQueryResponse(
            entity=published,
            records=records,
            page=request.page,
            page_size=request.page_size,
            total=total,
            source_row_count=len(resolved["records"]),
            skipped_identity_count=skipped,
            duplicate_identity_count=duplicates,
            availability="available",
            warnings=warnings,
        )

    def get_record(self, workspace_id: str, entity_id: str, record_identity: str, revision_id: str | None = None) -> RecordDetail:
        workspace = self._member(workspace_id)
        context, entity = self._resolve_entity(workspace_id, entity_id, revision_id)
        published = self._published_entity(workspace.id, context, entity)
        if published.readiness != "available":
            raise RecordNotFound(published.readiness_reason or "Records are not available for this entity.")
        resolved = self._load_entity_rows(workspace.id, context, entity)
        rows = self._rows_for_identity(resolved, record_identity)
        if not rows:
            raise RecordNotFound("No record matches that identity in the published entity mapping.")
        if len(rows) > 1:
            raise InvalidEntityQuery(
                "This identity is present on more than one source row. Individual navigation is unavailable until identity values are unique."
            )
        record = self._semantic_record(workspace.id, context, entity, resolved, rows[0], None)
        relationships = self._relationship_summaries(workspace.id, context, entity, resolved, rows[0])
        metrics = self._contextual_metrics(workspace.id, context, entity, resolved, rows[0], record_identity)
        timeline = self._timeline(workspace.id, context, entity, resolved, rows[0], record)
        limitations = [
            "This explorer is a read-first view over authorized source records. It is not the system of record.",
            "The Aion Agent is not configured. Context is assembled for a future Foundry session.",
        ]
        if not metrics:
            limitations.append("No published metrics can be scoped to this record through a direct property or relationship.")
        if not timeline:
            limitations.append("No dated source records are configured for an activity timeline.")
        return RecordDetail(
            record=record,
            entity=published,
            relationships=relationships,
            contextual_metrics=metrics,
            timeline=timeline,
            limitations=limitations,
        )

    def query_related(
        self, workspace_id: str, entity_id: str, record_identity: str, request: RelatedQueryRequest
    ) -> RelatedQueryResponse:
        workspace = self._member(workspace_id)
        context, entity = self._resolve_entity(workspace_id, entity_id, request.ontology_revision_id)
        resolved = self._require_available(workspace.id, context, entity)
        rows = self._rows_for_identity(resolved, record_identity)
        if len(rows) != 1:
            raise InvalidEntityQuery("Related records require a unique, confirmed identity.")
        summary, related_rows, other = self._related_rows(
            workspace.id, context, entity, resolved, rows[0], request.relationship_id, request.direction
        )
        if summary.related_count is None or summary.status not in {"ok"}:
            return RelatedQueryResponse(
                relationship=summary,
                records=[],
                page=request.page,
                page_size=request.page_size,
                total=None,
                warnings=summary.warnings,
            )
        other_resolved = self._load_entity_rows(workspace.id, context, other)
        filtered = related_rows
        if request.search:
            needle = request.search.strip().lower()
            searchable = [item for item in other_resolved["properties"].values() if item.get("semantic_type") in SEARCHABLE_TYPES]
            filtered = [row for row in filtered if self._row_search(row, other_resolved, searchable, needle)]
        total = len(filtered)
        start = (request.page - 1) * request.page_size
        page_rows = filtered[start : start + request.page_size]
        published_other = self._published_entity(workspace.id, context, other)
        records = [
            self._semantic_record(workspace.id, context, other, other_resolved, row, published_other.default_visible_property_ids)
            for row in page_rows
        ]
        summary.related_count = total
        return RelatedQueryResponse(
            relationship=summary,
            records=records,
            page=request.page,
            page_size=request.page_size,
            total=total,
            warnings=summary.warnings,
        )

    def record_context(self, workspace_id: str, entity_id: str, record_identity: str, revision_id: str | None = None) -> AgentEntityContext:
        detail = self.get_record(workspace_id, entity_id, record_identity, revision_id)
        record = detail.record
        return AgentEntityContext(
            workspace_id=record.workspace_id,
            ontology_revision_id=record.ontology_revision_id,
            entity_type_id=record.entity_type_id,
            entity_slug=record.entity_slug,
            record_identity=record.record_identity or record_identity,
            display_label=record.display_label,
            available_relationships=[
                {
                    "relationship_id": item.relationship_id,
                    "name": item.name,
                    "direction": item.direction,
                    "other_entity_slug": item.other_entity_slug,
                    "related_count": item.related_count,
                    "status": item.status,
                }
                for item in detail.relationships
            ],
            available_contextual_metrics=[
                {"metric_id": item.metric_id, "name": item.name, "slug": item.slug, "status": item.status}
                for item in detail.contextual_metrics
            ],
            provenance_references=[
                {
                    "dataset_id": record.dataset_id,
                    "dataset_version_id": record.dataset_version_id,
                    "ontology_revision_id": record.ontology_revision_id,
                    "content_hash": record.provenance.content_hash,
                }
            ],
            limitations=detail.limitations,
            agent_status="not_configured",
        )

    def search_objects(self, workspace_id: str, request: ObjectSearchRequest) -> ObjectSearchResponse:
        workspace = self._member(workspace_id)
        listing = self.list_entities(workspace_id, request.ontology_revision_id)
        hits: list[ObjectSearchHit] = []
        warnings: list[str] = []
        needle = request.query.strip().lower()
        if listing["status"] != "published":
            return ObjectSearchResponse(query=request.query, hits=[], warnings=["No published ontology revision is available."])
        context = self.ontology.context(workspace_id, listing["ontology_revision_id"])
        for summary in listing["entities"]:
            if len(hits) >= request.limit:
                break
            if summary["readiness"] != "available":
                continue
            entity = next(item for item in context.entities if item["id"] == summary["id"])
            resolved = self._load_entity_rows(workspace.id, context, entity)
            identity = resolved["identity"]
            display = resolved["display"]
            collected = 0
            for row in resolved["records"]:
                if collected >= request.limit_per_entity or len(hits) >= request.limit:
                    break
                identity_value = self._identity_of(row, resolved)
                if identity_value is None:
                    continue
                display_value = self._display_of(row, resolved, identity_value)
                identity_text = str(identity_value).lower()
                display_text = str(display_value).lower()
                if needle not in identity_text and needle not in display_text:
                    continue
                hits.append(
                    ObjectSearchHit(
                        entity_type_id=entity["id"],
                        entity_slug=entity["slug"],
                        entity_name=entity["name"],
                        record_identity=str(identity_value),
                        display_label=str(display_value),
                        secondary_label=entity["name"],
                        workspace_id=workspace.id,
                        ontology_revision_id=context.ontology_revision_id or "",
                        href=f"/w/{workspace.slug}/customers/{entity['slug']}/{self._encode_identity(str(identity_value))}",
                    )
                )
                collected += 1
            _ = identity
            _ = display
        truncated = len(hits) >= request.limit
        if truncated:
            warnings.append("Search results are bounded per request.")
        return ObjectSearchResponse(query=request.query, hits=hits, truncated=truncated, warnings=warnings)

    def list_segments(self, workspace_id: str) -> list[EntitySegment]:
        workspace = self._member(workspace_id)
        rows = list(
            self.session.scalars(
                select(EntitySegmentRecord)
                .where(EntitySegmentRecord.workspace_id == workspace.id)
                .order_by(EntitySegmentRecord.updated_at.desc())
            )
        )
        current = self.ontology.context(workspace_id).ontology_revision_id
        return [self._segment_schema(item, current) for item in rows if item.status != "archived"]

    def get_segment(self, workspace_id: str, segment_id: str) -> EntitySegment:
        workspace = self._member(workspace_id)
        row = self._get_segment(workspace.id, segment_id)
        current = self.ontology.context(workspace_id).ontology_revision_id
        return self._segment_schema(row, current)

    def create_segment(self, workspace_id: str, payload: SegmentWriteRequest) -> EntitySegment:
        workspace = self._editor(workspace_id)
        context, entity = self._resolve_entity(workspace_id, payload.entity_type_id, payload.ontology_revision_id)
        slug = payload.slug or _slugify(payload.name)
        existing = self.session.scalar(
            select(EntitySegmentRecord).where(
                EntitySegmentRecord.workspace_id == workspace.id,
                EntitySegmentRecord.slug == slug,
            )
        )
        if existing is not None:
            raise DuplicateSegmentSlugError(f"Segment slug '{slug}' is already used in this workspace.")
        _ = entity
        record = EntitySegmentRecord(
            id=str(uuid4()),
            workspace_id=workspace.id,
            owner_identity_id=self.workspaces.identity.id,
            slug=slug,
            name=payload.name.strip(),
            description=payload.description,
            entity_type_id=payload.entity_type_id,
            ontology_revision_id=context.ontology_revision_id,
            filter_json={
                "filters": [item.model_dump(mode="json") for item in payload.filters],
                "search": payload.search,
            },
            sort_json={"property_id": payload.sort_property_id, "dir": payload.sort_dir},
            visible_property_ids=list(payload.visible_property_ids),
            status="active",
        )
        self.session.add(record)
        self.session.flush()
        return self._segment_schema(record, context.ontology_revision_id)

    def patch_segment(self, workspace_id: str, segment_id: str, payload: SegmentPatchRequest) -> EntitySegment:
        workspace = self._editor(workspace_id)
        row = self._get_segment(workspace.id, segment_id)
        current_context = self.ontology.context(workspace_id)
        if payload.adopt_current_revision:
            if current_context.status != "published" or not current_context.ontology_revision_id:
                raise InvalidEntityQuery("No current published revision to adopt.")
            if not any(item.get("id") == row.entity_type_id for item in current_context.entities):
                raise InvalidEntityQuery("The saved entity is not present in the current published revision.")
            row.ontology_revision_id = current_context.ontology_revision_id
        if payload.name is not None:
            row.name = payload.name.strip()
        if payload.description is not None:
            row.description = payload.description
        filters = dict(row.filter_json or {})
        if payload.filters is not None:
            filters["filters"] = [item.model_dump(mode="json") for item in payload.filters]
        if payload.search is not None:
            filters["search"] = payload.search
        row.filter_json = filters
        sort = dict(row.sort_json or {})
        if payload.sort_property_id is not None:
            sort["property_id"] = payload.sort_property_id
        if payload.sort_dir is not None:
            sort["dir"] = payload.sort_dir
        row.sort_json = sort
        if payload.visible_property_ids is not None:
            row.visible_property_ids = payload.visible_property_ids
        if payload.status is not None:
            row.status = payload.status
        row.updated_at = utcnow()
        return self._segment_schema(row, current_context.ontology_revision_id)

    def duplicate_segment(self, workspace_id: str, segment_id: str) -> EntitySegment:
        source = self.get_segment(workspace_id, segment_id)
        payload = SegmentWriteRequest(
            name=f"{source.name} copy",
            slug=_slugify(f"{source.slug}-copy-{uuid4().hex[:6]}"),
            description=source.description,
            entity_type_id=source.entity_type_id,
            ontology_revision_id=source.ontology_revision_id,
            filters=[AnalyticalFilter.model_validate(item) for item in source.filters],
            search=source.search,
            sort_property_id=source.sort_property_id,
            sort_dir=source.sort_dir,  # type: ignore[arg-type]
            visible_property_ids=source.visible_property_ids,
        )
        return self.create_segment(workspace_id, payload)

    def delete_segment(self, workspace_id: str, segment_id: str) -> None:
        workspace = self._editor(workspace_id)
        row = self._get_segment(workspace.id, segment_id)
        self.session.delete(row)
        self.session.flush()

    def seed_presentations(self, workspace_id: str) -> None:
        context = self.ontology.context(workspace_id)
        if context.status != "published":
            return
        defaults = {
            "property": ("property-name", None),
            "service": ("service-name", None),
            "guest": (None, "registration-date"),
            "booking": (None, "booking-date"),
            "service-transaction": (None, "transaction-date"),
        }
        for entity in context.entities:
            spec = defaults.get(entity.get("slug") or "")
            if spec is None:
                continue
            existing = self.session.scalar(
                select(EntityPresentationRecord).where(
                    EntityPresentationRecord.workspace_id == workspace_id,
                    EntityPresentationRecord.entity_type_id == entity["id"],
                )
            )
            if existing is not None:
                continue
            props = {item.get("slug"): item.get("id") for item in entity.get("properties") or []}
            display_slug, date_slug = spec
            self.session.add(
                EntityPresentationRecord(
                    id=str(uuid4()),
                    workspace_id=workspace_id,
                    entity_type_id=entity["id"],
                    display_property_id=props.get(display_slug) if display_slug else None,
                    activity_date_property_id=props.get(date_slug) if date_slug else None,
                )
            )
        self.session.flush()

    def _resolve_entity(self, workspace_id: str, entity_id: str, revision_id: str | None):
        self._member(workspace_id)
        context = self.ontology.context(workspace_id, revision_id)
        if context.status != "published":
            raise EntityNotFound("No published ontology revision is available. Draft definitions are not consumed.")
        entity = next(
            (item for item in context.entities if item.get("id") == entity_id or item.get("slug") == entity_id),
            None,
        )
        if entity is None or entity.get("status") == "archived":
            raise EntityNotFound("Entity type is not present in the selected published revision.")
        return context, entity

    def _published_entity(self, workspace_id: str, context, entity: dict[str, Any]) -> PublishedEntity:
        mapping = entity.get("dataset_mapping") or {}
        properties = [self._property_descriptor(item) for item in entity.get("properties") or []]
        presentation = self._presentation(workspace_id, entity["id"])
        display_id = presentation.display_property_id if presentation else None
        activity_id = presentation.activity_date_property_id if presentation else None
        if display_id and display_id not in {item.id for item in properties}:
            display_id = None
        readiness, reason = self._readiness(entity, mapping)
        provenance = EntityProvenance(
            provider="local_bounded" if mapping.get("availability") == "available" else mapping.get("availability") or "none",
            dataset_id=mapping.get("dataset_id"),
            dataset_name=mapping.get("dataset_name"),
            dataset_version_id=mapping.get("dataset_version_id"),
            availability=mapping.get("availability"),
            mapping_status=mapping.get("mapping_status"),
            ontology_revision_id=context.ontology_revision_id,
            ontology_revision_number=context.published_revision,
        )
        record_count = None
        warnings: list[str] = []
        if readiness == "available":
            availability, records = self._records(workspace_id, mapping["dataset_id"], mapping["dataset_version_id"])
            if availability == "aggregate_only":
                readiness, reason = "unavailable", AGGREGATE_ONLY
                provenance.provider = "connection_adapter"
            elif records is None:
                readiness = "missing_local_data" if availability == "missing_local_file" else "unavailable"
                reason = f"Records are not available ({availability})."
            elif len(records) > self.settings.max_tabular_rows:
                readiness = "unavailable"
                reason = "Dataset exceeds the bounded local row limit."
            else:
                record_count = len(records)
                provenance.content_hash = None
        default_visible = self._default_visible(properties, entity.get("identity_property_id"), display_id)
        return PublishedEntity(
            id=entity["id"],
            slug=entity["slug"],
            name=entity["name"],
            plural_name=entity.get("plural_name") or entity["name"],
            description=entity.get("description"),
            icon=entity.get("icon") or "layers",
            identity_property_id=entity.get("identity_property_id"),
            identity_confirmed=bool(entity.get("identity_confirmed")),
            display_property_id=display_id,
            activity_date_property_id=activity_id,
            readiness=readiness,  # type: ignore[arg-type]
            readiness_reason=reason,
            record_count=record_count,
            ontology_revision_id=context.ontology_revision_id,
            properties=properties,
            provenance=provenance,
            default_visible_property_ids=default_visible,
            warnings=warnings,
        )

    def _readiness(self, entity: dict[str, Any], mapping: dict[str, Any]) -> tuple[str, str]:
        if entity.get("status") == "archived":
            return "archived", "This entity type is archived."
        if not entity.get("identity_confirmed") or not entity.get("identity_property_id"):
            return "invalid_identity", "A confirmed identity property is required before records can be opened."
        if not mapping.get("dataset_id") or not mapping.get("dataset_version_id"):
            return "unmapped", "The entity is defined but not mapped to a pinned dataset version."
        status = mapping.get("mapping_status") or ""
        if status in {"invalid", "incompatible"}:
            return "invalid_mapping", "The published mapping is invalid."
        availability = mapping.get("availability") or "unavailable"
        if availability == "registered_not_connected":
            return "registered_not_connected", "The source is registered but not connected. Azure is not queried."
        if availability in {"missing_local_file", "missing_dataset"}:
            return "missing_local_data", "The pinned dataset version has no local records."
        if availability != "available":
            return "unavailable", f"Pinned dataset availability is {availability}."
        if status in {"draft", "unverified"}:
            return "unverified", "The published mapping has not been verified against source records."
        return "available", "Records are available from the pinned local dataset version."

    def _property_descriptor(self, prop: dict[str, Any]) -> EntityPropertyDescriptor:
        mapping = prop.get("mapping") or {}
        mapped = bool(mapping.get("column_name") or mapping.get("column_id"))
        return EntityPropertyDescriptor(
            id=prop["id"],
            slug=prop["slug"],
            name=prop["name"],
            semantic_type=prop["semantic_type"],
            required=bool(prop.get("required")),
            is_identifier=bool(prop.get("is_identifier")),
            display_order=int(prop.get("display_order") or 0),
            mapped=mapped,
            column_name=mapping.get("column_name"),
            column_id=mapping.get("column_id"),
        )

    def _default_visible(
        self, properties: list[EntityPropertyDescriptor], identity_id: str | None, display_id: str | None
    ) -> list[str]:
        ordered = sorted(properties, key=lambda item: item.display_order)
        chosen: list[str] = []
        for prop in ordered:
            if not prop.mapped:
                continue
            if prop.id == identity_id or prop.id == display_id or len(chosen) < DEFAULT_VISIBLE:
                if prop.id not in chosen:
                    chosen.append(prop.id)
            if len(chosen) >= DEFAULT_VISIBLE and identity_id in chosen:
                if display_id is None or display_id in chosen:
                    break
        return chosen

    def _load_entity_rows(self, workspace_id: str, context, entity: dict[str, Any]) -> dict[str, Any]:
        mapping = entity.get("dataset_mapping") or {}
        availability, records = self._records(workspace_id, mapping["dataset_id"], mapping["dataset_version_id"])
        if records is None:
            raise InvalidEntityQuery(f"Records are not available ({availability}).")
        if len(records) > self.settings.max_tabular_rows:
            raise InvalidEntityQuery("Dataset exceeds the bounded local row limit.")
        properties = {item["id"]: item for item in entity.get("properties") or []}
        columns = {
            prop_id: (prop.get("mapping") or {}).get("column_name")
            for prop_id, prop in properties.items()
            if (prop.get("mapping") or {}).get("column_name")
        }
        identity = properties.get(entity.get("identity_property_id"))
        presentation = self._presentation(workspace_id, entity["id"])
        display = properties.get(presentation.display_property_id) if presentation and presentation.display_property_id else None
        version = self.datasets.repo.get_version(workspace_id, mapping["dataset_id"], mapping["dataset_version_id"])
        return {
            "entity": entity,
            "properties": properties,
            "columns": columns,
            "records": records,
            "identity": identity,
            "display": display,
            "mapping": mapping,
            "version": version,
            "context": context,
        }

    def _require_available(self, workspace_id: str, context, entity: dict[str, Any]) -> dict[str, Any]:
        published = self._published_entity(workspace_id, context, entity)
        if published.readiness != "available":
            raise InvalidEntityQuery(published.readiness_reason or "Entity records are not available.")
        return self._load_entity_rows(workspace_id, context, entity)

    def _filter_rows(
        self, resolved: dict[str, Any], request: RecordQueryRequest
    ) -> tuple[list[tuple[str | None, dict[str, Any]]], int, int]:
        properties = resolved["properties"]
        columns = resolved["columns"]
        for item in request.filters:
            prop = properties.get(item.property_id)
            if prop is None:
                raise InvalidEntityQuery("A filter property is not on this published entity.")
            if item.property_id not in columns:
                raise InvalidEntityQuery("A filter property is not mapped.")
            if not filter_operator_compatible(prop["semantic_type"], item.operator):
                raise InvalidEntityQuery(f"Operator {item.operator} is not valid for {prop['semantic_type']}.")
        if request.sort_property_id and request.sort_property_id not in columns:
            raise InvalidEntityQuery("Sort property is not mapped on this entity.")
        matched = []
        identity_counts: dict[str, int] = {}
        skipped = 0
        for row in resolved["records"]:
            identity_value = self._identity_of(row, resolved)
            if identity_value is None:
                skipped += 1
            else:
                identity_counts[identity_value] = identity_counts.get(identity_value, 0) + 1
            if not self._row_matches_filters(row, request.filters, properties, columns):
                continue
            if request.search:
                needle = request.search.strip().lower()
                searchable = [item for item in properties.values() if item.get("semantic_type") in SEARCHABLE_TYPES]
                if not self._row_search(row, resolved, searchable, needle):
                    continue
            matched.append((identity_value, row))
        duplicates = {key for key, count in identity_counts.items() if count > 1}
        if request.sort_property_id:
            reverse = request.sort_dir == "desc"
            prop = properties[request.sort_property_id]
            col = columns[request.sort_property_id]

            def key(item: tuple[str | None, dict[str, Any]]):
                return sort_tuple(item[1].get(col), semantic_type=prop.get("semantic_type"))

            matched.sort(key=key, reverse=reverse)
        else:
            matched.sort(key=lambda item: (item[0] is None, item[0] or ""))
        duplicate_count = sum(1 for identity, _row in matched if identity in duplicates)
        return matched, skipped, duplicate_count

    def _row_matches_filters(self, row, filters, properties, columns) -> bool:
        for item in filters:
            prop = properties[item.property_id]
            name = columns[item.property_id]
            if not apply_typed_filter(row.get(name), item.operator, item.value, semantic_type=prop.get("semantic_type")):
                return False
        return True

    def _row_search(self, row, resolved, properties: list[dict[str, Any]], needle: str) -> bool:
        columns = resolved["columns"]
        for prop in properties:
            col = columns.get(prop["id"])
            if not col:
                continue
            value = row.get(col)
            if value is not None and needle in str(value).lower():
                return True
        return False

    def _identity_of(self, row: dict[str, Any], resolved: dict[str, Any]) -> str | None:
        identity = resolved["identity"]
        if identity is None:
            return None
        col = resolved["columns"].get(identity["id"])
        if not col:
            return None
        raw = row.get(col)
        if cell_key(raw) is None:
            return None
        return str(raw).strip()

    def _display_of(self, row: dict[str, Any], resolved: dict[str, Any], identity_value: str) -> str:
        display = resolved["display"]
        if display is None:
            return identity_value
        col = resolved["columns"].get(display["id"])
        if not col:
            return identity_value
        raw = row.get(col)
        if cell_key(raw) is None:
            return identity_value
        return str(raw).strip()

    def _rows_for_identity(self, resolved: dict[str, Any], record_identity: str) -> list[dict[str, Any]]:
        wanted = record_identity.strip()
        matches = []
        identity = resolved["identity"]
        if identity is None:
            return []
        for row in resolved["records"]:
            value = self._identity_of(row, resolved)
            if value is None:
                continue
            if apply_typed_filter(value, "eq", wanted, semantic_type=identity.get("semantic_type")):
                matches.append(row)
        return matches

    def _semantic_record(
        self,
        workspace_id: str,
        context,
        entity: dict[str, Any],
        resolved: dict[str, Any],
        row: dict[str, Any],
        visible_ids: list[str] | None,
    ) -> SemanticRecord:
        identity_value = self._identity_of(row, resolved)
        display = self._display_of(row, resolved, identity_value or "")
        warnings = []
        navigable = identity_value is not None
        if identity_value is None:
            warnings.append("This row has no usable identity and cannot be opened as a record.")
        values = []
        props = list(resolved["properties"].values())
        props.sort(key=lambda item: item.get("display_order") or 0)
        for prop in props:
            if visible_ids is not None and prop["id"] not in visible_ids:
                continue
            values.append(self._property_value(prop, row, resolved["columns"]))
        version = resolved["version"]
        mapping = resolved["mapping"]
        return SemanticRecord(
            workspace_id=workspace_id,
            ontology_revision_id=context.ontology_revision_id,
            entity_type_id=entity["id"],
            entity_slug=entity["slug"],
            record_identity=identity_value,
            display_label=display or identity_value,
            properties=values,
            dataset_id=mapping.get("dataset_id"),
            dataset_version_id=mapping.get("dataset_version_id"),
            provenance=EntityProvenance(
                provider="local_bounded",
                dataset_id=mapping.get("dataset_id"),
                dataset_name=mapping.get("dataset_name"),
                dataset_version_id=mapping.get("dataset_version_id"),
                content_hash=version.content_hash,
                availability=version.availability,
                provenance_kind=version.provenance_kind,
                mapping_status=mapping.get("mapping_status"),
                ontology_revision_id=context.ontology_revision_id,
                ontology_revision_number=context.published_revision,
            ),
            availability="available",
            navigable=navigable,
            warnings=warnings,
        )

    def _property_value(self, prop: dict[str, Any], row: dict[str, Any], columns: dict[str, str]) -> SemanticPropertyValue:
        col = columns.get(prop["id"])
        if not col:
            return SemanticPropertyValue(
                property_id=prop["id"],
                slug=prop["slug"],
                name=prop["name"],
                semantic_type=prop["semantic_type"],
                status="unmapped",
            )
        raw = row.get(col)
        if cell_key(raw) is None:
            return SemanticPropertyValue(
                property_id=prop["id"],
                slug=prop["slug"],
                name=prop["name"],
                semantic_type=prop["semantic_type"],
                value=None,
                formatted=None,
                status="null",
                column_name=col,
            )
        return SemanticPropertyValue(
            property_id=prop["id"],
            slug=prop["slug"],
            name=prop["name"],
            semantic_type=prop["semantic_type"],
            value=raw,
            formatted=self._format_value(raw, prop["semantic_type"], row, columns, prop),
            status="ok",
            column_name=col,
        )

    def _format_value(self, raw: Any, semantic_type: str, row: dict[str, Any], columns: dict[str, str], prop: dict[str, Any]) -> str:
        if semantic_type in {"identifier", "text", "category", "currency_code"}:
            return str(raw)
        if semantic_type == "boolean":
            return "Yes" if str(raw).strip().lower() in {"true", "1", "yes"} else str(raw)
        if semantic_type in {"date", "timestamp"}:
            parsed = parse_source_date(raw)
            return parsed.isoformat() if parsed else str(raw)
        if semantic_type == "currency_amount":
            return str(raw)
        return str(raw)

    def _relationship_summaries(
        self, workspace_id: str, context, entity: dict[str, Any], resolved: dict[str, Any], row: dict[str, Any]
    ) -> list[RelationshipSummary]:
        summaries = []
        for rel in context.relationships or []:
            if rel.get("status") == "archived":
                continue
            direction = None
            if rel.get("source_entity_type_id") == entity["id"]:
                direction = "forward"
            elif rel.get("target_entity_type_id") == entity["id"]:
                direction = "inverse"
            if direction is None:
                continue
            try:
                summary, related, _other = self._related_rows(workspace_id, context, entity, resolved, row, rel["id"], direction)
                summary.related_count = len(related)
                summaries.append(summary)
            except InvalidEntityQuery as exc:
                summaries.append(
                    RelationshipSummary(
                        relationship_id=rel["id"],
                        name=rel.get("name") or "",
                        inverse_name=rel.get("inverse_name"),
                        direction=direction,
                        cardinality=rel.get("cardinality") or "",
                        source_entity_type_id=rel["source_entity_type_id"],
                        target_entity_type_id=rel["target_entity_type_id"],
                        other_entity_type_id=rel["target_entity_type_id"] if direction == "forward" else rel["source_entity_type_id"],
                        other_entity_slug="",
                        other_entity_name="",
                        related_count=None,
                        status="invalid",
                        provenance=EntityProvenance(provider="none"),
                        warnings=[str(exc.message)],
                    )
                )
        return summaries

    def _related_rows(
        self,
        workspace_id: str,
        context,
        entity: dict[str, Any],
        resolved: dict[str, Any],
        row: dict[str, Any],
        relationship_id: str,
        direction: str | None,
    ) -> tuple[RelationshipSummary, list[dict[str, Any]], dict[str, Any]]:
        rel = next((item for item in context.relationships or [] if item.get("id") == relationship_id), None)
        if rel is None:
            raise InvalidEntityQuery("Relationship is not present in the published revision.")
        if rel.get("status") == "archived":
            raise InvalidEntityQuery("Archived relationships cannot be navigated.")
        inferred = direction
        if inferred is None:
            if rel["source_entity_type_id"] == entity["id"]:
                inferred = "forward"
            elif rel["target_entity_type_id"] == entity["id"]:
                inferred = "inverse"
            else:
                raise InvalidEntityQuery("Relationship does not involve this entity.")
        elif inferred == "forward" and rel["source_entity_type_id"] != entity["id"]:
            raise InvalidEntityQuery("Forward navigation is not valid for this entity on the published relationship.")
        elif inferred == "inverse" and rel["target_entity_type_id"] != entity["id"]:
            raise InvalidEntityQuery("Inverse navigation is not valid for this entity on the published relationship.")
        elif inferred not in {"forward", "inverse"}:
            raise InvalidEntityQuery("Relationship direction must be forward or inverse.")
        if inferred == "forward":
            other_id = rel["target_entity_type_id"]
            local_prop_id = rel["source_property_id"]
            other_prop_id = rel["target_property_id"]
            name = rel.get("name") or ""
        else:
            other_id = rel["source_entity_type_id"]
            local_prop_id = rel["target_property_id"]
            other_prop_id = rel["source_property_id"]
            name = rel.get("inverse_name") or rel.get("name") or ""
        other = next((item for item in context.entities if item.get("id") == other_id), None)
        if other is None:
            raise InvalidEntityQuery("Related entity is missing from the published revision.")
        local_col = resolved["columns"].get(local_prop_id)
        local_prop = resolved["properties"].get(local_prop_id)
        if not local_col or not local_prop:
            raise InvalidEntityQuery("The relationship property is not mapped on this entity.")
        link_value = row.get(local_col)
        if cell_key(link_value) is None:
            other_resolved_empty = None
            _ = other_resolved_empty
            published_other = self._published_entity(workspace_id, context, other)
            summary = self._relationship_schema(rel, inferred, name, entity, other, published_other, 0, ["The selected record has no linking value."])
            return summary, [], other
        other_published = self._published_entity(workspace_id, context, other)
        if other_published.readiness != "available":
            summary = self._relationship_schema(
                rel, inferred, name, entity, other, other_published, None, [other_published.readiness_reason or "Related records are unavailable."]
            )
            summary.status = other_published.readiness
            return summary, [], other
        other_resolved = self._load_entity_rows(workspace_id, context, other)
        other_col = other_resolved["columns"].get(other_prop_id)
        other_prop = other_resolved["properties"].get(other_prop_id)
        if not other_col or not other_prop:
            raise InvalidEntityQuery("The related entity's linking property is not mapped.")
        matches = [
            item
            for item in other_resolved["records"]
            if apply_typed_filter(item.get(other_col), "eq", link_value, semantic_type=other_prop.get("semantic_type"))
        ]
        cardinality = rel.get("cardinality")
        warnings: list[str] = []
        if inferred == "forward" and cardinality == "one_to_one" and len(matches) > 1:
            warnings.append("Declared one-to-one cardinality is violated by multiple related records.")
        if inferred == "inverse" and cardinality == "one_to_one" and len(matches) > 1:
            warnings.append("Declared one-to-one cardinality is violated by multiple related records.")
        if inferred == "forward" and cardinality == "many_to_one" and len(matches) > 1:
            warnings.append("Many-to-one navigation found multiple targets for one linking value.")
        if inferred == "inverse" and cardinality == "one_to_many" and len(matches) > 1:
            warnings.append("Inverse one-to-many navigation found multiple sources for one linking value.")
        summary = self._relationship_schema(rel, inferred, name, entity, other, other_published, len(matches), warnings)
        return summary, matches, other

    def _relationship_schema(
        self, rel, direction, name, entity, other, published_other: PublishedEntity, count: int | None, warnings: list[str]
    ) -> RelationshipSummary:
        return RelationshipSummary(
            relationship_id=rel["id"],
            name=name,
            inverse_name=rel.get("inverse_name"),
            direction=direction,
            cardinality=rel.get("cardinality") or "",
            source_entity_type_id=rel["source_entity_type_id"],
            target_entity_type_id=rel["target_entity_type_id"],
            other_entity_type_id=other["id"],
            other_entity_slug=other["slug"],
            other_entity_name=other["name"],
            related_count=count,
            status="ok" if published_other.readiness == "available" else published_other.readiness,
            provenance=published_other.provenance,
            warnings=warnings,
        )

    def _contextual_metrics(
        self,
        workspace_id: str,
        context,
        entity: dict[str, Any],
        resolved: dict[str, Any],
        row: dict[str, Any],
        record_identity: str,
    ) -> list[ContextualMetric]:
        results: list[ContextualMetric] = []
        identity = resolved["identity"]
        for metric in context.metrics or []:
            if metric.get("definition_status") == "definition_only":
                continue
            scope_filter = self._metric_scope_filter(context, entity, resolved, row, record_identity, metric, identity)
            if scope_filter is None:
                continue
            query = AnalyticalQuery(
                metric_id=metric["id"],
                ontology_revision_id=context.ontology_revision_id,
                filters=[scope_filter],
            )
            result = self.intelligence.query(workspace_id, query)
            results.append(
                ContextualMetric(
                    metric_id=metric["id"],
                    name=metric.get("name") or metric["id"],
                    slug=metric.get("slug") or metric["id"],
                    status=result.status,
                    value=result.value,
                    currency=result.currency,
                    unit=result.unit,
                    message=result.message,
                    entity_type_id=metric.get("entity_type_id"),
                    scope="direct_record" if metric.get("entity_type_id") == entity["id"] else "direct_relationship",
                    result=result,
                )
            )
            if len(results) >= MAX_CONTEXTUAL_METRICS:
                break
        return results

    def _metric_scope_filter(
        self, context, entity, resolved, row, record_identity, metric, identity
    ) -> AnalyticalFilter | None:
        metric_entity_id = metric.get("entity_type_id")
        if metric_entity_id == entity["id"]:
            if identity is None:
                return None
            return AnalyticalFilter(property_id=identity["id"], operator="eq", value=record_identity)
        links = []
        for rel in context.relationships or []:
            if rel.get("status") == "archived":
                continue
            if rel.get("source_entity_type_id") == entity["id"] and rel.get("target_entity_type_id") == metric_entity_id:
                links.append(("forward", rel, rel["target_property_id"], rel["source_property_id"]))
            elif rel.get("target_entity_type_id") == entity["id"] and rel.get("source_entity_type_id") == metric_entity_id:
                links.append(("inverse", rel, rel["source_property_id"], rel["target_property_id"]))
        if len(links) != 1:
            return None
        _direction, _rel, metric_prop_id, local_prop_id = links[0]
        col = resolved["columns"].get(local_prop_id)
        if not col:
            return None
        value = row.get(col)
        if cell_key(value) is None:
            return None
        return AnalyticalFilter(property_id=metric_prop_id, operator="eq", value=value)

    def _timeline(
        self,
        workspace_id: str,
        context,
        entity: dict[str, Any],
        resolved: dict[str, Any],
        row: dict[str, Any],
        record: SemanticRecord,
    ) -> list[TimelineEntry]:
        entries: list[TimelineEntry] = []
        self._append_timeline_from_row(entries, entity, resolved, row, record)
        for rel in context.relationships or []:
            direction = None
            if rel.get("source_entity_type_id") == entity["id"]:
                direction = "forward"
            elif rel.get("target_entity_type_id") == entity["id"]:
                direction = "inverse"
            if direction is None:
                continue
            try:
                _summary, related, other = self._related_rows(workspace_id, context, entity, resolved, row, rel["id"], direction)
            except InvalidEntityQuery:
                continue
            if not related:
                continue
            other_resolved = self._load_entity_rows(workspace_id, context, other)
            for related_row in related:
                related_record = self._semantic_record(workspace_id, context, other, other_resolved, related_row, None)
                self._append_timeline_from_row(entries, other, other_resolved, related_row, related_record, activity_only=True)
        entries.sort(key=lambda item: (item.date_unknown, item.occurred_on or "", item.record_identity or "", item.date_property_id))
        return entries[:MAX_TIMELINE]

    def _append_timeline_from_row(
        self,
        entries: list[TimelineEntry],
        entity: dict[str, Any],
        resolved: dict[str, Any],
        row: dict[str, Any],
        record: SemanticRecord,
        activity_only: bool = False,
    ) -> None:
        presentation = self._presentation(record.workspace_id, entity["id"])
        chosen = presentation.activity_date_property_id if presentation else None
        if activity_only and not chosen:
            chosen = next(
                (
                    prop["id"]
                    for prop in sorted(resolved["properties"].values(), key=lambda item: item.get("display_order") or 0)
                    if prop.get("semantic_type") in {"date", "timestamp"} and prop["id"] in resolved["columns"]
                ),
                None,
            )
        candidates = []
        if chosen:
            prop = resolved["properties"].get(chosen)
            if prop:
                candidates = [prop]
        elif not activity_only:
            candidates = [
                prop
                for prop in resolved["properties"].values()
                if prop.get("semantic_type") in {"date", "timestamp"} and prop["id"] in resolved["columns"]
            ]
        for prop in candidates:
            col = resolved["columns"].get(prop["id"])
            if not col:
                continue
            raw = row.get(col)
            parsed = parse_source_date(raw)
            entries.append(
                TimelineEntry(
                    occurred_on=parsed.isoformat() if parsed else None,
                    date_unknown=parsed is None,
                    date_property_id=prop["id"],
                    date_property_name=prop["name"],
                    entity_type_id=entity["id"],
                    entity_slug=entity["slug"],
                    entity_name=entity["name"],
                    record_identity=record.record_identity,
                    display_label=record.display_label,
                    summary=record.display_label,
                    dataset_id=record.dataset_id,
                    dataset_version_id=record.dataset_version_id,
                    provenance=record.provenance,
                )
            )

    def _records(self, workspace_id: str, dataset_id: str, version_id: str) -> tuple[str, list[dict[str, Any]] | None]:
        key = (workspace_id, dataset_id, version_id)
        if key not in self._record_cache:
            self._record_cache[key] = self.datasets.try_load_records(workspace_id, dataset_id, version_id)
        return self._record_cache[key]

    def _presentation(self, workspace_id: str, entity_type_id: str) -> EntityPresentationRecord | None:
        return self.session.scalar(
            select(EntityPresentationRecord).where(
                EntityPresentationRecord.workspace_id == workspace_id,
                EntityPresentationRecord.entity_type_id == entity_type_id,
            )
        )

    def _get_segment(self, workspace_id: str, segment_id: str) -> EntitySegmentRecord:
        row = self.session.get(EntitySegmentRecord, segment_id)
        if row is None or row.workspace_id != workspace_id:
            raise SegmentNotFound("Saved segment not found in this workspace.")
        return row

    def _segment_schema(self, row: EntitySegmentRecord, current_revision_id: str | None) -> EntitySegment:
        notes: list[str] = []
        compatible = True
        context = self.ontology.context(row.workspace_id, row.ontology_revision_id)
        entity = next((item for item in context.entities if item.get("id") == row.entity_type_id), None) if context.status == "published" else None
        if entity is None:
            compatible = False
            notes.append("The pinned entity is not present in this published revision.")
        else:
            prop_ids = {item["id"] for item in entity.get("properties") or []}
            filters = (row.filter_json or {}).get("filters") or []
            for item in filters:
                if item.get("property_id") not in prop_ids:
                    compatible = False
                    notes.append("A saved filter property is missing from the pinned revision.")
                    break
            for prop_id in row.visible_property_ids or []:
                if prop_id not in prop_ids:
                    notes.append("A saved visible property is missing from the pinned revision.")
                    compatible = False
                    break
        payload = row.filter_json or {}
        sort = row.sort_json or {}
        return EntitySegment(
            id=row.id,
            workspace_id=row.workspace_id,
            owner_identity_id=row.owner_identity_id,
            slug=row.slug,
            name=row.name,
            description=row.description,
            entity_type_id=row.entity_type_id,
            ontology_revision_id=row.ontology_revision_id,
            current_revision_id=current_revision_id,
            uses_current_revision=row.ontology_revision_id == current_revision_id,
            compatible=compatible,
            compatibility_notes=notes,
            filters=list(payload.get("filters") or []),
            search=payload.get("search"),
            sort_property_id=sort.get("property_id"),
            sort_dir=sort.get("dir") or "asc",
            visible_property_ids=list(row.visible_property_ids or []),
            status=row.status,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _encode_identity(self, value: str) -> str:
        from urllib.parse import quote

        return quote(value, safe="")

    def _member(self, workspace_id: str):
        return self.workspaces.get(workspace_id)

    def _editor(self, workspace_id: str):
        detail = self.workspaces.get(workspace_id)
        if detail.status == "archived":
            raise ArchivedWorkspaceError("Archived workspaces cannot be modified until restored.")
        if ROLE_RANK.get(detail.role or "viewer", 0) < ROLE_RANK["editor"]:
            raise WorkspaceForbidden("Local identity is not authorized for this workspace operation.")
        return detail
