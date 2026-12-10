"""Tests for the Phase 6 AI Concierge: the stub LLM<->tool-calling loop
(app.concierge.service / app.llm.StubLLMClient / app.concierge.tools),
rate limiting, and the /concierge API endpoints."""
import pytest

from app.cache import get_cache_client
from app.concierge.service import ConciergeRateLimitExceeded, send_message
from app.concierge.tools import get_pizzeria_detail, search_pizzerias
from app.config import settings
from app.models import ConciergeConversation, Pizzeria, Slice, User

_RATING_PAYLOAD_FIELDS = [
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
_RATING_PAYLOAD = {field: 8 for field in _RATING_PAYLOAD_FIELDS}


def _make_user(db, suffix):
    user = User(
        auth0_sub=f"auth0|{suffix}",
        username=f"user_{suffix}",
        email=f"{suffix}@example.com",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _make_pizzeria_with_slice(db, user, name, style_name="Thin Crust"):
    pizzeria = Pizzeria(name=name, created_by=user.id)
    db.add(pizzeria)
    db.commit()
    db.refresh(pizzeria)
    slice_ = Slice(pizzeria_id=pizzeria.id, style_name=style_name, created_by=user.id)
    db.add(slice_)
    db.commit()
    db.refresh(slice_)
    return pizzeria, slice_


# ---------------------------------------------------------------------------
# Tool executors (unit-level)
# ---------------------------------------------------------------------------
def test_search_pizzerias_filters_by_slice_style(db_session):
    user = _make_user(db_session, "search1")
    thin, _ = _make_pizzeria_with_slice(db_session, user, "Thin Place", "Thin Crust")
    _make_pizzeria_with_slice(db_session, user, "Deep Place", "Deep Dish")

    result = search_pizzerias(db_session, user, {"slice_style": "thin crust"})
    names = {item["name"] for item in result["items"]}
    assert names == {"Thin Place"}
    assert result["result_count"] == 1


def test_search_pizzerias_filters_by_min_value(db_session):
    user = _make_user(db_session, "search2")
    good, good_slice = _make_pizzeria_with_slice(db_session, user, "Good Value")
    bad, bad_slice = _make_pizzeria_with_slice(db_session, user, "Bad Value")

    from app.models import Rating

    db_session.add(
        Rating(
            slice_id=good_slice.id,
            user_id=user.id,
            **{**_RATING_PAYLOAD, "value": 9},
        )
    )
    db_session.add(
        Rating(
            slice_id=bad_slice.id,
            user_id=user.id,
            **{**_RATING_PAYLOAD, "value": 1},
        )
    )
    db_session.commit()

    result = search_pizzerias(db_session, user, {"min_value": 7})
    names = {item["name"] for item in result["items"]}
    assert names == {"Good Value"}


def test_get_pizzeria_detail_by_name(db_session):
    user = _make_user(db_session, "detail1")
    pizzeria, _ = _make_pizzeria_with_slice(db_session, user, "Findable Pizzeria")

    result = get_pizzeria_detail(db_session, user, {"name": "Findable"})
    assert result["result_count"] == 1
    assert result["items"][0]["name"] == "Findable Pizzeria"


def test_get_pizzeria_detail_not_found_returns_empty(db_session):
    user = _make_user(db_session, "detail2")
    result = get_pizzeria_detail(db_session, user, {"name": "Nonexistent"})
    assert result == {"items": [], "result_count": 0}


# ---------------------------------------------------------------------------
# Stub LLM <-> tool-calling loop (service-level)
# ---------------------------------------------------------------------------
def test_send_message_search_query_invokes_search_tool_and_persists(db_session):
    user = _make_user(db_session, "convo1")
    _make_pizzeria_with_slice(db_session, user, "Hoboken Thin Crust", "Thin Crust")

    reply = send_message(db_session, user, None, "find me a thin crust place")

    assert reply.reply  # non-empty assistant summary
    assert any(item["name"] == "Hoboken Thin Crust" for item in reply.results)

    conversation = db_session.get(ConciergeConversation, reply.conversation_id)
    assert conversation is not None
    roles = [m.role.value for m in conversation.messages]
    assert roles == ["user", "tool", "assistant"]


def test_send_message_plain_banter_does_not_call_a_tool(db_session):
    user = _make_user(db_session, "convo2")

    reply = send_message(db_session, user, None, "hey, how's it going?")

    assert reply.results == []
    assert "concierge" in reply.reply.lower() or "pizza" in reply.reply.lower()

    conversation = db_session.get(ConciergeConversation, reply.conversation_id)
    roles = [m.role.value for m in conversation.messages]
    assert roles == ["user", "assistant"]


def test_send_message_continues_existing_conversation(db_session):
    user = _make_user(db_session, "convo3")

    first = send_message(db_session, user, None, "hi there")
    second = send_message(db_session, user, first.conversation_id, "thanks!")

    assert first.conversation_id == second.conversation_id
    conversation = db_session.get(ConciergeConversation, first.conversation_id)
    assert len(conversation.messages) == 4  # user/assistant x2


def test_send_message_recommendations_query_invokes_recommendations_tool(db_session):
    user = _make_user(db_session, "convo4")

    reply = send_message(db_session, user, None, "what do you recommend for me?")

    conversation = db_session.get(ConciergeConversation, reply.conversation_id)
    tool_messages = [m for m in conversation.messages if m.role.value == "tool"]
    assert len(tool_messages) == 1
    assert tool_messages[0].tool_name == "get_recommendations"


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------
def test_send_message_enforces_per_minute_rate_limit(db_session, monkeypatch):
    user = _make_user(db_session, "ratelimit1")
    monkeypatch.setattr(settings, "concierge_rate_limit_per_minute", 2)

    send_message(db_session, user, None, "hi")
    send_message(db_session, user, None, "hi again")
    with pytest.raises(ConciergeRateLimitExceeded):
        send_message(db_session, user, None, "one too many")


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------
def test_concierge_messages_endpoint_roundtrip(client, claims_as):
    claims_as("auth0|concierge_api", "concierge_api@example.com", "concierge_api")

    resp = client.post("/concierge/messages", json={"message": "hello!"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["conversation_id"]
    assert body["results"] == []

    conversation_id = body["conversation_id"]
    resp = client.get(f"/concierge/conversations/{conversation_id}")
    assert resp.status_code == 200
    assert len(resp.json()["messages"]) == 2

    resp = client.get("/concierge/conversations")
    assert resp.status_code == 200
    assert any(c["id"] == conversation_id for c in resp.json()["items"])


def test_concierge_messages_endpoint_rate_limited(client, claims_as, monkeypatch):
    claims_as("auth0|concierge_rl", "concierge_rl@example.com", "concierge_rl")
    monkeypatch.setattr(settings, "concierge_rate_limit_per_minute", 1)

    assert client.post("/concierge/messages", json={"message": "hi"}).status_code == 200
    resp = client.post("/concierge/messages", json={"message": "hi again"})
    assert resp.status_code == 429


def test_concierge_conversation_not_visible_to_other_user(client, claims_as):
    claims_as("auth0|concierge_owner", "concierge_owner@example.com", "concierge_owner")
    conversation_id = client.post(
        "/concierge/messages", json={"message": "hello"}
    ).json()["conversation_id"]

    claims_as("auth0|concierge_intruder", "intruder@example.com", "concierge_intruder")
    resp = client.get(f"/concierge/conversations/{conversation_id}")
    assert resp.status_code == 404


@pytest.fixture(autouse=True)
def _reset_cache_between_tests():
    """The stub CacheClient is a module-level singleton shared across
    tests; clear its rate-limit keys so one test's message count doesn't
    leak into another's."""
    yield
    cache = get_cache_client()
    if hasattr(cache, "_store"):
        cache._store.clear()
