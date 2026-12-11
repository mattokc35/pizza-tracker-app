"""add account deletion fields + deleted-user placeholder (Phase 7 — Privacy & Hardening)

Revision ID: 0009_account_deletion
Revises: 0008_concierge_tables
Create Date: 2026-12-10 00:00:00

"""
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0009_account_deletion"
down_revision: Union[str, None] = "0008_concierge_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Must match app.models.DELETED_USER_PLACEHOLDER_* constants.
_PLACEHOLDER_ID = uuid.uuid5(
    uuid.NAMESPACE_URL, "https://pizza-tracker.internal/users/deleted-placeholder"
)
_PLACEHOLDER_AUTH0_SUB = "__deleted_user_placeholder__"
_PLACEHOLDER_USERNAME = "deleted_user"
_PLACEHOLDER_EMAIL = "deleted-user@deleted.invalid"

users_table = sa.table(
    "users",
    sa.column("id", postgresql.UUID(as_uuid=True)),
    sa.column("auth0_sub", sa.String),
    sa.column("username", sa.String),
    sa.column("name", sa.String),
    sa.column("email", sa.String),
    sa.column("username_edited", sa.Boolean),
    sa.column("name_edited", sa.Boolean),
    sa.column("role", sa.String),
)


def upgrade() -> None:
    op.add_column("users", sa.Column("deleted_at", sa.DateTime(), nullable=True))
    op.add_column("users", sa.Column("purge_after", sa.DateTime(), nullable=True))

    # Seed the single system "Deleted User" placeholder row that deleted
    # accounts' ratings/photos/flags/moderation actions get reassigned to
    # (see app/crud.py's anonymize_and_delete_user), so aggregate scores and
    # audit trails survive the original account being purged. Idempotent:
    # a fixed UUID, inserted only if it doesn't already exist (e.g. re-
    # running against a DB that already has it).
    bind = op.get_bind()
    existing = bind.execute(
        sa.select(users_table.c.id).where(users_table.c.id == _PLACEHOLDER_ID)
    ).first()
    if existing is None:
        op.bulk_insert(
            users_table,
            [
                {
                    "id": _PLACEHOLDER_ID,
                    "auth0_sub": _PLACEHOLDER_AUTH0_SUB,
                    "username": _PLACEHOLDER_USERNAME,
                    "name": "Deleted User",
                    "email": _PLACEHOLDER_EMAIL,
                    "username_edited": True,
                    "name_edited": True,
                    "role": "user",
                }
            ],
        )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(users_table.delete().where(users_table.c.id == _PLACEHOLDER_ID))
    op.drop_column("users", "purge_after")
    op.drop_column("users", "deleted_at")
