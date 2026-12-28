"""Async Groq vision call with timeout and one retry.

Model: qwen/qwen3.8-27b (free-tier vision model on Groq).
Uses the OpenAI-compatible chat completions endpoint via the groq SDK.
Images are sent as base64 data URIs.

The model sometimes invents its own field names or structure even when asked
for JSON mode, so we apply a lenient normaliser before Pydantic validation.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import pathlib
import time
from typing import Any

from groq import AsyncGroq
from pydantic import ValidationError

from app.config import settings
from app.schemas import ScreenResult

logger = logging.getLogger(__name__)

_SCREEN_PROMPT = (
    pathlib.Path(__file__).parent.parent.parent / "prompts" / "screen.txt"
).read_text()

# System message: role + strict JSON contract with a filled-in example.
_SYSTEM = """\
You are a veterinary screening assistant for caged layer hens.
You must respond with ONLY a JSON object — no prose, no markdown, no extra keys.

The JSON object must have EXACTLY these top-level keys:
  image_quality   — string, one of: "good" | "poor"
  birds_visible   — integer, number of birds you can see
  status          — string, one of: "healthy" | "review" | "urgent" | "cant_tell"
  summary         — string, one sentence, plain English, under 30 words
  flagged_birds   — array of bird objects (empty array [] if none flagged)
  retake_tip      — string, short tip for a better photo, or "" if none

Each object in flagged_birds must have EXACTLY these keys:
  box_2d       — array of 4 integers [ymin, xmin, ymax, xmax] scaled 0-1000
  signs        — array of sign strings (see allowed values below)
  note         — string, one sentence about this bird, under 30 words
  confidence   — string, one of: "low" | "medium" | "high"

Allowed sign values (use these exact strings):
  "drooping_wing", "hunched_posture", "closed_or_swollen_eye",
  "swollen_face", "discolored_comb_or_wattle", "twisted_neck", "ruffled_feathers"

