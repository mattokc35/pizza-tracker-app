"""add rating_flags and moderation_actions tables (Phase 3: moderation)

Revision ID: 0004_moderation_tables
Revises: 0003_ratings_0_to_10_scale
Create Date: 2026-12-07 00:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0004_moderation_tables"
down_revision: Union[str, None] = "0003_ratings_0_to_10_scale"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

flag_reason_enum = postgresql.ENUM(
    "inappropriate", "spam", "inaccurate", "other", name="flag_reason"
)
flag_status_enum = postgresql.ENUM(
    "pending", "actioned", "dismissed", name="flag_status"
)
moderation_action_type_enum = postgresql.ENUM(
    "delete_rating",
    "dismiss_flag",
    "delete_pizzeria",
    "delete_slice",
    "change_role",
    name="moderation_action_type",
)


def upgrade() -> None:
    flag_reason_enum.create(op.get_bind(), checkfirst=True)
    flag_status_enum.create(op.get_bind(), checkfirst=True)
    moderation_action_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "rating_flags",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("rating_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("flagged_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "reason",
            postgresql.ENUM(
                "inappropriate",
                "spam",
                "inaccurate",
                "other",
                name="flag_reason",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            postgresql.ENUM(
                "pending", "actioned", "dismissed", name="flag_status", create_type=False
            ),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("resolved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["rating_id"], ["ratings.id"]),
        sa.ForeignKeyConstraint(["flagged_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["resolved_by"], ["users.id"]),
        sa.UniqueConstraint(
            "rating_id", "flagged_by", name="uq_rating_flags_rating_user"
        ),
    )

    op.create_table(
        "moderation_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "action",
            postgresql.ENUM(
                "delete_rating",
                "dismiss_flag",
                "delete_pizzeria",
                "delete_slice",
                "change_role",
                name="moderation_action_type",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("target_type", sa.String(), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"]),
    )


def downgrade() -> None:
    op.drop_table("moderation_actions")
    op.drop_table("rating_flags")
    moderation_action_type_enum.drop(op.get_bind(), checkfirst=True)
    flag_status_enum.drop(op.get_bind(), checkfirst=True)
    flag_reason_enum.drop(op.get_bind(), checkfirst=True)
