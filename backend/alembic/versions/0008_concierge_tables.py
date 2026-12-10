"""add concierge conversations/messages tables (Phase 6: AI Concierge)

Revision ID: 0008_concierge_tables
Revises: 0007_user_attribute_weights
Create Date: 2026-12-10 00:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0008_concierge_tables"
down_revision: Union[str, None] = "0007_user_attribute_weights"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "concierge_conversations",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )

    concierge_role = postgresql.ENUM(
        "user", "assistant", "tool", name="concierge_role"
    )
    concierge_role.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "concierge_messages",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "conversation_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column(
            "role",
            postgresql.ENUM(
                "user", "assistant", "tool", name="concierge_role", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("tool_name", sa.String(), nullable=True),
        sa.Column("tool_payload", postgresql.JSON(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["concierge_conversations.id"]
        ),
    )


def downgrade() -> None:
    op.drop_table("concierge_messages")
    postgresql.ENUM(name="concierge_role").drop(op.get_bind(), checkfirst=True)
    op.drop_table("concierge_conversations")
