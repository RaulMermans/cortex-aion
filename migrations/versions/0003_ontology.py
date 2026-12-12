"""workspace-scoped business ontology

Revision ID: 0003_ontology
Revises: 0002_data_hub
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_ontology"
down_revision: Union[str, Sequence[str], None] = "0002_data_hub"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ontologies",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("current_revision", sa.Integer(), nullable=False),
        sa.Column("current_revision_id", sa.String(length=36), nullable=True),
        sa.Column("seed_key", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", name="uq_ontology_workspace"),
    )
    op.create_index("ix_ontologies_workspace_id", "ontologies", ["workspace_id"])
    op.create_table(
        "ontology_entity_types",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("ontology_id", sa.String(length=36), sa.ForeignKey("ontologies.id"), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("plural_name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon", sa.String(length=32), nullable=False),
        sa.Column("identity_property_id", sa.String(length=36), nullable=True),
        sa.Column("identity_confirmed", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("ontology_id", "slug", name="uq_entity_slug"),
    )
    op.create_index("ix_ontology_entity_types_workspace_id", "ontology_entity_types", ["workspace_id"])
    op.create_index("ix_ontology_entity_types_ontology_id", "ontology_entity_types", ["ontology_id"])
    op.create_table(
        "ontology_entity_properties",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("entity_type_id", sa.String(length=36), sa.ForeignKey("ontology_entity_types.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("semantic_type", sa.String(length=32), nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False),
        sa.Column("is_identifier", sa.Boolean(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.UniqueConstraint("entity_type_id", "slug", name="uq_property_slug"),
    )
    op.create_index("ix_ontology_entity_properties_workspace_id", "ontology_entity_properties", ["workspace_id"])
    op.create_index("ix_ontology_entity_properties_entity_type_id", "ontology_entity_properties", ["entity_type_id"])
    op.create_table(
        "ontology_entity_dataset_mappings",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("entity_type_id", sa.String(length=36), sa.ForeignKey("ontology_entity_types.id"), nullable=False),
        sa.Column("dataset_id", sa.String(length=36), sa.ForeignKey("datasets.id"), nullable=False),
        sa.Column("dataset_version_id", sa.String(length=36), sa.ForeignKey("dataset_versions.id"), nullable=False),
        sa.Column("mapping_status", sa.String(length=40), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("entity_type_id", name="uq_entity_dataset"),
    )
    op.create_index("ix_ontology_entity_dataset_mappings_workspace_id", "ontology_entity_dataset_mappings", ["workspace_id"])
    op.create_table(
        "ontology_property_mappings",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("entity_property_id", sa.String(length=36), sa.ForeignKey("ontology_entity_properties.id"), nullable=False),
        sa.Column("dataset_id", sa.String(length=36), sa.ForeignKey("datasets.id"), nullable=False),
        sa.Column("dataset_version_id", sa.String(length=36), sa.ForeignKey("dataset_versions.id"), nullable=False),
        sa.Column("column_id", sa.String(length=36), sa.ForeignKey("dataset_columns.id"), nullable=False),
        sa.Column("mapping_status", sa.String(length=40), nullable=False),
        sa.UniqueConstraint("entity_property_id", name="uq_property_mapping"),
    )
    op.create_index("ix_ontology_property_mappings_workspace_id", "ontology_property_mappings", ["workspace_id"])
    op.create_table(
        "ontology_relationship_types",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("ontology_id", sa.String(length=36), sa.ForeignKey("ontologies.id"), nullable=False),
        sa.Column("source_entity_type_id", sa.String(length=36), sa.ForeignKey("ontology_entity_types.id"), nullable=False),
        sa.Column("target_entity_type_id", sa.String(length=36), sa.ForeignKey("ontology_entity_types.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("inverse_name", sa.String(length=160), nullable=True),
        sa.Column("cardinality", sa.String(length=24), nullable=False),
        sa.Column("source_property_id", sa.String(length=36), sa.ForeignKey("ontology_entity_properties.id"), nullable=False),
        sa.Column("target_property_id", sa.String(length=36), sa.ForeignKey("ontology_entity_properties.id"), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("validation_status", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ontology_relationship_types_workspace_id", "ontology_relationship_types", ["workspace_id"])
    op.create_index("ix_ontology_relationship_types_ontology_id", "ontology_relationship_types", ["ontology_id"])
    op.create_table(
        "ontology_metric_definitions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("ontology_id", sa.String(length=36), sa.ForeignKey("ontologies.id"), nullable=False),
        sa.Column("entity_type_id", sa.String(length=36), sa.ForeignKey("ontology_entity_types.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("aggregation", sa.String(length=24), nullable=False),
        sa.Column("measure_property_id", sa.String(length=36), sa.ForeignKey("ontology_entity_properties.id"), nullable=True),
        sa.Column("filters_json", sa.JSON(), nullable=False),
        sa.Column("unit", sa.String(length=40), nullable=True),
        sa.Column("currency_property_id", sa.String(length=36), sa.ForeignKey("ontology_entity_properties.id"), nullable=True),
        sa.Column("null_treatment", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("validation_status", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("ontology_id", "slug", name="uq_metric_slug"),
    )
    op.create_index("ix_ontology_metric_definitions_workspace_id", "ontology_metric_definitions", ["workspace_id"])
    op.create_index("ix_ontology_metric_definitions_ontology_id", "ontology_metric_definitions", ["ontology_id"])
    op.create_table(
        "ontology_revisions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("ontology_id", sa.String(length=36), sa.ForeignKey("ontologies.id"), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("snapshot_json", sa.JSON(), nullable=False),
        sa.Column("validation_status", sa.String(length=40), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("published_by", sa.String(length=64), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("ontology_id", "revision_number", name="uq_ontology_revision"),
    )
    op.create_index("ix_ontology_revisions_workspace_id", "ontology_revisions", ["workspace_id"])
    op.create_index("ix_ontology_revisions_ontology_id", "ontology_revisions", ["ontology_id"])


def downgrade() -> None:
    op.drop_table("ontology_revisions")
    op.drop_table("ontology_metric_definitions")
    op.drop_table("ontology_relationship_types")
    op.drop_table("ontology_property_mappings")
    op.drop_table("ontology_entity_dataset_mappings")
    op.drop_table("ontology_entity_properties")
    op.drop_table("ontology_entity_types")
    op.drop_table("ontologies")
