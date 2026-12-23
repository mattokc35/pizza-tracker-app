"""Pydantic request/response schemas."""
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models import (
    FlagReason,
    FlagStatus,
    ModerationActionType,
    PhotoModerationStatus,
    PhotoStatus,
    PhotoTagSource,
    UserRole,
)


# ---------------------------------------------------------------------------
# Photos (Phase 4 — Media)
# ---------------------------------------------------------------------------
class PhotoTagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    confidence: float
    source: PhotoTagSource


class PhotoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rating_id: uuid.UUID
    uploaded_by: uuid.UUID
    status: PhotoStatus
    moderation_status: PhotoModerationStatus
    width: Optional[int] = None
    height: Optional[int] = None
    # Public (CDN-fronted in real S3 mode) URL, populated once processing
    # has finished (status == ready); None while awaiting upload/processing
    # or if rejected.
    cdn_url: Optional[str] = None
    tags: list[PhotoTagOut] = Field(default_factory=list)
    created_at: datetime


class PhotoPresignRequest(BaseModel):
    content_type: str
    size_bytes: int = Field(gt=0)


class PhotoPresignOut(BaseModel):
    photo_id: uuid.UUID
    upload_url: str
    required_headers: dict[str, str]


class PhotoFlagCreate(BaseModel):
    reason: FlagReason
    notes: Optional[str] = Field(default=None, max_length=1000)


class PhotoFlagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    photo_id: uuid.UUID
    flagged_by: uuid.UUID
    reason: FlagReason
    status: FlagStatus
    notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[uuid.UUID] = None


class PhotoFlagQueueItemOut(PhotoFlagOut):
    photo: PhotoOut


class PhotoFlagQueueListOut(BaseModel):
    items: list[PhotoFlagQueueItemOut]
    total: int


class ResolvePhotoFlagRequest(BaseModel):
    action: str = Field(description="'dismiss' or 'remove_photo'")


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    auth0_sub: str
    username: str
    name: Optional[str] = None
    email: str
    role: UserRole
    created_at: datetime
    updated_at: datetime


class UserRoleUpdate(BaseModel):
    role: UserRole


class MyProfileUpdate(BaseModel):
    """Self-service edit: either/both field may be omitted to leave as-is."""

    username: Optional[str] = Field(default=None, min_length=1, max_length=50)
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)


class ProfileSyncIn(BaseModel):
    """Auth0-derived profile fields the frontend has (from the ID-token-
    backed session) but the backend can't see from the access token alone.
    Only used to fill in defaults; never overwrites a field the user has
    manually edited (see User.username_edited / User.name_edited)."""

    name: Optional[str] = None
    nickname: Optional[str] = None
    email: Optional[str] = None


class UserProfileOut(BaseModel):
    """Public profile: no auth0_sub/email (PII) exposed."""

    model_config = ConfigDict(from_attributes=True)

    username: str
    name: Optional[str] = None
    role: UserRole
    created_at: datetime
    rating_count: int
    pizzerias_rated_count: int
    badges: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Pizzerias
# ---------------------------------------------------------------------------
class PizzeriaCreate(BaseModel):
    name: str
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None


class PizzeriaUpdate(BaseModel):
    """All fields optional: admin/moderator edit endpoint, PATCH-style."""

    name: Optional[str] = None
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None


class PizzeriaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    # Populated only when the list was fetched via a "near me" geo-distance
    # search (lat/lng/radius_miles query params on GET /pizzerias).
    distance_miles: Optional[float] = None
    # Populated on every GET /pizzerias (list + near-me) response so the map
    # view can show a rating badge per pin without an extra round trip per
    # pizzeria. None means no ratings yet.
    average_rating: Optional[float] = None
    # CDN URL of the pizzeria's representative photo, if any (Phase 9 —
    # Google Places backfill). Read straight off the ORM's Pizzeria.photo_url
    # property (from_attributes); None for every pizzeria without an
    # imported pizzeria-level Photo row.
    photo_url: Optional[str] = None


