"""data hub metadata tables

Revision ID: 0002_data_hub
Revises: 0001_workspace_engine
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_data_hub"
down_revision: Union[str, Sequence[str], None] = "0001_workspace_engine"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "data_sources",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("provider_kind", sa.String(length=32), nullable=False),
        sa.Column("configuration_version", sa.Integer(), nullable=False),
        sa.Column("configuration_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("seed_key", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "seed_key", name="uq_source_seed"),
    )
    op.create_index("ix_data_sources_workspace_id", "data_sources", ["workspace_id"])
    op.create_table(
        "datasets",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("source_id", sa.String(length=36), sa.ForeignKey("data_sources.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("format", sa.String(length=24), nullable=False),
        sa.Column("classification", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("current_version_id", sa.String(length=36), nullable=True),
        sa.Column("seed_key", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("workspace_id", "slug", name="uq_dataset_slug"),
        sa.UniqueConstraint("workspace_id", "seed_key", name="uq_dataset_seed"),
    )
    op.create_index("ix_datasets_workspace_id", "datasets", ["workspace_id"])
    op.create_index("ix_datasets_source_id", "datasets", ["source_id"])
    op.create_index("ix_datasets_status", "datasets", ["status"])
    op.create_table(
        "dataset_versions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("dataset_id", sa.String(length=36), sa.ForeignKey("datasets.id"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("column_count", sa.Integer(), nullable=True),
        sa.Column("storage_kind", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.String(length=36), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("provenance_kind", sa.String(length=40), nullable=False),
        sa.Column("provenance_json", sa.JSON(), nullable=False),
        sa.Column("validation_status", sa.String(length=24), nullable=False),
        sa.Column("availability", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("dataset_id", "version_number", name="uq_dataset_version_number"),
    )
    op.create_index("ix_dataset_versions_workspace_id", "dataset_versions", ["workspace_id"])
    op.create_index("ix_dataset_versions_dataset_id", "dataset_versions", ["dataset_id"])
    op.create_table(
        "dataset_columns",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("version_id", sa.String(length=36), sa.ForeignKey("dataset_versions.id"), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("original_type", sa.String(length=80), nullable=True),
        sa.Column("inferred_type", sa.String(length=24), nullable=False),
        sa.Column("inference_origin", sa.String(length=32), nullable=False),
        sa.Column("nullable", sa.Boolean(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("potential_identifier", sa.Boolean(), nullable=False),
        sa.Column("inference_confidence", sa.Float(), nullable=True),
        sa.Column("inference_notes", sa.Text(), nullable=True),
        sa.UniqueConstraint("version_id", "name", name="uq_version_column_name"),
    )
    op.create_index("ix_dataset_columns_workspace_id", "dataset_columns", ["workspace_id"])
    op.create_index("ix_dataset_columns_version_id", "dataset_columns", ["version_id"])
    op.create_table(
        "data_profiles",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("dataset_id", sa.String(length=36), sa.ForeignKey("datasets.id"), nullable=False),
        sa.Column("version_id", sa.String(length=36), sa.ForeignKey("dataset_versions.id"), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("scope", sa.String(length=24), nullable=False),
        sa.Column("statistics_kind", sa.String(length=24), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("column_count", sa.Integer(), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("missing_value_count", sa.Integer(), nullable=True),
        sa.Column("duplicate_row_count", sa.Integer(), nullable=True),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.UniqueConstraint("version_id", name="uq_profile_version"),
    )
    op.create_index("ix_data_profiles_workspace_id", "data_profiles", ["workspace_id"])
    op.create_index("ix_data_profiles_dataset_id", "data_profiles", ["dataset_id"])
    op.create_table(
        "data_contracts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("dataset_id", sa.String(length=36), sa.ForeignKey("datasets.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("rules_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("dataset_id", "name", "revision", name="uq_contract_revision"),
    )
    op.create_index("ix_data_contracts_workspace_id", "data_contracts", ["workspace_id"])
    op.create_index("ix_data_contracts_dataset_id", "data_contracts", ["dataset_id"])
    op.create_table(
        "data_contract_validations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("contract_id", sa.String(length=36), sa.ForeignKey("data_contracts.id"), nullable=False),
        sa.Column("version_id", sa.String(length=36), sa.ForeignKey("dataset_versions.id"), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("results_json", sa.JSON(), nullable=False),
    )
    op.create_index("ix_data_contract_validations_workspace_id", "data_contract_validations", ["workspace_id"])
    op.create_index("ix_data_contract_validations_contract_id", "data_contract_validations", ["contract_id"])
    op.create_index("ix_data_contract_validations_version_id", "data_contract_validations", ["version_id"])


def downgrade() -> None:
    op.drop_table("data_contract_validations")
    op.drop_table("data_contracts")
    op.drop_table("data_profiles")
    op.drop_table("dataset_columns")
    op.drop_table("dataset_versions")
    op.drop_table("datasets")
    op.drop_table("data_sources")
