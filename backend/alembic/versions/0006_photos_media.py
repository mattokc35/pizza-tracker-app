"""add photos, photo_tags, photo_flags tables (Phase 4: media)

Revision ID: 0006_photos_media
Revises: 0005_user_name_and_edit_flags
Create Date: 2026-12-09 00:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0006_photos_media"
down_revision: Union[str, None] = "0005_user_name_and_edit_flags"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

photo_status_enum = postgresql.ENUM(
    "awaiting_upload", "processing", "ready", "rejected", name="photo_status"
)
photo_moderation_status_enum = postgresql.ENUM(
    "visible", "removed", name="photo_moderation_status"
)
photo_tag_source_enum = postgresql.ENUM("ai", "manual", name="photo_tag_source")

# New moderation_action_type values added for photo moderation. Postgres
# enums require ALTER TYPE ... ADD VALUE to extend (can't be done inside a
# transaction in older PG versions, but is supported as of PG 12+ when not
# mixed with other DDL on the same type in the same statement).
_NEW_MODERATION_ACTIONS = ["remove_photo", "dismiss_photo_flag"]


def upgrade() -> None:
    photo_status_enum.create(op.get_bind(), checkfirst=True)
    photo_moderation_status_enum.create(op.get_bind(), checkfirst=True)
    photo_tag_source_enum.create(op.get_bind(), checkfirst=True)

    for value in _NEW_MODERATION_ACTIONS:
        op.execute(
            f"ALTER TYPE moderation_action_type ADD VALUE IF NOT EXISTS '{value}'"
        )

    op.create_table(
        "photos",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("rating_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("storage_key", sa.String(), nullable=False),
        sa.Column("content_type", sa.String(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(
                "awaiting_upload",
                "processing",
                "ready",
                "rejected",
                name="photo_status",
                create_type=False,
            ),
            nullable=False,
            server_default="awaiting_upload",
        ),
        sa.Column(
            "moderation_status",
            postgresql.ENUM(
                "visible",
                "removed",
                name="photo_moderation_status",
                create_type=False,
            ),
            nullable=False,
            server_default="visible",
        ),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["rating_id"], ["ratings.id"]),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"]),
    )

    op.create_table(
        "photo_tags",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("photo_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("label", sa.String(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column(
            "source",
            postgresql.ENUM(
                "ai", "manual", name="photo_tag_source", create_type=False
            ),
            nullable=False,
            server_default="ai",
        ),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["photo_id"], ["photos.id"]),
    )

    op.create_table(
        "photo_flags",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("photo_id", postgresql.UUID(as_uuid=True), nullable=False),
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
        sa.ForeignKeyConstraint(["photo_id"], ["photos.id"]),
        sa.ForeignKeyConstraint(["flagged_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["resolved_by"], ["users.id"]),
        sa.UniqueConstraint(
            "photo_id", "flagged_by", name="uq_photo_flags_photo_user"
        ),
    )


def downgrade() -> None:
    op.drop_table("photo_flags")
    op.drop_table("photo_tags")
    op.drop_table("photos")
    photo_tag_source_enum.drop(op.get_bind(), checkfirst=True)
    photo_moderation_status_enum.drop(op.get_bind(), checkfirst=True)
    photo_status_enum.drop(op.get_bind(), checkfirst=True)
    # Note: Postgres doesn't support removing individual enum values; the
    # added moderation_action_type values are left in place on downgrade.
