"""Application-state ORM models. Enterprise lakehouse data is never stored here."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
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
    accent_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#0f766e")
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
