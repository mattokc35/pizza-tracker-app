"""Pluggable AI photo-tagging client (Phase 4 — Media).

Automatically detects/tags attributes from uploaded pizza photos (e.g.
"burnt crust", "cheese browning"). Structured the same way Auth0/geocoding
were stubbed: until a real vision provider is configured
(``settings.ai_tagging_provider == "stub"``, the default), tagging is
handled by a deterministic **fake** tagger — hashes the processed image
bytes into a reproducible small set of tags from a fixed pizza-attribute
vocabulary — so local dev/CI always has plausible tags to display and the
full upload -> processing -> tagging pipeline is exercisable without a
real API key.

To go live with a real vision provider (e.g. AWS Rekognition, given S3 is
already AWS):
1. Implement a new ``AITaggingClient`` (e.g. ``RekognitionTagger``) calling
   the real API and mapping its labels onto (a subset of) the vocabulary
   below (or a richer one).
2. Set AI_TAGGING_PROVIDER to select it in ``get_ai_tagging_client()``.
3. Nothing else needs to change: callers (app/tasks.py) only deal in
   ``PhotoTagResult`` objects.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Protocol

# Fixed vocabulary of pizza-photo attributes the stub tagger draws from.
# A real provider's labels would be mapped onto a similar (likely larger)
# vocabulary before being persisted as PhotoTag rows.
TAG_VOCABULARY: tuple[str, ...] = (
    "burnt crust",
    "golden crust",
    "cheese browning",
    "cheese pull",
    "sauce visible",
    "fresh basil",
    "pepperoni cups",
    "well-charred bottom",
    "soggy center",
    "evenly baked",
)

# How many tags the stub tagger attaches per photo.
_STUB_TAG_COUNT = 3


@dataclass
class PhotoTagResult:
    label: str
    confidence: float  # 0.0-1.0


class AITaggingClient(Protocol):
    def tag_image(self, data: bytes) -> list[PhotoTagResult]:
        ...


class StubAITagger:
    """Deterministic fake tagger: hashes the image bytes to pick a
    reproducible subset of ``TAG_VOCABULARY`` (and fake-but-stable
    confidence scores), so the same photo always gets the same tags.
    Clearly a stand-in for a real vision API — never used once
    AI_TAGGING_PROVIDER names a real provider."""

    def tag_image(self, data: bytes) -> list[PhotoTagResult]:
        if not data:
            return []
        digest = hashlib.sha256(data).digest()
        count = len(TAG_VOCABULARY)
        results: list[PhotoTagResult] = []
        seen: set[int] = set()
        for i in range(_STUB_TAG_COUNT):
            # Derive a distinct vocabulary index + confidence per slot from
            # non-overlapping chunks of the digest.
            idx_bytes = digest[i * 4 : i * 4 + 4]
            conf_bytes = digest[i * 4 + 16 : i * 4 + 20]
            index = int.from_bytes(idx_bytes, "big") % count
            while index in seen:
                index = (index + 1) % count
            seen.add(index)
            confidence = 0.6 + (int.from_bytes(conf_bytes, "big") / 2**32) * 0.4
            results.append(
                PhotoTagResult(
                    label=TAG_VOCABULARY[index], confidence=round(confidence, 2)
                )
            )
        return results


def get_ai_tagging_client() -> AITaggingClient:
    """Factory: returns the configured AI tagging client, always falling
    back to the stub tagger if no real provider is configured."""
    return StubAITagger()
