"""business investigations, evidence snapshots and decision records

Revision ID: 0007_investigations
Revises: 0006_operations
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_investigations"
down_revision: Union[str, Sequence[str], None] = "0006_operations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "investigations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("reference", sa.String(length=24), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("business_question", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("owner_identity", sa.String(length=64), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("outcome_statement", sa.Text(), nullable=True),
        sa.Column("limitations", sa.Text(), nullable=True),
        sa.Column("no_decision_reason", sa.Text(), nullable=True),
        sa.Column("seed_key", sa.String(length=80), nullable=True),
        sa.Column("demonstration", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("workspace_id", "reference", name="uq_investigation_reference"),
        sa.UniqueConstraint("workspace_id", "seed_key", name="uq_investigation_seed"),
    )
    op.create_index("ix_investigations_workspace_id", "investigations", ["workspace_id"])
    op.create_index("ix_investigations_status", "investigations", ["status"])
    op.create_table(
        "investigation_evidence",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("investigation_id", sa.String(length=36), sa.ForeignKey("investigations.id"), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("source_reference", sa.String(length=240), nullable=True),
        sa.Column("provenance", sa.String(length=40), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ontology_revision_id", sa.String(length=36), nullable=True),
        sa.Column("dataset_version_id", sa.String(length=36), nullable=True),
        sa.Column("snapshot_json", sa.JSON(), nullable=False),
        sa.Column("limitations_json", sa.JSON(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("user_provided", sa.Boolean(), nullable=False),
        sa.Column("source_available", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
    )
    op.create_index("ix_investigation_evidence_workspace_id", "investigation_evidence", ["workspace_id"])
    op.create_index("ix_investigation_evidence_investigation_id", "investigation_evidence", ["investigation_id"])
    op.create_table(
        "investigation_hypotheses",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("investigation_id", sa.String(length=36), sa.ForeignKey("investigations.id"), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("supporting_evidence_ids", sa.JSON(), nullable=False),
        sa.Column("contradicting_evidence_ids", sa.JSON(), nullable=False),
        sa.Column("assessment_notes", sa.Text(), nullable=True),
        sa.Column("demonstration", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_investigation_hypotheses_workspace_id", "investigation_hypotheses", ["workspace_id"])
    op.create_index("ix_investigation_hypotheses_investigation_id", "investigation_hypotheses", ["investigation_id"])
    op.create_table(
        "investigation_findings",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("investigation_id", sa.String(length=36), sa.ForeignKey("investigations.id"), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("evidence_ids", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=True),
        sa.Column("assessment", sa.String(length=32), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("demonstration", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_investigation_findings_workspace_id", "investigation_findings", ["workspace_id"])
    op.create_index("ix_investigation_findings_investigation_id", "investigation_findings", ["investigation_id"])
    op.create_table(
        "investigation_decisions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("investigation_id", sa.String(length=36), sa.ForeignKey("investigations.id"), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("alternatives", sa.Text(), nullable=True),
        sa.Column("uncertainty", sa.Text(), nullable=True),
        sa.Column("evidence_ids", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("supersedes_id", sa.String(length=36), nullable=True),
        sa.Column("recorded_by", sa.String(length=64), nullable=False),
        sa.Column("demonstration", sa.Boolean(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_investigation_decisions_workspace_id", "investigation_decisions", ["workspace_id"])
    op.create_index("ix_investigation_decisions_investigation_id", "investigation_decisions", ["investigation_id"])
    op.create_table(
        "investigation_follow_ups",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("investigation_id", sa.String(length=36), sa.ForeignKey("investigations.id"), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("assigned_identity", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_id", sa.String(length=36), nullable=True),
        sa.Column("demonstration", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_investigation_follow_ups_workspace_id", "investigation_follow_ups", ["workspace_id"])
    op.create_index("ix_investigation_follow_ups_investigation_id", "investigation_follow_ups", ["investigation_id"])
    op.create_table(
        "investigation_activity",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("investigation_id", sa.String(length=36), sa.ForeignKey("investigations.id"), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("actor", sa.String(length=64), nullable=False),
        sa.Column("resource_kind", sa.String(length=40), nullable=True),
        sa.Column("resource_id", sa.String(length=80), nullable=True),
        sa.Column("summary", sa.String(length=400), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_investigation_activity_workspace_id", "investigation_activity", ["workspace_id"])
    op.create_index("ix_investigation_activity_investigation_id", "investigation_activity", ["investigation_id"])


def downgrade() -> None:
    op.drop_table("investigation_activity")
    op.drop_table("investigation_follow_ups")
    op.drop_table("investigation_decisions")
    op.drop_table("investigation_findings")
    op.drop_table("investigation_hypotheses")
    op.drop_table("investigation_evidence")
    op.drop_table("investigations")
