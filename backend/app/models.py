"""SQLAlchemy ORM models for the 4-table schema.

Note: a pizzeria's and a slice's "overall rating" are deliberately NOT stored
columns. They are computed on demand (see app/crud.py) by averaging the
rating columns across the relevant ratings rows.
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Enum,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class UserRole(str, enum.Enum):
    user = "user"
    moderator = "moderator"
    admin = "admin"


class FlagReason(str, enum.Enum):
    inappropriate = "inappropriate"
    spam = "spam"
    inaccurate = "inaccurate"
    other = "other"


class FlagStatus(str, enum.Enum):
    pending = "pending"
    actioned = "actioned"
    dismissed = "dismissed"


class ModerationActionType(str, enum.Enum):
    delete_rating = "delete_rating"
    dismiss_flag = "dismiss_flag"
    delete_pizzeria = "delete_pizzeria"
    delete_slice = "delete_slice"
    change_role = "change_role"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # Subject claim ("sub") from the Auth0 JWT. Unique per Auth0 user.
    auth0_sub: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"), nullable=False, default=UserRole.user
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )


class Pizzeria(Base):
    __tablename__ = "pizzerias"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    address: Mapped[str] = mapped_column(String, nullable=True)
    # Plain nullable float columns for now; PostGIS geometry can replace/augment
    # these in Phase 2 once map features are built.
    lat: Mapped[float] = mapped_column(nullable=True)
    lng: Mapped[float] = mapped_column(nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )

    slices: Mapped[list["Slice"]] = relationship(
        back_populates="pizzeria", cascade="all, delete-orphan"
    )


class Slice(Base):
    __tablename__ = "slices"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    pizzeria_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pizzerias.id"), nullable=False
    )
    style_name: Mapped[str] = mapped_column(String, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )

    pizzeria: Mapped["Pizzeria"] = relationship(back_populates="slices")
    ratings: Mapped[list["Rating"]] = relationship(
        back_populates="slice", cascade="all, delete-orphan"
    )


# The 19 required (0-10) rating attributes, plus the 2 nullable ones.
REQUIRED_RATING_FIELDS = [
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
]
NULLABLE_RATING_FIELDS = ["reheat_quality", "speed_of_service"]
ALL_RATING_FIELDS = REQUIRED_RATING_FIELDS + NULLABLE_RATING_FIELDS


class Rating(Base):
    __tablename__ = "ratings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    slice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("slices.id"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    # 19 required (0-10) attribute columns.
    crust_flavor: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    crust_texture: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    crust_consistency: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    char_bake_level: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    chew_crispiness_balance: Mapped[int] = mapped_column(
        SmallInteger, nullable=False
    )
    sauce_flavor: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    sauce_viscosity: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    sauce_sweetness_acidity: Mapped[int] = mapped_column(
        SmallInteger, nullable=False
    )
    sauce_amount: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    cheese_quality: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    cheese_distribution: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    cheese_grease_level: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    cheese_browning: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    value: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    ingredient_quality: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    freshness: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    slice_size: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    serving_temperature: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    crust_topping_ratio: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    # 2 nullable (0-10) attribute columns.
    reheat_quality: Mapped[int] = mapped_column(SmallInteger, nullable=True)
    speed_of_service: Mapped[int] = mapped_column(SmallInteger, nullable=True)

    notes: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )

    slice: Mapped["Slice"] = relationship(back_populates="ratings")
    flags: Mapped[list["RatingFlag"]] = relationship(
        back_populates="rating", cascade="all, delete-orphan"
    )


class RatingFlag(Base):
    """A user-reported flag on a (potentially inappropriate/spam/inaccurate)
    rating, awaiting admin/moderator review."""

    __tablename__ = "rating_flags"
    __table_args__ = (
        UniqueConstraint("rating_id", "flagged_by", name="uq_rating_flags_rating_user"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    rating_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ratings.id"), nullable=False
    )
    flagged_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    reason: Mapped[FlagReason] = mapped_column(
        Enum(FlagReason, name="flag_reason"), nullable=False
    )
    status: Mapped[FlagStatus] = mapped_column(
        Enum(FlagStatus, name="flag_status"),
        nullable=False,
        default=FlagStatus.pending,
    )
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    resolved_at: Mapped[datetime] = mapped_column(nullable=True)
    resolved_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )

    rating: Mapped["Rating"] = relationship(back_populates="flags")


class ModerationAction(Base):
    """Audit log entry for any admin/moderator action (role changes,
    deletions, flag resolutions)."""

    __tablename__ = "moderation_actions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    action: Mapped[ModerationActionType] = mapped_column(
        Enum(ModerationActionType, name="moderation_action_type"), nullable=False
    )
    target_type: Mapped[str] = mapped_column(String, nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
