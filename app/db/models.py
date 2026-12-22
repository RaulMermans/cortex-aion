"""Application-state ORM models. Enterprise lakehouse data is never stored here."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class IdentityRecord(Base):
    __tablename__ = "identities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    memberships: Mapped[list[MembershipRecord]] = relationship(back_populates="identity")
    preference: Mapped[Optional[PreferenceRecord]] = relationship(back_populates="identity", uselist=False)


class WorkspaceRecord(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    industry: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", index=True)
    icon: Mapped[str] = mapped_column(String(32), nullable=False, default="building")
    accent_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#f84800")
    short_label: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    configuration_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    configuration_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    seed_key: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    memberships: Mapped[list[MembershipRecord]] = relationship(back_populates="workspace")
    data_sources: Mapped[list["DataSourceRecord"]] = relationship(back_populates="workspace")
    datasets: Mapped[list["DatasetRecord"]] = relationship(back_populates="workspace")
    ontologies: Mapped[list["OntologyRecord"]] = relationship(back_populates="workspace")
    connections: Mapped[list["WorkspaceConnectionRecord"]] = relationship(back_populates="workspace")
    proposals: Mapped[list["ActionProposalRecord"]] = relationship()


class MembershipRecord(Base):
    __tablename__ = "workspace_memberships"
    __table_args__ = (UniqueConstraint("workspace_id", "identity_id", name="uq_membership"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    identity_id: Mapped[str] = mapped_column(ForeignKey("identities.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)

    workspace: Mapped[WorkspaceRecord] = relationship(back_populates="memberships")
    identity: Mapped[IdentityRecord] = relationship(back_populates="memberships")


class PreferenceRecord(Base):
    __tablename__ = "preferences"

    identity_id: Mapped[str] = mapped_column(ForeignKey("identities.id"), primary_key=True)
    preferred_workspace_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("workspaces.id"),
        nullable=True,
    )

    identity: Mapped[IdentityRecord] = relationship(back_populates="preference")


class WorkspaceUserPreferenceRecord(Base):
    """Per-identity workspace display preferences. Not authorization."""

    __tablename__ = "workspace_user_preferences"
    __table_args__ = (UniqueConstraint("workspace_id", "identity_id", name="uq_workspace_user_pref"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    identity_id: Mapped[str] = mapped_column(ForeignKey("identities.id"), nullable=False, index=True)
    preferences_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DataSourceRecord(Base):
    __tablename__ = "data_sources"
    __table_args__ = (UniqueConstraint("workspace_id", "seed_key", name="uq_source_seed"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    configuration_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    configuration_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    seed_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    workspace: Mapped[WorkspaceRecord] = relationship(back_populates="data_sources")
    datasets: Mapped[list["DatasetRecord"]] = relationship(back_populates="source")


class DatasetRecord(Base):
    __tablename__ = "datasets"
    __table_args__ = (
        UniqueConstraint("workspace_id", "slug", name="uq_dataset_slug"),
        UniqueConstraint("workspace_id", "seed_key", name="uq_dataset_seed"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("data_sources.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    format: Mapped[str] = mapped_column(String(24), nullable=False)
    classification: Mapped[str] = mapped_column(String(24), nullable=False, default="internal")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", index=True)
    current_version_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    seed_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    workspace: Mapped[WorkspaceRecord] = relationship(back_populates="datasets")
    source: Mapped[DataSourceRecord] = relationship(back_populates="datasets")
    versions: Mapped[list["DatasetVersionRecord"]] = relationship(
        back_populates="dataset",
        foreign_keys="DatasetVersionRecord.dataset_id",
    )


class DatasetVersionRecord(Base):
    __tablename__ = "dataset_versions"
    __table_args__ = (UniqueConstraint("dataset_id", "version_number", name="uq_dataset_version_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    row_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    column_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    storage_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    storage_key: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    original_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    provenance_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    provenance_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    validation_status: Mapped[str] = mapped_column(String(24), nullable=False, default="accepted")
    availability: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    dataset: Mapped[DatasetRecord] = relationship(back_populates="versions", foreign_keys=[dataset_id])
    columns: Mapped[list["DatasetColumnRecord"]] = relationship(back_populates="version")


class DatasetColumnRecord(Base):
    __tablename__ = "dataset_columns"
    __table_args__ = (UniqueConstraint("version_id", "name", name="uq_version_column_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False, index=True)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    original_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    inferred_type: Mapped[str] = mapped_column(String(24), nullable=False)
    inference_origin: Mapped[str] = mapped_column(String(32), nullable=False)
    nullable: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    potential_identifier: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    inference_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    inference_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    version: Mapped[DatasetVersionRecord] = relationship(back_populates="columns")


class DataProfileRecord(Base):
    __tablename__ = "data_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    scope: Mapped[str] = mapped_column(String(24), nullable=False, default="full")
    statistics_kind: Mapped[str] = mapped_column(String(24), nullable=False, default="exact")
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    row_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    column_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    missing_value_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duplicate_row_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class DataContractRecord(Base):
    __tablename__ = "data_contracts"
    __table_args__ = (UniqueConstraint("dataset_id", "name", "revision", name="uq_contract_revision"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    rules_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DataContractValidationRecord(Base):
    __tablename__ = "data_contract_validations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    contract_id: Mapped[str] = mapped_column(ForeignKey("data_contracts.id"), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False, index=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    results_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class OntologyRecord(Base):
    __tablename__ = "ontologies"
    __table_args__ = (UniqueConstraint("workspace_id", name="uq_ontology_workspace"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    current_revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_revision_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    seed_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    workspace: Mapped[WorkspaceRecord] = relationship(back_populates="ontologies")
    entity_types: Mapped[list["EntityTypeRecord"]] = relationship(back_populates="ontology")
    revisions: Mapped[list["OntologyRevisionRecord"]] = relationship(back_populates="ontology")


class EntityTypeRecord(Base):
    __tablename__ = "ontology_entity_types"
    __table_args__ = (UniqueConstraint("ontology_id", "slug", name="uq_entity_slug"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    ontology_id: Mapped[str] = mapped_column(ForeignKey("ontologies.id"), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    plural_name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    icon: Mapped[str] = mapped_column(String(32), nullable=False, default="layers")
    identity_property_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    identity_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    ontology: Mapped[OntologyRecord] = relationship(back_populates="entity_types")
    properties: Mapped[list["EntityPropertyRecord"]] = relationship(back_populates="entity_type")
    dataset_mapping: Mapped[Optional["EntityDatasetMappingRecord"]] = relationship(
        back_populates="entity_type",
        uselist=False,
    )


class EntityPropertyRecord(Base):
    __tablename__ = "ontology_entity_properties"
    __table_args__ = (UniqueConstraint("entity_type_id", "slug", name="uq_property_slug"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    entity_type_id: Mapped[str] = mapped_column(ForeignKey("ontology_entity_types.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    semantic_type: Mapped[str] = mapped_column(String(32), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_identifier: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    entity_type: Mapped[EntityTypeRecord] = relationship(back_populates="properties")
    mapping: Mapped[Optional["PropertyMappingRecord"]] = relationship(back_populates="entity_property", uselist=False)


class EntityDatasetMappingRecord(Base):
    __tablename__ = "ontology_entity_dataset_mappings"
    __table_args__ = (UniqueConstraint("entity_type_id", name="uq_entity_dataset"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    entity_type_id: Mapped[str] = mapped_column(ForeignKey("ontology_entity_types.id"), nullable=False)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    dataset_version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    mapping_status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    entity_type: Mapped[EntityTypeRecord] = relationship(back_populates="dataset_mapping")


class PropertyMappingRecord(Base):
    __tablename__ = "ontology_property_mappings"
    __table_args__ = (UniqueConstraint("entity_property_id", name="uq_property_mapping"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    entity_property_id: Mapped[str] = mapped_column(ForeignKey("ontology_entity_properties.id"), nullable=False)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    dataset_version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.id"), nullable=False)
    column_id: Mapped[str] = mapped_column(ForeignKey("dataset_columns.id"), nullable=False)
    mapping_status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")

    entity_property: Mapped[EntityPropertyRecord] = relationship(back_populates="mapping")


class RelationshipTypeRecord(Base):
    __tablename__ = "ontology_relationship_types"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    ontology_id: Mapped[str] = mapped_column(ForeignKey("ontologies.id"), nullable=False, index=True)
    source_entity_type_id: Mapped[str] = mapped_column(ForeignKey("ontology_entity_types.id"), nullable=False)
    target_entity_type_id: Mapped[str] = mapped_column(ForeignKey("ontology_entity_types.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    inverse_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    cardinality: Mapped[str] = mapped_column(String(24), nullable=False)
    source_property_id: Mapped[str] = mapped_column(ForeignKey("ontology_entity_properties.id"), nullable=False)
    target_property_id: Mapped[str] = mapped_column(ForeignKey("ontology_entity_properties.id"), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    validation_status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MetricDefinitionRecord(Base):
    __tablename__ = "ontology_metric_definitions"
    __table_args__ = (UniqueConstraint("ontology_id", "slug", name="uq_metric_slug"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    ontology_id: Mapped[str] = mapped_column(ForeignKey("ontologies.id"), nullable=False, index=True)
    entity_type_id: Mapped[str] = mapped_column(ForeignKey("ontology_entity_types.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    aggregation: Mapped[str] = mapped_column(String(24), nullable=False)
    measure_property_id: Mapped[Optional[str]] = mapped_column(ForeignKey("ontology_entity_properties.id"), nullable=True)
    filters_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    unit: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    currency_property_id: Mapped[Optional[str]] = mapped_column(ForeignKey("ontology_entity_properties.id"), nullable=True)
    null_treatment: Mapped[str] = mapped_column(String(24), nullable=False, default="skip")
    definition_status: Mapped[str] = mapped_column(String(24), nullable=False, default="executable")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    validation_status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class OntologyRevisionRecord(Base):
    __tablename__ = "ontology_revisions"
    __table_args__ = (UniqueConstraint("ontology_id", "revision_number", name="uq_ontology_revision"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    ontology_id: Mapped[str] = mapped_column(ForeignKey("ontologies.id"), nullable=False, index=True)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    validation_status: Mapped[str] = mapped_column(String(40), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    published_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    ontology: Mapped[OntologyRecord] = relationship(back_populates="revisions")


class AnalyticalViewRecord(Base):
    __tablename__ = "analytical_views"
    __table_args__ = (UniqueConstraint("workspace_id", "slug", name="uq_analytical_view_slug"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    owner_identity_id: Mapped[str] = mapped_column(ForeignKey("identities.id"), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metric_id: Mapped[str] = mapped_column(String(36), nullable=False)
    ontology_revision_id: Mapped[str] = mapped_column(String(36), nullable=False)
    query_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    chart_type: Mapped[str] = mapped_column(String(32), nullable=False, default="kpi")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EntityPresentationRecord(Base):
    """Application display preferences. Not a copy of enterprise records."""

    __tablename__ = "entity_presentations"
    __table_args__ = (UniqueConstraint("workspace_id", "entity_type_id", name="uq_entity_presentation"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    entity_type_id: Mapped[str] = mapped_column(String(36), nullable=False)
    display_property_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    activity_date_property_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EntitySegmentRecord(Base):
    """Saved entity query configuration. Does not store source records."""

    __tablename__ = "entity_segments"
    __table_args__ = (UniqueConstraint("workspace_id", "slug", name="uq_entity_segment_slug"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    owner_identity_id: Mapped[str] = mapped_column(ForeignKey("identities.id"), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    entity_type_id: Mapped[str] = mapped_column(String(36), nullable=False)
    ontology_revision_id: Mapped[str] = mapped_column(String(36), nullable=False)
    filter_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    sort_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    visible_property_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PipelineDefinitionRecord(Base):
    """Application catalog of known operational processes. Does not grant execution rights."""

    __tablename__ = "pipeline_definitions"
    __table_args__ = (UniqueConstraint("workspace_id", "seed_key", name="uq_pipeline_seed"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    provider_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    external_reference: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    source_assets_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    output_assets_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    topology_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    provenance_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    provenance_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", index=True)
    seed_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class PipelineRunRecord(Base):
    __tablename__ = "pipeline_runs"
    __table_args__ = (UniqueConstraint("workspace_id", "run_key", name="uq_pipeline_run_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    pipeline_id: Mapped[str] = mapped_column(ForeignKey("pipeline_definitions.id"), nullable=False, index=True)
    run_key: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    stages_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    input_stats_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    output_stats_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    quality_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    limitations_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    provenance_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    provenance_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    source_reference: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class OperationalObservationRecord(Base):
    __tablename__ = "operational_observations"
    __table_args__ = (UniqueConstraint("workspace_id", "seed_key", name="uq_observation_seed"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    resource_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    provenance_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    evidence_reference: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    seed_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FreshnessPolicyRecord(Base):
    __tablename__ = "freshness_policies"
    __table_args__ = (UniqueConstraint("workspace_id", "dataset_id", name="uq_freshness_dataset"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), nullable=False, index=True)
    basis: Mapped[str] = mapped_column(String(40), nullable=False)
    expected_interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    warning_threshold_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class OperationalAlertAckRecord(Base):
    """Acknowledgement of a derived operational alert. Does not resolve the condition."""

    __tablename__ = "operational_alert_acks"
    __table_args__ = (UniqueConstraint("workspace_id", "alert_id", name="uq_alert_ack"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    alert_id: Mapped[str] = mapped_column(String(80), nullable=False)
    acknowledged_by: Mapped[str] = mapped_column(String(64), nullable=False)
    acknowledged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class InvestigationRecord(Base):
    """Workspace-scoped investigation. Resolution is a documented outcome, not an operational fix."""

    __tablename__ = "investigations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "reference", name="uq_investigation_reference"),
        UniqueConstraint("workspace_id", "seed_key", name="uq_investigation_seed"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    reference: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    business_question: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open", index=True)
    owner_identity: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome_statement: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    limitations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    no_decision_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    seed_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    demonstration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class EvidenceItemRecord(Base):
    """Immutable evidence snapshot. Capture contents are not recalculated."""

    __tablename__ = "investigation_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    source_reference: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    provenance: Mapped[str] = mapped_column(String(40), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    observed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    evaluated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ontology_revision_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    dataset_version_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    limitations_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_provided: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)


class HypothesisRecord(Base):
    __tablename__ = "investigation_hypotheses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), nullable=False, index=True)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="proposed")
    supporting_evidence_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    contradicting_evidence_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    assessment_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    demonstration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FindingRecord(Base):
    __tablename__ = "investigation_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), nullable=False, index=True)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    limitations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assessment: Mapped[str] = mapped_column(String(32), nullable=False, default="interpretation")
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    demonstration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DecisionRecord(Base):
    """Application-level decision record. Does not authorize or execute an action."""

    __tablename__ = "investigation_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), nullable=False, index=True)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    alternatives: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    uncertainty: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="proposed")
    supersedes_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    recorded_by: Mapped[str] = mapped_column(String(64), nullable=False)
    demonstration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FollowUpRecord(Base):
    """Lightweight follow-up. Completing it does not prove an external action occurred."""

    __tablename__ = "investigation_follow_ups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_identity: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    due_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    demonstration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class InvestigationActivityRecord(Base):
    """Append-only application activity. Not a compliance audit log."""

    __tablename__ = "investigation_activity"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_kind: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    resource_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    summary: Mapped[str] = mapped_column(String(400), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ConversationRecord(Base):
    """Application-owned conversation transcript. Foundry runtime state is separate."""

    __tablename__ = "agent_conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    owner_identity: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    provider_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="foundry_unavailable")
    external_conversation_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    external_response_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ConversationMessageRecord(Base):
    __tablename__ = "agent_conversation_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("agent_conversations.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(24), nullable=False, default="stored")
    turn_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    external_message_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    citations_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AgentTurnRecord(Base):
    __tablename__ = "agent_turns"
    __table_args__ = (
        Index("uq_agent_turn_idempotency", "conversation_id", "idempotency_key", unique=True),
        Index(
            "uq_agent_turn_open",
            "conversation_id",
            unique=True,
            sqlite_where=text("status IN ('created', 'awaiting_provider', 'processing')"),
            postgresql_where=text("status IN ('created', 'awaiting_provider', 'processing')"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("agent_conversations.id"), nullable=False, index=True)
    user_message_id: Mapped[str] = mapped_column(ForeignKey("agent_conversation_messages.id"), nullable=False)
    context_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    provider_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="created")
    harness_scenario: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentExecutionEventRecord(Base):
    __tablename__ = "agent_execution_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    turn_id: Mapped[str] = mapped_column(ForeignKey("agent_turns.id"), nullable=False, index=True)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    tool_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="recorded")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class OperatorBindingRecord(Base):
    """Operator-owned trusted endpoints. Secrets are never stored here."""

    __tablename__ = "operator_bindings"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(32), nullable=False)
    capabilities_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    eligible_resources_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    compute_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    origin: Mapped[str] = mapped_column(String(24), nullable=False, default="builtin")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class WorkspaceConnectionRecord(Base):
    __tablename__ = "workspace_connections"
    __table_args__ = (UniqueConstraint("workspace_id", "seed_key", name="uq_connection_seed"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    binding_id: Mapped[str] = mapped_column(ForeignKey("operator_bindings.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(32), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    agent_access: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    capabilities_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    authorized_resources_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    max_duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=8_000)
    max_result_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=65_536)
    max_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    configuration_revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    configuration_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    last_verification_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    last_success_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    last_failure_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    seed_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    workspace: Mapped[WorkspaceRecord] = relationship(back_populates="connections")
    observations: Mapped[list["ConnectionObservationRecord"]] = relationship(back_populates="connection")
    audits: Mapped[list["ConnectionAuditRecord"]] = relationship(back_populates="connection")


class ConnectionObservationRecord(Base):
    __tablename__ = "connection_observations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    connection_id: Mapped[str] = mapped_column(ForeignKey("workspace_connections.id"), nullable=False, index=True)
    capability: Mapped[str] = mapped_column(String(40), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    failure_category: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    stale_after_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=86_400)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    connection: Mapped[WorkspaceConnectionRecord] = relationship(back_populates="observations")


class ConnectionAuditRecord(Base):
    __tablename__ = "connection_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    connection_id: Mapped[Optional[str]] = mapped_column(ForeignKey("workspace_connections.id"), nullable=True, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    capability: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    failure_category: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    evidence_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    connection: Mapped[Optional[WorkspaceConnectionRecord]] = relationship(back_populates="audits")


class ActionProposalRecord(Base):
    """Workspace-scoped action proposal. Approval is not Azure execution."""

    __tablename__ = "action_proposals"
    __table_args__ = (UniqueConstraint("workspace_id", "seed_key", name="uq_proposal_seed"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    action_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    action_version: Mapped[str] = mapped_column(String(16), nullable=False)
    origin: Mapped[str] = mapped_column(String(32), nullable=False, default="user")
    origin_ref_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    submitted_revision: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    submitted_payload_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_refs_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    requester_id: Mapped[str] = mapped_column(String(64), nullable=False)
    risk: Mapped[str] = mapped_column(String(16), nullable=False)
    policy_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    provider_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    connection_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft", index=True)
    validation_outcome: Mapped[str] = mapped_column(String(40), nullable=False, default="none")
    validation_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    validated_revision: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    execution_outcome: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    executed_resource_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    decision_rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    seed_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    demonstration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class GovernanceAuditRecord(Base):
    """Append-only governance events. Secrets must never be stored here."""

    __tablename__ = "governance_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    proposal_id: Mapped[Optional[str]] = mapped_column(ForeignKey("action_proposals.id"), nullable=True, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    action_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    summary: Mapped[str] = mapped_column(String(400), nullable=False)
    context_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
