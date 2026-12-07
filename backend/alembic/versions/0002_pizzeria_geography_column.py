"""add postgis generated geography column to pizzerias

Revision ID: 0002_pizzeria_geography_column
Revises: 0001_initial_schema
Create Date: 2026-12-07 00:00:00

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_pizzeria_geography_column"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # `location` is a Postgres GENERATED ALWAYS AS ... STORED column derived
    # from the existing lat/lng floats, which stay the source of truth (the
    # application never writes `location` directly). Postgres automatically
    # backfills it for existing rows when the column is added, and keeps it
    # in sync whenever lat/lng change, so this is fully backward compatible.
    # ST_MakePoint/ST_SetSRID/the geography cast are all immutable, so
    # Postgres allows them in a generated column expression.
    op.execute(
        """
        ALTER TABLE pizzerias
        ADD COLUMN location geography(Point, 4326)
        GENERATED ALWAYS AS (
            CASE
                WHEN lat IS NOT NULL AND lng IS NOT NULL
                THEN ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography
                ELSE NULL
            END
        ) STORED
        """
    )
    op.execute(
        "CREATE INDEX idx_pizzerias_location ON pizzerias USING GIST (location)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_pizzerias_location")
    op.execute("ALTER TABLE pizzerias DROP COLUMN IF EXISTS location")
