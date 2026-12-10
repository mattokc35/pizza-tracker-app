"""add user_attribute_weights table (Phase 5: intelligence)

Revision ID: 0007_user_attribute_weights
Revises: 0006_photos_media
Create Date: 2026-12-10 00:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0007_user_attribute_weights"
down_revision: Union[str, None] = "0006_photos_media"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Matches app.models.ALL_RATING_FIELDS — weights share the same 20
# attribute names as the ratings they score.
_WEIGHT_COLUMNS = [
    "crust_flavor",
    "crust_texture",
    "crust_consistency",
    "char_bake_level",
    "chew_crispiness_balance",
    "sauce_flavor",
    "sauce_viscosity",
    "sauce_sweetness_acidity",
    "sauce_amount",
    "cheese_quality",
    "cheese_distribution",
    "cheese_grease_level",
    "cheese_browning",
    "value",
    "ingredient_quality",
    "freshness",
    "slice_size",
    "serving_temperature",
    "crust_topping_ratio",
    "reheat_quality",
    "speed_of_service",
]


def upgrade() -> None:
    op.create_table(
        "user_attribute_weights",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), primary_key=True),
        *[
            sa.Column(name, sa.SmallInteger(), nullable=False, server_default="5")
            for name in _WEIGHT_COLUMNS
        ],
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )


def downgrade() -> None:
    op.drop_table("user_attribute_weights")
