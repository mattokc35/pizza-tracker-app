"""Pydantic request/response schemas."""
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models import UserRole


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    auth0_sub: str
    username: str
    email: str
    role: UserRole
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Pizzerias
# ---------------------------------------------------------------------------
class PizzeriaCreate(BaseModel):
    name: str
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


class RatingListOut(BaseModel):
    items: list[RatingOut]
    average_rating: Optional[float] = None
