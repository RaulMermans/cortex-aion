"""one open turn per conversation and unique idempotency keys

Revision ID: 0013_agent_turn_integrity
Revises: 0012_workspace_customization
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0013_agent_turn_integrity"
down_revision: Union[str, Sequence[str], None] = "0012_workspace_customization"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OPEN = "status IN ('created', 'awaiting_provider', 'processing')"


def upgrade() -> None:
    # No turn can be running during startup. Existing rows are kept; only the conflicting fields change.
    op.execute(
        "UPDATE agent_turns SET status = 'failed', error_code = 'turn_interrupted', "
        f"error_detail = 'The application stopped before this turn finished. No answer was recorded.' WHERE {OPEN}"
    )
    op.execute(
        "UPDATE agent_turns SET idempotency_key = NULL WHERE idempotency_key IS NOT NULL AND EXISTS ("
        "SELECT 1 FROM agent_turns AS other WHERE other.conversation_id = agent_turns.conversation_id "
        "AND other.idempotency_key = agent_turns.idempotency_key AND other.id < agent_turns.id)"
    )
    op.create_index("uq_agent_turn_idempotency", "agent_turns", ["conversation_id", "idempotency_key"], unique=True)
    op.create_index(
        "uq_agent_turn_open",
        "agent_turns",
        ["conversation_id"],
        unique=True,
        sqlite_where=sa.text(OPEN),
        postgresql_where=sa.text(OPEN),
    )


def downgrade() -> None:
    op.drop_index("uq_agent_turn_open", table_name="agent_turns")
    op.drop_index("uq_agent_turn_idempotency", table_name="agent_turns")
