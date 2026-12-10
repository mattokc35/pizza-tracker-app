"""Pluggable LLM client for the AI Concierge (Phase 6 — AI Concierge).

Structured the same way Auth0/geocoding/storage/AI-tagging were stubbed in
earlier phases: until a real OpenAI API key is configured
(``settings.concierge_llm_provider == "stub"``, the default), chat
responses are produced by a deterministic **fake** "LLM" that still calls
the real tool functions (search/near-me/recommendations — see
``app/concierge/tools.py``) based on simple keyword matching, so the full
chat -> tool-call -> structured-result pipeline is exercisable in local
dev/CI/pytest without a real API key or billing.

To go live with real OpenAI tool-calling:
1. Get an OpenAI API key.
2. Set CONCIERGE_LLM_PROVIDER=openai and OPENAI_API_KEY=<key> in the
   environment.
3. Nothing else needs to change: ``get_llm_client()`` picks the real
   client automatically, calling the chat-completions API with the tool
   schemas from ``app/concierge/tools.py``. A transient failure of that
   real call (network error, timeout, non-2xx) falls back to the stub for
   that turn (mirrors ``app/geocoding.py``'s ``FallbackGeocoder``) rather
   than silently passing off a different model's output as the configured
   provider's.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol

import httpx

from app.config import settings

# Chat message shape passed to/from the LLM client: OpenAI-style dicts,
# e.g. {"role": "user", "content": "..."} or
# {"role": "assistant", "content": None, "tool_calls": [...]} or
# {"role": "tool", "tool_call_id": "...", "content": "..."}.
Message = dict[str, Any]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    # Assistant's natural-language reply. May be empty/None when the model
    # only wants to make tool calls this turn.
    content: Optional[str]
    tool_calls: list[ToolCall] = field(default_factory=list)
    # "openai" for a real provider response, "stub" for the deterministic
    # fake. Not persisted as a message field by itself — informational for
    # logs/tests, same convention as GeocodeResult.source.
    source: str = "stub"


class LLMClient(Protocol):
    def chat(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> LLMResponse:
        ...


# ---------------------------------------------------------------------------
# Stub client
# ---------------------------------------------------------------------------
# Keyword -> tool name routing used by the stub "LLM". Checked in order;
# the first match wins. Deliberately simple/deterministic (no real NLU) —
# it exists only so the tool-calling loop is exercisable without a real
# model.
_NEAR_ME_PATTERN = re.compile(r"\bnear\b|\bclose to\b|\bnearby\b|\baround\b")
_RECOMMEND_PATTERN = re.compile(
    r"\brecommend\b|\bfor me\b|\bsuggest\b|\bmy taste\b|\bpersonalized\b"
)
# A small fixed vocabulary of crust/slice styles the stub recognizes well
# enough to extract a `slice_style` search argument, mirroring the
# existing Slice.style_name free-text field.
_STYLE_WORDS = (
    "thin crust",
    "thin-crust",
    "deep dish",
    "deep-dish",
    "neapolitan",
    "sicilian",
    "grandma",
    "wood fired",
    "wood-fired",
    "detroit",
    "new york",
    "ny style",
)
_VALUE_PATTERN = re.compile(r"\bvalue\b|\bcheap\b|\baffordable\b|\bbudget\b")
_PLACE_PATTERN = re.compile(
    r"(?:near|close to|around)\s+([A-Za-z][A-Za-z\s]{1,40}?)(?:[.!?]|$|\bwith\b)"
)


class StubLLMClient:
    """Deterministic fake "LLM": keyword-routes the latest user message to
    at most one tool call per turn, then (on the next loop iteration, once
    tool results are available) produces a canned natural-language reply
    referencing the real tool results. Falls back to plain conversational
    small talk (no tool call) when nothing pizza-search-shaped is
    detected, so banter/greetings still get a friendly reply instead of a
    forced tool call."""

    def chat(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> LLMResponse:
        tool_result_messages = [m for m in messages if m.get("role") == "tool"]
        if tool_result_messages:
            # We already ran a tool this conversation turn — summarize and
            # stop (stub never chains more than one tool call per turn).
            return LLMResponse(
                content=_summarize_tool_results(tool_result_messages),
                source="stub",
            )

        last_user_message = next(
            (m for m in reversed(messages) if m.get("role") == "user"), None
        )
        text = (last_user_message or {}).get("content") or ""
        lowered = text.lower()

        if _RECOMMEND_PATTERN.search(lowered):
            return LLMResponse(
                content=None,
                tool_calls=[
                    ToolCall(id="stub-1", name="get_recommendations", arguments={})
                ],
                source="stub",
            )

        style = next((word for word in _STYLE_WORDS if word in lowered), None)
        near_me = bool(_NEAR_ME_PATTERN.search(lowered))
        wants_value = bool(_VALUE_PATTERN.search(lowered))
        place_match = _PLACE_PATTERN.search(lowered)

        if style or near_me or wants_value:
            arguments: dict[str, Any] = {}
            if style:
                arguments["slice_style"] = style
            if wants_value:
                arguments["min_value"] = 7
            if place_match:
                arguments["place_name"] = place_match.group(1).strip()
            return LLMResponse(
                content=None,
                tool_calls=[
                    ToolCall(id="stub-1", name="search_pizzerias", arguments=arguments)
                ],
                source="stub",
            )

        # Plain conversation (greetings, thanks, off-topic chat) — no tool
        # call, just a friendly reply.
        return LLMResponse(
            content=(
                "Hey! I'm the pizza concierge \U0001f355 — ask me things like "
                "\"find me a thin-crust place near Hoboken with great value\" "
                "or \"what do you recommend for me?\" and I'll look up real "
                "results for you."
            ),
            source="stub",
        )


def _summarize_tool_results(tool_result_messages: list[Message]) -> str:
    last = tool_result_messages[-1]
    name = last.get("name", "that")
    count = last.get("result_count")
    if count == 0:
        return (
            "I couldn't find any pizzerias matching that — want to try "
            "different filters?"
        )
    if count is not None:
        plural = "s" if count != 1 else ""
        return f"Here's what I found ({count} result{plural}) using {name}:"
    return f"Here's what I found using {name}:"


# ---------------------------------------------------------------------------
# Real OpenAI client
# ---------------------------------------------------------------------------
class OpenAIClient:
    """Real tool-calling via OpenAI's chat-completions API, called with
    plain httpx (same low-dependency style as app/geocoding.py's
    GoogleGeocoder) rather than pulling in the full openai SDK."""

    def __init__(self, api_key: str, model: str, api_base: str):
        self._api_key = api_key
        self._model = model
        self._api_base = api_base.rstrip("/")

    def chat(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> LLMResponse:
        response = httpx.post(
            f"{self._api_base}/chat/completions",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self._model,
                "messages": messages,
                "tools": tools,
                "tool_choice": "auto",
            },
            timeout=20.0,
        )
        response.raise_for_status()
        data = response.json()
        choice = data["choices"][0]["message"]
        tool_calls = [
            ToolCall(
                id=call["id"],
                name=call["function"]["name"],
                arguments=_parse_tool_arguments(call["function"].get("arguments")),
            )
            for call in choice.get("tool_calls") or []
        ]
        return LLMResponse(
            content=choice.get("content"), tool_calls=tool_calls, source="openai"
        )


def _parse_tool_arguments(raw: Optional[str]) -> dict[str, Any]:
    import json

    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


class FallbackLLMClient:
    """Wraps a real LLM client; falls back to the deterministic stub
    whenever the real client fails transiently (network error, timeout,
    non-2xx), so a chat message never hard-fails just because the
    upstream LLM provider is unavailable or misbehaving — same pattern as
    app/geocoding.py's FallbackGeocoder."""

    def __init__(self, primary: LLMClient, fallback: LLMClient):
        self._primary = primary
        self._fallback = fallback

    def chat(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> LLMResponse:
        try:
            return self._primary.chat(messages, tools)
        except (httpx.HTTPError, KeyError, IndexError, ValueError):
            return self._fallback.chat(messages, tools)


def get_llm_client() -> LLMClient:
    """Factory: returns the configured LLM client, always falling back to
    the stub if the real provider isn't configured or fails transiently."""
    if settings.concierge_llm_provider == "openai" and settings.openai_api_key:
        return FallbackLLMClient(
            primary=OpenAIClient(
                api_key=settings.openai_api_key,
                model=settings.openai_model,
                api_base=settings.openai_api_base,
            ),
            fallback=StubLLMClient(),
        )
    return StubLLMClient()
