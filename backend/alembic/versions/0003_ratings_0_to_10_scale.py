"""rescale rating attribute columns from 1-5 to 0-10

Revision ID: 0003_ratings_0_to_10_scale
Revises: 0002_pizzeria_geography_column
Create Date: 2026-12-07 00:00:00

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_ratings_0_to_10_scale"
down_revision: Union[str, None] = "0002_pizzeria_geography_column"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The 19 required + 2 nullable rating attribute columns (see
# app.models.ALL_RATING_FIELDS). Column *types* (SmallInteger) don't change —
# only the value range does, enforced at the Pydantic layer (app/schemas.py),
# not via a DB CHECK constraint, so no DDL is needed here, just a data
# backfill for already-submitted ratings.
RATING_COLUMNS = [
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
    # Existing ratings were submitted on the old 1-5 scale; double every
    # value so they land on the same relative position on the new 0-10
    # scale (1->2, 3->6, 5->10) instead of silently becoming "bad" scores.
    for column in RATING_COLUMNS:
        op.execute(f"UPDATE ratings SET {column} = {column} * 2 WHERE {column} IS NOT NULL")


def downgrade() -> None:
    for column in RATING_COLUMNS:
        op.execute(f"UPDATE ratings SET {column} = {column} / 2 WHERE {column} IS NOT NULL")
