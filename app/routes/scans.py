"""Scan endpoints: submit photo, list history, record verdict, serve thumbnail."""
from __future__ import annotations

import asyncio
import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response

from app.config import settings
from app.db import repository as repo
from app.limits import check_daily_cap, limiter
from app.services import images

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def _get_screener():
    """Return the screen_image coroutine from whichever provider is configured.

    Priority: GROQ_API_KEY set → Groq; otherwise → Gemini.
    """
    if settings.groq_api_key:
        from app.services import groq as provider
        logger.debug("Using Groq provider (%s)", settings.groq_model)
    else:
        from app.services import gemini as provider
        logger.debug("Using Gemini provider (%s)", settings.gemini_model)
    return provider.screen_image


# ---------------------------------------------------------------------------
# POST /api/scan
# ---------------------------------------------------------------------------

@router.post("/scan")
@limiter.limit("20/minute")
async def scan(
    request: Request,  # required by slowapi
    photo: UploadFile = File(...),
    cage: str = Form(default=""),
    _cap: None = Depends(check_daily_cap),
):
    raw = await photo.read(13_000_000)  # read a byte more than max to detect oversize
    if len(raw) > 12_000_000:
        raise HTTPException(413, "Photo is larger than 12 MB")

    # Image work off the event loop
    loop = asyncio.get_running_loop()
    try:
        analysis_jpeg, thumb_jpeg = await loop.run_in_executor(None, images.prepare, raw)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    # Gemini call
    try:
        screen_image = _get_screener()
        result = await screen_image(analysis_jpeg)
    except Exception as exc:
        logger.error("Gemini failed: %s", exc)
        raise HTTPException(502, "Analysis failed — please try again.") from exc

    # Persist (off event loop)
    scan_id = await loop.run_in_executor(
        None, repo.insert_scan, cage, result.status, result, thumb_jpeg
    )

    return {"id": scan_id, **result.model_dump()}


# ---------------------------------------------------------------------------
# GET /api/scans
# ---------------------------------------------------------------------------

@router.get("/scans")
async def list_scans(
    page: int = 1,
    page_size: int = 30,
    date_from: str | None = None,
    date_to: str | None = None,
):
    if page < 1:
        raise HTTPException(400, "page must be ≥ 1")
    if not (1 <= page_size <= 100):
        raise HTTPException(400, "page_size must be 1–100")
    loop = asyncio.get_running_loop()
    rows = await loop.run_in_executor(
        None, repo.list_scans, page, page_size, date_from, date_to
    )
    return rows


# ---------------------------------------------------------------------------
# GET /api/scans/{id}/thumb
# ---------------------------------------------------------------------------

@router.get("/scans/{scan_id}/thumb")
async def get_thumb(scan_id: int):
    loop = asyncio.get_running_loop()
    data = await loop.run_in_executor(None, repo.get_thumb, scan_id)
    if data is None:
        raise HTTPException(404, "Thumbnail not found")
    return Response(content=data, media_type="image/jpeg")


# ---------------------------------------------------------------------------
# POST /api/scans/{id}/verdict
# ---------------------------------------------------------------------------

@router.post("/scans/{scan_id}/verdict")
async def set_verdict(
    scan_id: int,
    value: Annotated[Literal["correct", "wrong"], Form()],
):
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, repo.set_verdict, scan_id, value)
    return {"ok": True}
