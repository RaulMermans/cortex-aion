"""agent evidence citations and native conversation response refs

Revision ID: 0009_agent_tool_transport
Revises: 0008_agent_conversations
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_agent_tool_transport"
down_revision: Union[str, Sequence[str], None] = "0008_agent_conversations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("agent_conversations", sa.Column("external_response_ref", sa.String(length=120), nullable=True))
    op.add_column("agent_conversation_messages", sa.Column("citations_json", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("agent_turns", sa.Column("evidence_json", sa.JSON(), nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("agent_turns", "evidence_json")
    op.drop_column("agent_conversation_messages", "citations_json")
    op.drop_column("agent_conversations", "external_response_ref")
