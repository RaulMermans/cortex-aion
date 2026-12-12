"""semantic analytics views and metric definition status

Revision ID: 0004_intelligence
Revises: 0003_ontology
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_intelligence"
down_revision: Union[str, Sequence[str], None] = "0003_ontology"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("ontology_metric_definitions") as batch:
        batch.add_column(
            sa.Column("definition_status", sa.String(length=24), nullable=False, server_default="executable")
        )
    op.create_table(
        "analytical_views",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("owner_identity_id", sa.String(length=64), sa.ForeignKey("identities.id"), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("metric_id", sa.String(length=36), nullable=False),
        sa.Column("ontology_revision_id", sa.String(length=36), nullable=False),
        sa.Column("query_json", sa.JSON(), nullable=False),
        sa.Column("chart_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "slug", name="uq_analytical_view_slug"),
    )
    op.create_index("ix_analytical_views_workspace_id", "analytical_views", ["workspace_id"])
    op.create_index("ix_analytical_views_owner_identity_id", "analytical_views", ["owner_identity_id"])


def downgrade() -> None:
    op.drop_index("ix_analytical_views_owner_identity_id", table_name="analytical_views")
    op.drop_index("ix_analytical_views_workspace_id", table_name="analytical_views")
    op.drop_table("analytical_views")
    with op.batch_alter_table("ontology_metric_definitions") as batch:
        batch.drop_column("definition_status")
