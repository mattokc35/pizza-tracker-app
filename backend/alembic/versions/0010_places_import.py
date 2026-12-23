"""Google Places backfill support (Phase 9): pizzeria source/external_id,
pizzeria-level photos, importer bot user

Revision ID: 0010_places_import
Revises: 0009_account_deletion
Create Date: 2026-12-22 00:00:00

"""
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0010_places_import"
down_revision: Union[str, None] = "0009_account_deletion"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Must match app.models.PIZZA_IMPORTER_BOT_* constants.
_IMPORTER_BOT_ID = uuid.uuid5(
    uuid.NAMESPACE_URL, "https://pizza-tracker.internal/users/pizza-importer-bot"
)
_IMPORTER_BOT_AUTH0_SUB = "__pizza_importer_bot__"
_IMPORTER_BOT_USERNAME = "pizza-importer-bot"
_IMPORTER_BOT_EMAIL = "pizza-importer-bot@pizza-tracker.internal"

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
    op.add_column("pizzerias", sa.Column("source", sa.String(), nullable=True))
    op.add_column("pizzerias", sa.Column("external_id", sa.String(), nullable=True))
    op.create_unique_constraint(
        "uq_pizzerias_source_external_id", "pizzerias", ["source", "external_id"]
    )

    op.add_column(
        "photos", sa.Column("pizzeria_id", postgresql.UUID(as_uuid=True), nullable=True)
    )
    op.create_foreign_key(
        "fk_photos_pizzeria_id_pizzerias",
        "photos",
        "pizzerias",
        ["pizzeria_id"],
        ["id"],
    )
    op.alter_column("photos", "rating_id", nullable=True)
    op.create_check_constraint(
        "ck_photos_exactly_one_parent",
        "photos",
        "(rating_id IS NOT NULL) != (pizzeria_id IS NOT NULL)",
    )

    # Seed the single system "importer bot" user that the one-time
    # scripts/import_places_backfill.py job attributes every imported
    # pizzeria/photo to (created_by/uploaded_by) -- same fixed-uuid5 +
    # idempotent-insert pattern as migration 0009's deleted-user
    # placeholder. Reuses the existing UserRole.admin value rather than
    # adding a dedicated "bot" role.
    bind = op.get_bind()
    existing = bind.execute(
        sa.select(users_table.c.id).where(users_table.c.id == _IMPORTER_BOT_ID)
    ).first()
    if existing is None:
        op.bulk_insert(
            users_table,
            [
                {
                    "id": _IMPORTER_BOT_ID,
                    "auth0_sub": _IMPORTER_BOT_AUTH0_SUB,
                    "username": _IMPORTER_BOT_USERNAME,
                    "name": "Pizza Importer Bot",
                    "email": _IMPORTER_BOT_EMAIL,
                    "username_edited": True,
                    "name_edited": True,
                    "role": "admin",
                }
            ],
        )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(users_table.delete().where(users_table.c.id == _IMPORTER_BOT_ID))

    op.drop_constraint("ck_photos_exactly_one_parent", "photos", type_="check")
    op.alter_column("photos", "rating_id", nullable=False)
    op.drop_constraint("fk_photos_pizzeria_id_pizzerias", "photos", type_="foreignkey")
    op.drop_column("photos", "pizzeria_id")

    op.drop_constraint("uq_pizzerias_source_external_id", "pizzerias", type_="unique")
    op.drop_column("pizzerias", "external_id")
    op.drop_column("pizzerias", "source")
