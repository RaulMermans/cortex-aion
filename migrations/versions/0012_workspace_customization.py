"""workspace user preferences for customization

Revision ID: 0012_workspace_customization
Revises: 0011_governance
Create Date: 2026-12-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012_workspace_customization"
down_revision: Union[str, Sequence[str], None] = "0011_governance"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workspace_user_preferences",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("identity_id", sa.String(length=64), sa.ForeignKey("identities.id"), nullable=False, index=True),
        sa.Column("preferences_json", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "identity_id", name="uq_workspace_user_pref"),
    )


def downgrade() -> None:
    op.drop_table("workspace_user_preferences")
