"""initial schema: users, pizzerias, slices, ratings + postgis extension

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-03 00:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

user_role_enum = postgresql.ENUM("user", "moderator", "admin", name="user_role")


def upgrade() -> None:
    # PostGIS is set up now even though pizzerias.lat/lng stay plain nullable
    # floats for this phase; geometry columns can be added in Phase 2.
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    user_role_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("auth0_sub", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column(
            "role",
            postgresql.ENUM(
                "user", "moderator", "admin", name="user_role", create_type=False
            ),
            nullable=False,
            server_default="user",
        ),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("auth0_sub"),
        sa.UniqueConstraint("username"),
        sa.UniqueConstraint("email"),
    )

    op.create_table(
        "pizzerias",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("address", sa.String(), nullable=True),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lng", sa.Float(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
    )

    op.create_table(
        "slices",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("pizzeria_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("style_name", sa.String(), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["pizzeria_id"], ["pizzerias.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
    )

    op.create_table(
        "ratings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("crust_flavor", sa.SmallInteger(), nullable=False),
        sa.Column("crust_texture", sa.SmallInteger(), nullable=False),
        sa.Column("crust_consistency", sa.SmallInteger(), nullable=False),
        sa.Column("char_bake_level", sa.SmallInteger(), nullable=False),
        sa.Column("chew_crispiness_balance", sa.SmallInteger(), nullable=False),
        sa.Column("sauce_flavor", sa.SmallInteger(), nullable=False),
        sa.Column("sauce_viscosity", sa.SmallInteger(), nullable=False),
        sa.Column("sauce_sweetness_acidity", sa.SmallInteger(), nullable=False),
        sa.Column("sauce_amount", sa.SmallInteger(), nullable=False),
        sa.Column("cheese_quality", sa.SmallInteger(), nullable=False),
        sa.Column("cheese_distribution", sa.SmallInteger(), nullable=False),
        sa.Column("cheese_grease_level", sa.SmallInteger(), nullable=False),
        sa.Column("cheese_browning", sa.SmallInteger(), nullable=False),
        sa.Column("value", sa.SmallInteger(), nullable=False),
        sa.Column("ingredient_quality", sa.SmallInteger(), nullable=False),
        sa.Column("freshness", sa.SmallInteger(), nullable=False),
        sa.Column("slice_size", sa.SmallInteger(), nullable=False),
        sa.Column("serving_temperature", sa.SmallInteger(), nullable=False),
        sa.Column("crust_topping_ratio", sa.SmallInteger(), nullable=False),
        sa.Column("reheat_quality", sa.SmallInteger(), nullable=True),
        sa.Column("speed_of_service", sa.SmallInteger(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["slice_id"], ["slices.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )


def downgrade() -> None:
    op.drop_table("ratings")
    op.drop_table("slices")
    op.drop_table("pizzerias")
    op.drop_table("users")
    user_role_enum.drop(op.get_bind(), checkfirst=True)
    op.execute("DROP EXTENSION IF EXISTS postgis")
