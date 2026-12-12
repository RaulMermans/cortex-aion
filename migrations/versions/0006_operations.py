"""data operations catalog, runs, observations, freshness and alert acks

Revision ID: 0006_operations
Revises: 0005_entities
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_operations"
down_revision: Union[str, Sequence[str], None] = "0005_entities"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pipeline_definitions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("provider_kind", sa.String(length=40), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("external_reference", sa.String(length=240), nullable=True),
        sa.Column("source_assets_json", sa.JSON(), nullable=False),
        sa.Column("output_assets_json", sa.JSON(), nullable=False),
        sa.Column("topology_json", sa.JSON(), nullable=False),
        sa.Column("provenance_kind", sa.String(length=40), nullable=False),
        sa.Column("provenance_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("seed_key", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("workspace_id", "seed_key", name="uq_pipeline_seed"),
    )
    op.create_index("ix_pipeline_definitions_workspace_id", "pipeline_definitions", ["workspace_id"])
    op.create_index("ix_pipeline_definitions_status", "pipeline_definitions", ["status"])
    op.create_table(
        "pipeline_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("pipeline_id", sa.String(length=36), sa.ForeignKey("pipeline_definitions.id"), nullable=False),
        sa.Column("run_key", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("stages_json", sa.JSON(), nullable=False),
        sa.Column("input_stats_json", sa.JSON(), nullable=False),
        sa.Column("output_stats_json", sa.JSON(), nullable=False),
        sa.Column("quality_json", sa.JSON(), nullable=False),
        sa.Column("limitations_json", sa.JSON(), nullable=False),
        sa.Column("provenance_kind", sa.String(length=40), nullable=False),
        sa.Column("provenance_json", sa.JSON(), nullable=False),
        sa.Column("source_reference", sa.String(length=240), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "run_key", name="uq_pipeline_run_key"),
    )
    op.create_index("ix_pipeline_runs_workspace_id", "pipeline_runs", ["workspace_id"])
    op.create_index("ix_pipeline_runs_pipeline_id", "pipeline_runs", ["pipeline_id"])
    op.create_table(
        "operational_observations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("resource_kind", sa.String(length=40), nullable=False),
        sa.Column("resource_id", sa.String(length=80), nullable=True),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("value_json", sa.JSON(), nullable=False),
        sa.Column("provenance_kind", sa.String(length=40), nullable=False),
        sa.Column("evidence_reference", sa.String(length=240), nullable=True),
        sa.Column("seed_key", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "seed_key", name="uq_observation_seed"),
    )
    op.create_index("ix_operational_observations_workspace_id", "operational_observations", ["workspace_id"])
    op.create_table(
        "freshness_policies",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("dataset_id", sa.String(length=36), sa.ForeignKey("datasets.id"), nullable=False),
        sa.Column("basis", sa.String(length=40), nullable=False),
        sa.Column("expected_interval_seconds", sa.Integer(), nullable=False),
        sa.Column("warning_threshold_seconds", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "dataset_id", name="uq_freshness_dataset"),
    )
    op.create_index("ix_freshness_policies_workspace_id", "freshness_policies", ["workspace_id"])
    op.create_index("ix_freshness_policies_dataset_id", "freshness_policies", ["dataset_id"])
    op.create_table(
        "operational_alert_acks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("alert_id", sa.String(length=80), nullable=False),
        sa.Column("acknowledged_by", sa.String(length=64), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.UniqueConstraint("workspace_id", "alert_id", name="uq_alert_ack"),
    )
    op.create_index("ix_operational_alert_acks_workspace_id", "operational_alert_acks", ["workspace_id"])


def downgrade() -> None:
    op.drop_index("ix_operational_alert_acks_workspace_id", table_name="operational_alert_acks")
    op.drop_table("operational_alert_acks")
    op.drop_index("ix_freshness_policies_dataset_id", table_name="freshness_policies")
    op.drop_index("ix_freshness_policies_workspace_id", table_name="freshness_policies")
    op.drop_table("freshness_policies")
    op.drop_index("ix_operational_observations_workspace_id", table_name="operational_observations")
    op.drop_table("operational_observations")
    op.drop_index("ix_pipeline_runs_pipeline_id", table_name="pipeline_runs")
    op.drop_index("ix_pipeline_runs_workspace_id", table_name="pipeline_runs")
    op.drop_table("pipeline_runs")
    op.drop_index("ix_pipeline_definitions_status", table_name="pipeline_definitions")
    op.drop_index("ix_pipeline_definitions_workspace_id", table_name="pipeline_definitions")
    op.drop_table("pipeline_definitions")
