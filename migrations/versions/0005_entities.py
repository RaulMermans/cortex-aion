"""entity explorer presentations and saved segments

Revision ID: 0005_entities
Revises: 0004_intelligence
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_entities"
down_revision: Union[str, Sequence[str], None] = "0004_intelligence"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "entity_presentations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("entity_type_id", sa.String(length=36), nullable=False),
        sa.Column("display_property_id", sa.String(length=36), nullable=True),
        sa.Column("activity_date_property_id", sa.String(length=36), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "entity_type_id", name="uq_entity_presentation"),
    )
    op.create_index("ix_entity_presentations_workspace_id", "entity_presentations", ["workspace_id"])
    op.create_table(
        "entity_segments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("owner_identity_id", sa.String(length=64), sa.ForeignKey("identities.id"), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("entity_type_id", sa.String(length=36), nullable=False),
        sa.Column("ontology_revision_id", sa.String(length=36), nullable=False),
        sa.Column("filter_json", sa.JSON(), nullable=False),
        sa.Column("sort_json", sa.JSON(), nullable=True),
        sa.Column("visible_property_ids", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "slug", name="uq_entity_segment_slug"),
    )
    op.create_index("ix_entity_segments_workspace_id", "entity_segments", ["workspace_id"])
    op.create_index("ix_entity_segments_owner_identity_id", "entity_segments", ["owner_identity_id"])


def downgrade() -> None:
    op.drop_index("ix_entity_segments_owner_identity_id", table_name="entity_segments")
    op.drop_index("ix_entity_segments_workspace_id", table_name="entity_segments")
    op.drop_table("entity_segments")
    op.drop_index("ix_entity_presentations_workspace_id", table_name="entity_presentations")
    op.drop_table("entity_presentations")
