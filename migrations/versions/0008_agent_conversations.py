"""application conversations, agent turns and execution events

Revision ID: 0008_agent_conversations
Revises: 0007_investigations
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_agent_conversations"
down_revision: Union[str, Sequence[str], None] = "0007_investigations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_conversations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("owner_identity", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("provider_mode", sa.String(length=32), nullable=False),
        sa.Column("external_conversation_ref", sa.String(length=120), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_conversations_workspace_id", "agent_conversations", ["workspace_id"])
    op.create_index("ix_agent_conversations_owner_identity", "agent_conversations", ["owner_identity"])
    op.create_table(
        "agent_conversation_messages",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), sa.ForeignKey("agent_conversations.id"), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("delivery_status", sa.String(length=24), nullable=False),
        sa.Column("turn_id", sa.String(length=36), nullable=True),
        sa.Column("external_message_ref", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_conversation_messages_workspace_id", "agent_conversation_messages", ["workspace_id"])
    op.create_index("ix_agent_conversation_messages_conversation_id", "agent_conversation_messages", ["conversation_id"])
    op.create_index("ix_agent_conversation_messages_turn_id", "agent_conversation_messages", ["turn_id"])
    op.create_table(
        "agent_turns",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), sa.ForeignKey("agent_conversations.id"), nullable=False),
        sa.Column("user_message_id", sa.String(length=36), sa.ForeignKey("agent_conversation_messages.id"), nullable=False),
        sa.Column("context_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("provider_mode", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("harness_scenario", sa.String(length=64), nullable=True),
        sa.Column("idempotency_key", sa.String(length=80), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_agent_turns_workspace_id", "agent_turns", ["workspace_id"])
    op.create_index("ix_agent_turns_conversation_id", "agent_turns", ["conversation_id"])
    op.create_table(
        "agent_execution_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("turn_id", sa.String(length=36), sa.ForeignKey("agent_turns.id"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("tool_name", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_execution_events_workspace_id", "agent_execution_events", ["workspace_id"])
    op.create_index("ix_agent_execution_events_turn_id", "agent_execution_events", ["turn_id"])


def downgrade() -> None:
    op.drop_table("agent_execution_events")
    op.drop_table("agent_turns")
    op.drop_table("agent_conversation_messages")
    op.drop_table("agent_conversations")
