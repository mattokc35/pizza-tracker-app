"""SQLAlchemy ORM models for the 4-table schema.

Note: a pizzeria's and a slice's "overall rating" are deliberately NOT stored
columns. They are computed on demand (see app/crud.py) by averaging the
rating columns across the relevant ratings rows.
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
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
    remove_photo = "remove_photo"
    dismiss_photo_flag = "dismiss_photo_flag"


class PhotoStatus(str, enum.Enum):
    """Processing lifecycle of an uploaded photo (separate from
    moderation_status below)."""

    awaiting_upload = "awaiting_upload"
    processing = "processing"
    ready = "ready"
    rejected = "rejected"


class PhotoModerationStatus(str, enum.Enum):
    visible = "visible"
    removed = "removed"


class PhotoTagSource(str, enum.Enum):
    ai = "ai"
    manual = "manual"


# Fixed, well-known UUID for the single system "Deleted User" placeholder
# row (Phase 7 — Privacy & Hardening). Content a deleted account authored
# (ratings/photos/flags/moderation actions) is reassigned to this row at
# deletion time so aggregate scores and audit trails survive the account's
# own row being purged later (see app/crud.py's anonymize_and_delete_user
# and app/tasks.py's purge_expired_deleted_users). Seeded by Alembic
# migration 0009. The id is a fixed uuid5 (not a hand-picked low-valued
# UUID literal) so every environment derives the identical value from this
# namespaced string; a hand-picked value such as all-zeros is avoided
# because some non-native SQLite UUID bind/result paths mishandle values
# whose byte pattern collides with small integers.
DELETED_USER_PLACEHOLDER_ID = uuid.uuid5(
    uuid.NAMESPACE_URL, "https://pizza-tracker.internal/users/deleted-placeholder"
)
DELETED_USER_PLACEHOLDER_AUTH0_SUB = "__deleted_user_placeholder__"
DELETED_USER_PLACEHOLDER_USERNAME = "deleted_user"
DELETED_USER_PLACEHOLDER_EMAIL = "deleted-user@deleted.invalid"

# Fixed, well-known UUID for the system "importer bot" user (Phase 9 —
# Google Places backfill). Every pizzeria/photo created by the one-time
# scripts/import_places_backfill.py job is attributed to this row
# (created_by / uploaded_by) instead of a real human account. Seeded by
# Alembic migration 0010, same uuid5-derivation + idempotent-insert pattern
# as DELETED_USER_PLACEHOLDER_ID above. Role is the existing
# UserRole.admin (no dedicated "bot" role) per the Phase 9 plan.
PIZZA_IMPORTER_BOT_ID = uuid.uuid5(
    uuid.NAMESPACE_URL, "https://pizza-tracker.internal/users/pizza-importer-bot"
)
PIZZA_IMPORTER_BOT_AUTH0_SUB = "__pizza_importer_bot__"
PIZZA_IMPORTER_BOT_USERNAME = "pizza-importer-bot"
PIZZA_IMPORTER_BOT_EMAIL = "pizza-importer-bot@pizza-tracker.internal"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # Subject claim ("sub") from the Auth0 JWT. Unique per Auth0 user.
    auth0_sub: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    # Unique handle used for profile URLs/lookup (e.g. "mattokc35"). Auto-
    # derived at signup (see auth.get_or_create_current_user /
    # routers.me.sync_profile), but self-editable once username_edited=True
    # stops it from being overwritten by the Auth0-derived default.
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    # Human-readable display name ("First Last"), distinct from username.
    # Nullable: unknown until the frontend's post-login profile sync (which
    # has the Auth0 ID token's `name` claim; access tokens verified here
    # don't carry it) supplies one, or the user sets it manually.
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    # Once True, automatic profile-sync (see routers.me.sync_profile) no
    # longer overwrites this field with the Auth0-derived value, so a
    # manual edit (routers.me.update_my_profile) sticks across logins.
    username_edited: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    name_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"), nullable=False, default=UserRole.user
    )
    # Account deletion ("right to be forgotten" — Phase 7 — Privacy &
    # Hardening). Set together by DELETE /me (see routers/me.py):
    # - deleted_at: when the user requested deletion. Non-null also means
    #   the account can no longer authenticate (see auth.get_current_claims)
    #   and its PII (email/name/username) has already been anonymized.
    # - purge_after: the TTL (deleted_at + settings.account_deletion_retention_days)
    #   after which the scheduled purge job (app.tasks.purge_expired_deleted_users)
    #   hard-deletes this row entirely. Content the user authored was
    #   already reassigned to DELETED_USER_PLACEHOLDER_ID at deletion time,
    #   so the row itself is the only remaining PII by the time it's purged.
    deleted_at: Mapped[datetime | None] = mapped_column(nullable=True)
    purge_after: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )


class Pizzeria(Base):
    __tablename__ = "pizzerias"

    __table_args__ = (
        UniqueConstraint(
            "source", "external_id", name="uq_pizzerias_source_external_id"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    address: Mapped[str] = mapped_column(String, nullable=True)
    # Plain nullable float columns for now; PostGIS geometry can replace/augment
    # these in Phase 2 once map features are built.
    lat: Mapped[float] = mapped_column(nullable=True)
    lng: Mapped[float] = mapped_column(nullable=True)
    # Provenance for pizzerias created by an automated import (Phase 9 —
    # Google Places backfill) rather than a user submission. Both null for
    # every user-submitted pizzeria (the only case before Phase 9).
    # ``source`` identifies the import pipeline (e.g. "google_places");
    # ``external_id`` is that source's own identifier (e.g. the Google
    # Place ID) so a future/partial re-run of the same importer can detect
    # an already-imported row instead of creating a duplicate (see
    # scripts/import_places_backfill.py's upsert step).
    source: Mapped[str | None] = mapped_column(String, nullable=True)
    external_id: Mapped[str | None] = mapped_column(String, nullable=True)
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
    # Pizzeria-level photos (Phase 9 — Google Places backfill): distinct
    # from Photo.rating, used only for the single representative photo an
    # import fetches per pizzeria. See Photo's rating_id/pizzeria_id CHECK
    # constraint below.
    photos: Mapped[list["Photo"]] = relationship(
        back_populates="pizzeria", cascade="all, delete-orphan"
    )

    @property
    def photo_url(self) -> str | None:
        """Public CDN URL of the first visible/ready pizzeria-level photo,
        if any (see Photo.cdn_url). None for pizzerias with no such photo
        -- i.e. every pizzeria except ones imported with a Place Photos
        result (see scripts/import_places_backfill.py)."""
        for photo in self.photos:
            if (
                photo.status == PhotoStatus.ready
                and photo.moderation_status == PhotoModerationStatus.visible
            ):
                return photo.cdn_url
        return None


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
    photos: Mapped[list["Photo"]] = relationship(
        back_populates="rating", cascade="all, delete-orphan"
    )

    @property
    def visible_photos(self) -> list["Photo"]:
        """Photos safe to show to any viewer: processed successfully and
        not removed by a moderator. Used by schemas.RatingOut.photos."""
        return [
            p
            for p in self.photos
            if p.status == PhotoStatus.ready
            and p.moderation_status == PhotoModerationStatus.visible
        ]


class UserAttributeWeight(Base):
    """A user's per-attribute importance weights (Phase 5 — Intelligence),
    used by the recommendation engine's personalized weighted-attribute
    scoring (see app/recommendations.py). One row per user, created lazily
    on first PUT /me/weights; a user with no row yet is treated as having
    the neutral default (5) for every attribute (see
    app.recommendations.get_user_weights).

    Weights share the ratings' 0-10 display scale, but are importance
    weights, not scores: 0 means "ignore this attribute entirely", 10 means
    "this matters the most to me". They're never averaged into/stored as a
    rating aggregate — kept in their own table, consistent with the
    convention that aggregates are computed, not stored."""

    __tablename__ = "user_attribute_weights"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True
    )

    crust_flavor: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=5)
    crust_texture: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=5)
    crust_consistency: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    char_bake_level: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    chew_crispiness_balance: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    sauce_flavor: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=5)
    sauce_viscosity: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    sauce_sweetness_acidity: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    sauce_amount: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=5)
    cheese_quality: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    cheese_distribution: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    cheese_grease_level: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    cheese_browning: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    value: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=5)
    ingredient_quality: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    freshness: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=5)
    slice_size: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=5)
    serving_temperature: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    crust_topping_ratio: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    reheat_quality: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )
    speed_of_service: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=5
    )

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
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


class Photo(Base):
    """A photo attached to a rating (Phase 4 — Media), or (Phase 9 —
    Google Places backfill) to a pizzeria directly -- exactly one of
    ``rating_id``/``pizzeria_id`` is set (see
    ck_photos_exactly_one_parent). Uploaded directly to object storage via
    a presigned URL for a user-submitted rating photo (see
    app/routers/photos.py), or written server-side for an import photo
    (see scripts/import_places_backfill.py); either way the Celery
    ``process_photo`` task then strips EXIF metadata, re-uploads the
    processed version, and runs AI tagging, flipping ``status`` to
    ``ready`` (or ``rejected`` on failure)."""

    __tablename__ = "photos"
    __table_args__ = (
        CheckConstraint(
            "(rating_id IS NOT NULL) != (pizzeria_id IS NOT NULL)",
            name="ck_photos_exactly_one_parent",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    rating_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ratings.id"), nullable=True
    )
    # Set instead of rating_id for a pizzeria-level import photo (Phase 9 —
    # Google Places backfill); see ck_photos_exactly_one_parent above.
    pizzeria_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pizzerias.id"), nullable=True
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    # Storage key of the current (processed, once ready) object.
    storage_key: Mapped[str] = mapped_column(String, nullable=False)
    content_type: Mapped[str] = mapped_column(String, nullable=False)
    size_bytes: Mapped[int] = mapped_column(nullable=False)
    width: Mapped[int] = mapped_column(nullable=True)
    height: Mapped[int] = mapped_column(nullable=True)
    status: Mapped[PhotoStatus] = mapped_column(
        Enum(PhotoStatus, name="photo_status"),
        nullable=False,
        default=PhotoStatus.awaiting_upload,
    )
    moderation_status: Mapped[PhotoModerationStatus] = mapped_column(
        Enum(PhotoModerationStatus, name="photo_moderation_status"),
        nullable=False,
        default=PhotoModerationStatus.visible,
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )

    rating: Mapped["Rating | None"] = relationship(back_populates="photos")
    pizzeria: Mapped["Pizzeria | None"] = relationship(back_populates="photos")
    tags: Mapped[list["PhotoTag"]] = relationship(
        back_populates="photo", cascade="all, delete-orphan"
    )
    flags: Mapped[list["PhotoFlag"]] = relationship(
        back_populates="photo", cascade="all, delete-orphan"
    )

    @property
    def cdn_url(self) -> str | None:
        """Public (CDN-fronted, in real S3 mode) URL once processing has
        finished. None while awaiting upload/processing, or if rejected."""
        if self.status != PhotoStatus.ready:
            return None
        from app.storage import get_storage_client

        return get_storage_client().public_url(self.storage_key)


class PhotoTag(Base):
    """An AI-detected (or, in future, moderator-added) attribute tag on a
    photo (e.g. "burnt crust", "cheese browning")."""

    __tablename__ = "photo_tags"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    photo_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("photos.id"), nullable=False
    )
    label: Mapped[str] = mapped_column(String, nullable=False)
    confidence: Mapped[float] = mapped_column(nullable=False)
    source: Mapped[PhotoTagSource] = mapped_column(
        Enum(PhotoTagSource, name="photo_tag_source"),
        nullable=False,
        default=PhotoTagSource.ai,
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    photo: Mapped["Photo"] = relationship(back_populates="tags")


class PhotoFlag(Base):
    """A user-reported flag on a (potentially inappropriate) photo, awaiting
    admin/moderator review. Mirrors RatingFlag's shape/pattern but is kept
    in its own table/queue (photos have their own moderation decisions,
    e.g. "remove photo" vs. "delete rating")."""

    __tablename__ = "photo_flags"
    __table_args__ = (
        UniqueConstraint("photo_id", "flagged_by", name="uq_photo_flags_photo_user"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    photo_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("photos.id"), nullable=False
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

    photo: Mapped["Photo"] = relationship(back_populates="flags")


class ConciergeRole(str, enum.Enum):
    user = "user"
    assistant = "assistant"
    tool = "tool"


class ConciergeConversation(Base):
    """A single AI Concierge chat thread (Phase 6 — AI Concierge), owned by
    one user. Conversation history is persisted (rather than kept
    client-side only) so a chat survives a page refresh, same rationale as
    other durable per-user data in this app."""

    __tablename__ = "concierge_conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )

    messages: Mapped[list["ConciergeMessage"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ConciergeMessage.created_at",
    )


class ConciergeMessage(Base):
    """One turn in a concierge conversation: a user message, an assistant
    reply, or a tool-call result. Tool messages record which tool ran
    (``tool_name``) and its structured JSON output (``tool_payload``) so
    the frontend can re-render result cards from history, not just the
    assistant's prose."""

    __tablename__ = "concierge_messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("concierge_conversations.id"), nullable=False
    )
    role: Mapped[ConciergeRole] = mapped_column(
        Enum(ConciergeRole, name="concierge_role"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=True)
    tool_name: Mapped[str] = mapped_column(String, nullable=True)
    tool_payload: Mapped[dict] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    conversation: Mapped["ConciergeConversation"] = relationship(
        back_populates="messages"
    )
