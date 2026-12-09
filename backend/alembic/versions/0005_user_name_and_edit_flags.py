"""add users.name, username_edited, name_edited

Revision ID: 0005_user_name_and_edit_flags
Revises: 0004_moderation_tables
Create Date: 2026-12-07 00:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0005_user_name_and_edit_flags"
down_revision: Union[str, None] = "0004_moderation_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("name", sa.String(), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "username_edited",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "name_edited", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "name_edited")
    op.drop_column("users", "username_edited")
    op.drop_column("users", "name")