class PizzeriaListOut(BaseModel):
    items: list[PizzeriaOut]
    total: int
    page: int
    page_size: int


class PizzeriaDetailOut(PizzeriaOut):
    slices: list["SliceOut"] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Slices
# ---------------------------------------------------------------------------
class SliceCreate(BaseModel):
    style_name: str


class SliceUpdate(BaseModel):
    style_name: Optional[str] = None


class SliceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pizzeria_id: uuid.UUID
    style_name: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    average_rating: Optional[float] = None


PizzeriaDetailOut.model_rebuild()


# ---------------------------------------------------------------------------
# Ratings
# ---------------------------------------------------------------------------
class RatingCreate(BaseModel):
    crust_flavor: int = Field(ge=0, le=10)
    crust_texture: int = Field(ge=0, le=10)
    crust_consistency: int = Field(ge=0, le=10)
    char_bake_level: int = Field(ge=0, le=10)
    chew_crispiness_balance: int = Field(ge=0, le=10)
    sauce_flavor: int = Field(ge=0, le=10)
    sauce_viscosity: int = Field(ge=0, le=10)
    sauce_sweetness_acidity: int = Field(ge=0, le=10)
    sauce_amount: int = Field(ge=0, le=10)
    cheese_quality: int = Field(ge=0, le=10)
    cheese_distribution: int = Field(ge=0, le=10)
    cheese_grease_level: int = Field(ge=0, le=10)
    cheese_browning: int = Field(ge=0, le=10)
    value: int = Field(ge=0, le=10)
    ingredient_quality: int = Field(ge=0, le=10)
    freshness: int = Field(ge=0, le=10)
    slice_size: int = Field(ge=0, le=10)
    serving_temperature: int = Field(ge=0, le=10)
    crust_topping_ratio: int = Field(ge=0, le=10)
    reheat_quality: Optional[int] = Field(default=None, ge=0, le=10)
    speed_of_service: Optional[int] = Field(default=None, ge=0, le=10)
    notes: Optional[str] = None


class RatingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slice_id: uuid.UUID
    user_id: uuid.UUID
    crust_flavor: int
    crust_texture: int
    crust_consistency: int
    char_bake_level: int
    chew_crispiness_balance: int
    sauce_flavor: int
    sauce_viscosity: int
    sauce_sweetness_acidity: int
    sauce_amount: int
    cheese_quality: int
    cheese_distribution: int
    cheese_grease_level: int
    cheese_browning: int
    value: int
    ingredient_quality: int
    freshness: int
    slice_size: int
    serving_temperature: int
    crust_topping_ratio: int
    reheat_quality: Optional[int] = None
    speed_of_service: Optional[int] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    # Only ready + moderation-visible photos (see Rating.visible_photos on
    # the ORM model) — not-yet-processed or removed photos aren't exposed
    # here.
    photos: list[PhotoOut] = Field(
        default_factory=list, validation_alias="visible_photos"
    )


class RatingListOut(BaseModel):
    items: list[RatingOut]
    average_rating: Optional[float] = None


# ---------------------------------------------------------------------------
# Rating flags / moderation
# ---------------------------------------------------------------------------
class RatingFlagCreate(BaseModel):
    reason: FlagReason
    notes: Optional[str] = Field(default=None, max_length=1000)


class RatingFlagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rating_id: uuid.UUID
    flagged_by: uuid.UUID
    reason: FlagReason
    status: FlagStatus
    notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[uuid.UUID] = None


class FlagQueueItemOut(RatingFlagOut):
    """A flag queue row enriched with just enough rating context for
    moderators to act without a second round trip per flag."""

    rating: RatingOut


class FlagQueueListOut(BaseModel):
    items: list[FlagQueueItemOut]
    total: int


class ResolveFlagRequest(BaseModel):
    action: str = Field(description="'dismiss' or 'delete_rating'")


