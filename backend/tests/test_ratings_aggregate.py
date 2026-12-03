"""Unit tests for the rating aggregate-computation logic (app.crud)."""
import uuid

import pytest

from app.crud import (
    compute_pizzeria_average_rating,
    compute_rating_overall,
    compute_slice_average_rating,
)
from app.models import Pizzeria, Rating, Slice, User


def _make_user(db):
    user = User(
        auth0_sub=f"auth0|{uuid.uuid4()}",
        username=f"user_{uuid.uuid4().hex[:8]}",
        email=f"{uuid.uuid4().hex[:8]}@example.com",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _make_pizzeria(db, user):
    pizzeria = Pizzeria(name="Test Pizzeria", created_by=user.id)
    db.add(pizzeria)
    db.commit()
    db.refresh(pizzeria)
    return pizzeria


def _make_slice(db, pizzeria, user, style_name="Neapolitan"):
    slice_ = Slice(pizzeria_id=pizzeria.id, style_name=style_name, created_by=user.id)
    db.add(slice_)
    db.commit()
    db.refresh(slice_)
    return slice_


def _rating_kwargs(**overrides):
    """All 19 required attributes defaulted to 3, plus overrides."""
    from app.models import REQUIRED_RATING_FIELDS

    kwargs = {field: 3 for field in REQUIRED_RATING_FIELDS}
    kwargs.update(overrides)
    return kwargs


def test_compute_rating_overall_averages_required_fields():
    rating = Rating(**_rating_kwargs(crust_flavor=5, crust_texture=1))
    # (5 + 1 + 3*17) / 19 == 3.0 exactly since we only bumped one up/one down.
    assert compute_rating_overall(rating) == 3.0


def test_compute_rating_overall_ignores_optional_fields():
    base = Rating(**_rating_kwargs())
    base.reheat_quality = None
    base.speed_of_service = None
    with_optionals = Rating(**_rating_kwargs())
    with_optionals.reheat_quality = 5
    with_optionals.speed_of_service = 5

    # Optional fields must not affect the "overall" calculation.
    assert compute_rating_overall(base) == compute_rating_overall(with_optionals)


def test_compute_slice_average_rating_no_ratings_returns_none(db_session):
    user = _make_user(db_session)
    pizzeria = _make_pizzeria(db_session, user)
    slice_ = _make_slice(db_session, pizzeria, user)

    assert compute_slice_average_rating(db_session, slice_.id) is None


def test_compute_slice_average_rating_averages_multiple_ratings(db_session):
    user = _make_user(db_session)
    pizzeria = _make_pizzeria(db_session, user)
    slice_ = _make_slice(db_session, pizzeria, user)

    r1 = Rating(slice_id=slice_.id, user_id=user.id, **_rating_kwargs())
    r2 = Rating(
        slice_id=slice_.id, user_id=user.id, **_rating_kwargs(crust_flavor=5)
    )
    db_session.add_all([r1, r2])
    db_session.commit()

    expected = (compute_rating_overall(r1) + compute_rating_overall(r2)) / 2
    actual = compute_slice_average_rating(db_session, slice_.id)
    assert actual == pytest.approx(expected)


def test_compute_pizzeria_average_rating_aggregates_across_slices(db_session):
    user = _make_user(db_session)
    pizzeria = _make_pizzeria(db_session, user)
    slice_a = _make_slice(db_session, pizzeria, user, style_name="Neapolitan")
    slice_b = _make_slice(db_session, pizzeria, user, style_name="Sicilian")

    db_session.add(
        Rating(slice_id=slice_a.id, user_id=user.id, **_rating_kwargs(value=1))
    )
    db_session.add(
        Rating(slice_id=slice_b.id, user_id=user.id, **_rating_kwargs(value=5))
    )
    db_session.commit()

    result = compute_pizzeria_average_rating(db_session, pizzeria.id)
    assert result == pytest.approx(3.0)


def test_compute_pizzeria_average_rating_no_slices_returns_none(db_session):
    user = _make_user(db_session)
    pizzeria = _make_pizzeria(db_session, user)

    assert compute_pizzeria_average_rating(db_session, pizzeria.id) is None
