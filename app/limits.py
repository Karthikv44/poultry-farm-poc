"""Rate limiting and daily scan cap."""
from __future__ import annotations

from fastapi import HTTPException, Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings

limiter = Limiter(key_func=get_remote_address)


def check_daily_cap() -> None:
    """Raise 429 if the daily scan cap is reached."""
    from app.db.repository import count_scans_today

    count = count_scans_today()
    if count >= settings.daily_scan_limit:
        raise HTTPException(
            status_code=429,
            detail=f"Daily scan limit of {settings.daily_scan_limit} reached. Try again tomorrow.",
        )