# ---------------------------------------------------------------------------
# Recommendations (Phase 5 — Intelligence)
# ---------------------------------------------------------------------------
class AttributeWeightsIn(BaseModel):
    """All 20 attribute weights, 0-10 (importance, not a rating): 0 ignores
    the attribute entirely, 10 weighs it most heavily. Every field is
    required so a PUT always fully replaces the user's weight set."""

    crust_flavor: int = Field(ge=0, le=10)
    crust_texture: int = Field(ge=0, le=10)
    crust_consistency: int = Field(ge=0, le=10)
    char_bake_level: int = Field(ge=0, le=10)
    chew_crispiness_balance: int = Field(ge=0, le=10)
    sauce_flavor: int = Field(ge=0, le=10)
    sauce_viscosity: int = Field(ge=0, le=10)
    sauce_sweetness_acidity: int = Field(ge=0, le=10)
    sauce_amount: int = Field(ge=0, le=10)
    cheese_quality: int = Field(ge=0, le=10)
    cheese_distribution: int = Field(ge=0, le=10)
    cheese_grease_level: int = Field(ge=0, le=10)
    cheese_browning: int = Field(ge=0, le=10)
    value: int = Field(ge=0, le=10)
    ingredient_quality: int = Field(ge=0, le=10)
    freshness: int = Field(ge=0, le=10)
    slice_size: int = Field(ge=0, le=10)
    serving_temperature: int = Field(ge=0, le=10)
    crust_topping_ratio: int = Field(ge=0, le=10)
    reheat_quality: int = Field(ge=0, le=10)
    speed_of_service: int = Field(ge=0, le=10)


class AttributeWeightsOut(AttributeWeightsIn):
    """Same 20 fields as AttributeWeightsIn; a user with no customized
    weights yet gets the neutral default (5) for every field (see
    app.recommendations.get_user_weights) rather than a 404."""

    pass


class RecommendationOut(BaseModel):
    id: uuid.UUID
    name: str
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    # Overall (unweighted) average rating, same as PizzeriaOut.average_rating
    # elsewhere — shown for comparison alongside the personalized score.
    average_rating: Optional[float] = None
    # 0-10: the blended (or fallback) score this recommendation was ranked
    # by.
    personalized_score: float
    method: str = Field(description="'collaborative' or 'weighted_fallback'")
    attribute_score: Optional[float] = None
    collaborative_score: Optional[float] = None


class RecommendationListOut(BaseModel):
    items: list[RecommendationOut]
    method_summary: str = Field(
        description=(
            "'collaborative' if any item used collaborative filtering, "
            "else 'weighted_fallback' (cold start)"
        )
    )


class ModerationActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_id: uuid.UUID
    action: ModerationActionType
    target_type: str
    target_id: uuid.UUID
    notes: Optional[str] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# AI Concierge (Phase 6 — AI Concierge)
# ---------------------------------------------------------------------------
class ConciergeResultCardOut(BaseModel):
    """A single pizzeria "card" surfaced alongside the concierge's prose
    reply, built from a tool's structured result (see
    app/concierge/tools.py) — never free-form text from the LLM."""

    id: uuid.UUID
    name: str
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    average_rating: Optional[float] = None
    distance_miles: Optional[float] = None
    personalized_score: Optional[float] = None
    method: Optional[str] = None


class ConciergeMessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[uuid.UUID] = None


class ConciergeMessageOut(BaseModel):
    conversation_id: uuid.UUID
    reply: str
    results: list[ConciergeResultCardOut] = Field(default_factory=list)


class ConciergeConversationMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: Optional[str] = None
    tool_name: Optional[str] = None
    created_at: datetime


class ConciergeConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ConciergeConversationDetailOut(ConciergeConversationOut):
    messages: list[ConciergeConversationMessageOut] = Field(default_factory=list)


class ConciergeConversationListOut(BaseModel):
    items: list[ConciergeConversationOut]
