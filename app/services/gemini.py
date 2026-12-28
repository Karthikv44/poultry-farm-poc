"""Async Gemini call with timeout and one retry."""
from __future__ import annotations

import asyncio
import logging
import pathlib
import time

from google import genai
from google.genai import types

from app.config import settings
from app.schemas import ScreenResult

logger = logging.getLogger(__name__)

_PROMPT = (pathlib.Path(__file__).parent.parent.parent / "prompts" / "screen.txt").read_text()

TIMEOUT_SECONDS = 30
RETRY_BACKOFF_SECONDS = 2


def _make_client() -> genai.Client:
    return genai.Client(api_key=settings.gemini_api_key or None)


_client: genai.Client | None = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = _make_client()
    return _client


async def _call_once(jpeg_bytes: bytes) -> ScreenResult:
    client = get_client()
    t0 = time.monotonic()
    response = await asyncio.wait_for(
        client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=[
                types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                _PROMPT,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ScreenResult,
            ),
        ),
        timeout=TIMEOUT_SECONDS,
    )
    latency = time.monotonic() - t0
    usage = getattr(response, "usage_metadata", None)
    logger.info(
        "gemini latency=%.2fs tokens_in=%s tokens_out=%s",
        latency,
        getattr(usage, "prompt_token_count", "?"),
        getattr(usage, "candidates_token_count", "?"),
    )
    return ScreenResult.model_validate_json(response.text)


async def screen_image(jpeg_bytes: bytes) -> ScreenResult:
    """Call Gemini with one retry on failure."""
    try:
        return await _call_once(jpeg_bytes)
    except (asyncio.TimeoutError, Exception) as exc:
        logger.warning("Gemini first attempt failed (%s), retrying in %ds…", exc, RETRY_BACKOFF_SECONDS)
        await asyncio.sleep(RETRY_BACKOFF_SECONDS)
        return await _call_once(jpeg_bytes)
