from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    EntityDatasetMappingRecord,
    EntityPropertyRecord,
    EntityTypeRecord,
    MetricDefinitionRecord,
    OntologyRecord,
    OntologyRevisionRecord,
    PropertyMappingRecord,
    RelationshipTypeRecord,
    utcnow,
)
from app.ontology.errors import EntityNotFound, MetricNotFound, OntologyNotFound, RelationshipNotFound, RevisionNotFound


class OntologyRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_ontology(self, workspace_id: str) -> Optional[OntologyRecord]:
        return self.session.scalar(select(OntologyRecord).where(OntologyRecord.workspace_id == workspace_id))

    def require_ontology(self, workspace_id: str) -> OntologyRecord:
        row = self.get_ontology(workspace_id)
        if row is None:
            raise OntologyNotFound("Ontology not found in this workspace.")
        return row

    def add(self, record: object) -> None:
        self.session.add(record)
        self.session.flush()

    def touch(self, ontology: OntologyRecord) -> None:
        ontology.updated_at = utcnow()

    def list_entities(self, ontology_id: str, *, include_archived: bool = False) -> list[EntityTypeRecord]:
        stmt = (
            select(EntityTypeRecord)
            .where(EntityTypeRecord.ontology_id == ontology_id)
            .order_by(EntityTypeRecord.name.asc())
        )
        if not include_archived:
            stmt = stmt.where(EntityTypeRecord.status == "active")
        return list(self.session.scalars(stmt))

    def get_entity(self, workspace_id: str, entity_id: str) -> EntityTypeRecord:
        row = self.session.get(EntityTypeRecord, entity_id)
        if row is None or row.workspace_id != workspace_id:
            raise EntityNotFound("Entity type not found in this workspace.")
        return row

    def get_entity_by_slug(self, ontology_id: str, slug: str) -> Optional[EntityTypeRecord]:
        return self.session.scalar(
            select(EntityTypeRecord).where(EntityTypeRecord.ontology_id == ontology_id, EntityTypeRecord.slug == slug)
        )

    def list_properties(self, entity_type_id: str) -> list[EntityPropertyRecord]:
        stmt = (
            select(EntityPropertyRecord)
            .where(EntityPropertyRecord.entity_type_id == entity_type_id)
            .order_by(EntityPropertyRecord.display_order.asc(), EntityPropertyRecord.name.asc())
        )
        return list(self.session.scalars(stmt))

    def get_property(self, workspace_id: str, property_id: str) -> EntityPropertyRecord:
        row = self.session.get(EntityPropertyRecord, property_id)
        if row is None or row.workspace_id != workspace_id:
            raise EntityNotFound("Entity property not found in this workspace.")
        return row

    def get_mapping(self, entity_type_id: str) -> Optional[EntityDatasetMappingRecord]:
        return self.session.scalar(
            select(EntityDatasetMappingRecord).where(EntityDatasetMappingRecord.entity_type_id == entity_type_id)
        )

    def get_property_mapping(self, property_id: str) -> Optional[PropertyMappingRecord]:
        return self.session.scalar(
            select(PropertyMappingRecord).where(PropertyMappingRecord.entity_property_id == property_id)
        )

    def list_relationships(self, ontology_id: str, *, include_archived: bool = False) -> list[RelationshipTypeRecord]:
        stmt = (
            select(RelationshipTypeRecord)
            .where(RelationshipTypeRecord.ontology_id == ontology_id)
            .order_by(RelationshipTypeRecord.name.asc())
        )
        if not include_archived:
            stmt = stmt.where(RelationshipTypeRecord.status == "active")
        return list(self.session.scalars(stmt))

    def get_relationship(self, workspace_id: str, relationship_id: str) -> RelationshipTypeRecord:
        row = self.session.get(RelationshipTypeRecord, relationship_id)
        if row is None or row.workspace_id != workspace_id:
            raise RelationshipNotFound("Relationship not found in this workspace.")
        return row

    def list_metrics(self, ontology_id: str, *, include_archived: bool = False) -> list[MetricDefinitionRecord]:
        stmt = (
            select(MetricDefinitionRecord)
            .where(MetricDefinitionRecord.ontology_id == ontology_id)
            .order_by(MetricDefinitionRecord.name.asc())
        )
        if not include_archived:
            stmt = stmt.where(MetricDefinitionRecord.status != "archived")
        return list(self.session.scalars(stmt))

    def get_metric(self, workspace_id: str, metric_id: str) -> MetricDefinitionRecord:
        row = self.session.get(MetricDefinitionRecord, metric_id)
        if row is None or row.workspace_id != workspace_id:
            raise MetricNotFound("Metric definition not found in this workspace.")
        return row

    def get_metric_by_slug(self, ontology_id: str, slug: str) -> Optional[MetricDefinitionRecord]:
        return self.session.scalar(
            select(MetricDefinitionRecord).where(
                MetricDefinitionRecord.ontology_id == ontology_id,
                MetricDefinitionRecord.slug == slug,
            )
        )

    def list_revisions(self, ontology_id: str) -> list[OntologyRevisionRecord]:
        stmt = (
            select(OntologyRevisionRecord)
            .where(OntologyRevisionRecord.ontology_id == ontology_id)
            .order_by(OntologyRevisionRecord.revision_number.desc())
        )
        return list(self.session.scalars(stmt))

    def get_revision(self, workspace_id: str, revision_id: str) -> OntologyRevisionRecord:
        row = self.session.get(OntologyRevisionRecord, revision_id)
        if row is None or row.workspace_id != workspace_id:
            raise RevisionNotFound("Ontology revision not found in this workspace.")
        return row

    def next_revision_number(self, ontology_id: str) -> int:
        rows = self.list_revisions(ontology_id)
        return (rows[0].revision_number + 1) if rows else 1