Example of a valid response:
{
  "image_quality": "good",
  "birds_visible": 6,
  "status": "review",
  "summary": "One bird has a closed eye and ruffled feathers.",
  "flagged_birds": [
    {
      "box_2d": [120, 300, 480, 650],
      "signs": ["closed_or_swollen_eye", "ruffled_feathers"],
      "note": "Eye fully closed, feathers raised. Could be early illness.",
      "confidence": "medium"
    }
  ],
  "retake_tip": "Retake in a few minutes to check if posture has changed."
}
"""

TIMEOUT_SECONDS = 45
RETRY_BACKOFF_SECONDS = 3

_client: AsyncGroq | None = None


def get_client() -> AsyncGroq:
    global _client
    if _client is None:
        _client = AsyncGroq(api_key=settings.groq_api_key)
    return _client


# ---------------------------------------------------------------------------
# Lenient normaliser — maps common alternate field names to our schema
# ---------------------------------------------------------------------------

_SIGN_ALIASES: dict[str, str] = {
    "drooping wing": "drooping_wing",
    "hunched posture": "hunched_posture",
    "closed or swollen eye": "closed_or_swollen_eye",
    "closed/swollen eye": "closed_or_swollen_eye",
    "swollen face": "swollen_face",
    "discolored comb or wattle": "discolored_comb_or_wattle",
    "discolored comb/wattle": "discolored_comb_or_wattle",
    "twisted neck": "twisted_neck",
    "ruffled feathers": "ruffled_feathers",
}

_VALID_SIGNS = set(_SIGN_ALIASES.values())
_VALID_STATUS = {"healthy", "review", "urgent", "cant_tell"}
_VALID_QUALITY = {"good", "poor"}
_VALID_CONF = {"low", "medium", "high"}


def _normalise_sign(s: str) -> str:
    s = s.strip().lower().replace("-", "_")
    return _SIGN_ALIASES.get(s.replace("_", " "), s)


def _normalise_bird(raw: dict[str, Any]) -> dict[str, Any]:
    # box_2d: accept box, bbox, bounding_box, coordinates
    box = (
        raw.get("box_2d")
        or raw.get("bbox")
        or raw.get("bounding_box")
        or raw.get("box")
        or raw.get("coordinates")
        or [0, 0, 1000, 1000]
    )
    if isinstance(box, dict):
        # e.g. {"ymin":..., "xmin":..., "ymax":..., "xmax":...}
        box = [box.get("ymin", 0), box.get("xmin", 0), box.get("ymax", 1000), box.get("xmax", 1000)]

    signs_raw = raw.get("signs") or raw.get("flags") or raw.get("issues") or []
    signs = [_normalise_sign(s) for s in signs_raw if isinstance(s, str)]
    signs = [s for s in signs if s in _VALID_SIGNS]

    # confidence: some models put it per-sign; take first or default medium
    conf_raw = raw.get("confidence") or raw.get("certainty") or "medium"
    if isinstance(conf_raw, list):
        conf_raw = conf_raw[0] if conf_raw else "medium"
    conf = str(conf_raw).strip().lower()
    if conf not in _VALID_CONF:
        conf = "medium"

    return {
        "box_2d": [int(v) for v in box[:4]],
        "signs": signs,
        "note": str(raw.get("note") or raw.get("description") or raw.get("comment") or ""),
        "confidence": conf,
    }


def _normalise(raw: dict[str, Any]) -> dict[str, Any]:
    # Top-level status: might be missing, or might only exist per-bird
    status = str(raw.get("status") or "").lower()
    if status not in _VALID_STATUS:
        # Derive from flagged_birds
        birds_raw = (
            raw.get("flagged_birds")
            or raw.get("birds")
            or raw.get("flagged")
            or []
        )
        has_urgent = any(
            s in str(b)
            for b in birds_raw
            for s in ("twisted_neck", "swollen_face", "discolored_comb")
        )
        status = "urgent" if has_urgent else ("review" if birds_raw else "healthy")

    quality = str(raw.get("image_quality") or raw.get("quality") or "good").lower()
    if quality not in _VALID_QUALITY:
        quality = "good"

    birds_raw = (
        raw.get("flagged_birds")
        or raw.get("birds")
        or raw.get("flagged")
        or []
    )
    flagged = [_normalise_bird(b) for b in birds_raw if isinstance(b, dict)]
    # Drop birds with no recognised signs after normalisation
    flagged = [b for b in flagged if b["signs"]]

    return {
        "image_quality": quality,
        "birds_visible": int(raw.get("birds_visible") or raw.get("total_birds") or raw.get("num_birds") or 0),
        "status": status,
        "summary": str(raw.get("summary") or raw.get("description") or raw.get("observation") or ""),
        "flagged_birds": flagged,
        "retake_tip": str(raw.get("retake_tip") or raw.get("tip") or raw.get("recommendation") or ""),
    }


# ---------------------------------------------------------------------------
# API call
# ---------------------------------------------------------------------------

async def _call_once(jpeg_bytes: bytes) -> ScreenResult:
    b64 = base64.b64encode(jpeg_bytes).decode()
    data_uri = f"data:image/jpeg;base64,{b64}"

    t0 = time.monotonic()
    response = await asyncio.wait_for(
        get_client().chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": _SCREEN_PROMPT},
                        {"type": "image_url", "image_url": {"url": data_uri}},
                    ],
                },
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_completion_tokens=1024,
        ),
        timeout=TIMEOUT_SECONDS,
    )
    latency = time.monotonic() - t0
    usage = response.usage
    logger.info(
        "groq latency=%.2fs tokens_in=%s tokens_out=%s",
        latency,
        getattr(usage, "prompt_tokens", "?"),
        getattr(usage, "completion_tokens", "?"),
    )

    raw_text = response.choices[0].message.content or ""
    # Strip any thinking preamble — real JSON starts at first '{'
    brace = raw_text.find("{")
    if brace > 0:
        raw_text = raw_text[brace:]

    try:
        raw_dict = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Groq response is not valid JSON: {exc}\n\nRaw: {raw_text[:400]}") from exc

    normalised = _normalise(raw_dict)
    logger.debug("Groq normalised output: %s", normalised)

    try:
        return ScreenResult.model_validate(normalised)
    except ValidationError as exc:
        raise ValueError(f"Groq output failed validation after normalisation: {exc}") from exc


async def screen_image(jpeg_bytes: bytes) -> ScreenResult:
    """Call Groq with one retry on failure."""
    try:
        return await _call_once(jpeg_bytes)
    except (asyncio.TimeoutError, Exception) as exc:
        logger.warning(
            "Groq first attempt failed (%s), retrying in %ds…", exc, RETRY_BACKOFF_SECONDS
        )
        await asyncio.sleep(RETRY_BACKOFF_SECONDS)
        return await _call_once(jpeg_bytes)
