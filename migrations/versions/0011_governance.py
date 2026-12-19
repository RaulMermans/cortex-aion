"""action proposals and governance audit

Revision ID: 0011_governance
Revises: 0010_integration_control_plane
Create Date: 2026-12-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0011_governance"
down_revision: Union[str, Sequence[str], None] = "0010_integration_control_plane"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "action_proposals",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("action_id", sa.String(length=80), nullable=False, index=True),
        sa.Column("action_version", sa.String(length=16), nullable=False),
        sa.Column("origin", sa.String(length=32), nullable=False, server_default="user"),
        sa.Column("origin_ref_json", sa.JSON(), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("submitted_revision", sa.Integer(), nullable=True),
        sa.Column("submitted_payload_hash", sa.String(length=64), nullable=True),
        sa.Column("justification", sa.Text(), nullable=False),
        sa.Column("evidence_refs_json", sa.JSON(), nullable=False),
        sa.Column("requester_id", sa.String(length=64), nullable=False),
        sa.Column("risk", sa.String(length=16), nullable=False),
        sa.Column("policy_json", sa.JSON(), nullable=False),
        sa.Column("provider_type", sa.String(length=32), nullable=True),
        sa.Column("connection_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="draft", index=True),
        sa.Column("validation_outcome", sa.String(length=40), nullable=False, server_default="none"),
        sa.Column("validation_json", sa.JSON(), nullable=True),
        sa.Column("validated_revision", sa.Integer(), nullable=True),
        sa.Column("execution_outcome", sa.String(length=24), nullable=True),
        sa.Column("executed_resource_id", sa.String(length=80), nullable=True),
        sa.Column("decision_rationale", sa.Text(), nullable=True),
        sa.Column("decided_by", sa.String(length=64), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("seed_key", sa.String(length=80), nullable=True),
        sa.Column("demonstration", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "seed_key", name="uq_proposal_seed"),
    )
    op.create_table(
        "governance_audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("proposal_id", sa.String(length=36), sa.ForeignKey("action_proposals.id"), nullable=True, index=True),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("action_id", sa.String(length=80), nullable=True),
        sa.Column("summary", sa.String(length=400), nullable=False),
        sa.Column("context_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("governance_audit_events")
    op.drop_table("action_proposals")
