"""AI Concierge orchestration (Phase 6 — AI Concierge): the LLM<->tool
calling loop, conversation persistence, and rate limiting.
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.cache import get_cache_client
from app.concierge.tools import TOOL_EXECUTORS, TOOL_SPECS
from app.config import settings
from app.llm import Message, get_llm_client
from app.models import ConciergeConversation, ConciergeMessage, ConciergeRole, User

_SYSTEM_PROMPT = (
    "You are the Pizza Tracker AI Concierge: a friendly assistant that "
    "helps users find real pizzerias using the app's own data. You can "
    "chat normally about anything (greetings, small talk, thanks, "
    "general questions) — only call a tool when the user is actually "
    "asking to find, search for, or get recommendations for pizzerias. "
    "Never invent pizzeria names, addresses, or ratings: always use tool "
    "results as the source of truth, and say so if a search returns "
    "nothing."
)


class ConciergeRateLimitExceeded(Exception):
    pass


def _rate_limit_check(user_id: uuid.UUID) -> None:
    cache = get_cache_client()
    now_minute = int(time.time() // 60)
    now_day = int(time.time() // 86400)
    minute_key = f"concierge:rl:min:{user_id}:{now_minute}"
    day_key = f"concierge:rl:day:{user_id}:{now_day}"

    minute_count = (cache.get_json(minute_key) or 0) + 1
    day_count = (cache.get_json(day_key) or 0) + 1

    if minute_count > settings.concierge_rate_limit_per_minute:
        raise ConciergeRateLimitExceeded(
            f"Too many messages — limit is "
            f"{settings.concierge_rate_limit_per_minute} per minute."
        )
    if day_count > settings.concierge_rate_limit_per_day:
        raise ConciergeRateLimitExceeded(
            f"Daily concierge message limit reached "
            f"({settings.concierge_rate_limit_per_day}/day)."
        )

    cache.set_json(minute_key, minute_count, ttl_seconds=60)
    cache.set_json(day_key, day_count, ttl_seconds=86400)


@dataclass
class ConciergeReply:
    conversation_id: uuid.UUID
    reply: str
    results: list[dict]


def _get_or_create_conversation(
    db: Session, user: User, conversation_id: uuid.UUID | None
) -> ConciergeConversation:
    if conversation_id is not None:
        conversation = db.get(ConciergeConversation, conversation_id)
        if conversation is not None and conversation.user_id == user.id:
            return conversation
    conversation = ConciergeConversation(user_id=user.id)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def _history_as_messages(conversation: ConciergeConversation) -> list[Message]:
    messages: list[Message] = []
    for m in conversation.messages:
        if m.role == ConciergeRole.user:
            messages.append({"role": "user", "content": m.content})
        elif m.role == ConciergeRole.assistant:
            messages.append({"role": "assistant", "content": m.content})
        # Prior tool turns aren't replayed to the LLM as tool messages
        # (their tool_call_id pairing isn't preserved across requests);
        # the assistant's own summarizing reply already captures them for
        # context in later turns.
    return messages


def send_message(
    db: Session, user: User, conversation_id: uuid.UUID | None, text: str
) -> ConciergeReply:
    _rate_limit_check(user.id)

    conversation = _get_or_create_conversation(db, user, conversation_id)

    user_message = ConciergeMessage(
        conversation_id=conversation.id, role=ConciergeRole.user, content=text
    )
    db.add(user_message)
    db.commit()

    history = _history_as_messages(conversation)
    messages: list[Message] = [{"role": "system", "content": _SYSTEM_PROMPT}]
    messages.extend(history)

    llm = get_llm_client()
    all_results: list[dict] = []
    final_text = ""

    for _hop in range(settings.concierge_max_tool_hops):
        response = llm.chat(messages, TOOL_SPECS)

        if not response.tool_calls:
            final_text = response.content or ""
            break

        # Record the assistant's tool-call request, then execute each tool
        # and feed its result back as a "tool" message for the next hop.
        messages.append(
            {
                "role": "assistant",
                "content": response.content,
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": json.dumps(call.arguments),
                        },
                    }
                    for call in response.tool_calls
                ],
            }
        )

        for call in response.tool_calls:
            executor = TOOL_EXECUTORS.get(call.name)
            if executor is None:
                tool_result = {"items": [], "result_count": 0, "error": "unknown tool"}
            else:
                tool_result = executor(db, user, call.arguments)

            all_results.extend(tool_result.get("items", []))

            db.add(
                ConciergeMessage(
                    conversation_id=conversation.id,
                    role=ConciergeRole.tool,
                    content=None,
                    tool_name=call.name,
                    tool_payload=tool_result,
                )
            )

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "name": call.name,
                    "result_count": tool_result.get("result_count"),
                    "content": json.dumps(tool_result),
                }
            )
        db.commit()
    else:
        # Exhausted the hop budget without a final text reply.
        final_text = (
            "I found some results but ran out of lookups for this turn — "
            "here's what I have so far."
        )

    assistant_message = ConciergeMessage(
        conversation_id=conversation.id,
        role=ConciergeRole.assistant,
        content=final_text,
    )
    db.add(assistant_message)
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()

    return ConciergeReply(
        conversation_id=conversation.id, reply=final_text, results=all_results
    )
