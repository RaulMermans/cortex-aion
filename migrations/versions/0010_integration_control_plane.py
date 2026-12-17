"""workspace connection registry and operator bindings

Revision ID: 0010_integration_control_plane
Revises: 0009_agent_tool_transport
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_integration_control_plane"
down_revision: Union[str, Sequence[str], None] = "0009_agent_tool_transport"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "operator_bindings",
        sa.Column("id", sa.String(length=80), primary_key=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("provider_type", sa.String(length=32), nullable=False),
        sa.Column("capabilities_json", sa.JSON(), nullable=False),
        sa.Column("eligible_resources_json", sa.JSON(), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("compute_sensitive", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("origin", sa.String(length=24), nullable=False, server_default="builtin"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "workspace_connections",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("binding_id", sa.String(length=80), sa.ForeignKey("operator_bindings.id"), nullable=False, index=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("provider_type", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("agent_access", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("capabilities_json", sa.JSON(), nullable=False),
        sa.Column("authorized_resources_json", sa.JSON(), nullable=False),
        sa.Column("max_duration_ms", sa.Integer(), nullable=False, server_default="8000"),
        sa.Column("max_result_bytes", sa.Integer(), nullable=False, server_default="65536"),
        sa.Column("max_rows", sa.Integer(), nullable=False, server_default="200"),
        sa.Column("configuration_revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("configuration_json", sa.JSON(), nullable=False),
        sa.Column("last_verification_json", sa.JSON(), nullable=True),
        sa.Column("last_success_json", sa.JSON(), nullable=True),
        sa.Column("last_failure_json", sa.JSON(), nullable=True),
        sa.Column("seed_key", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=True),
        sa.UniqueConstraint("workspace_id", "seed_key", name="uq_connection_seed"),
    )
    op.create_table(
        "connection_observations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("connection_id", sa.String(length=36), sa.ForeignKey("workspace_connections.id"), nullable=False, index=True),
        sa.Column("capability", sa.String(length=40), nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("failure_category", sa.String(length=40), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("stale_after_seconds", sa.Integer(), nullable=False, server_default="86400"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("evidence_ref", sa.String(length=120), nullable=True),
    )
    op.create_table(
        "connection_audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("connection_id", sa.String(length=36), sa.ForeignKey("workspace_connections.id"), nullable=True, index=True),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("capability", sa.String(length=40), nullable=True),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("failure_category", sa.String(length=40), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("evidence_ref", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("connection_audit_events")
    op.drop_table("connection_observations")
    op.drop_table("workspace_connections")
    op.drop_table("operator_bindings")
