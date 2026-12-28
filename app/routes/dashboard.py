"""Dashboard endpoints — totals and trends aggregated in SQL."""
from __future__ import annotations

import asyncio
import csv
import io

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.db import repository as repo

router = APIRouter(prefix="/api/dashboard")


@router.get("")
async def dashboard(date_from: str | None = None, date_to: str | None = None):
    loop = asyncio.get_running_loop()
    totals, signs, cages = await asyncio.gather(
        loop.run_in_executor(None, repo.get_dashboard, date_from, date_to),
        loop.run_in_executor(None, repo.get_sign_trends, date_from, date_to),
        loop.run_in_executor(None, repo.get_cages_needing_attention, 10),
    )
    return {
        "totals": totals.model_dump(),
        "sign_trends": signs,
        "cages_attention": cages,
    }


@router.get("/csv")
async def export_csv(date_from: str | None = None, date_to: str | None = None):
    loop = asyncio.get_running_loop()
    rows = await loop.run_in_executor(None, repo.list_scans, 1, 10_000, date_from, date_to)

    buf = io.StringIO()
    writer = csv.writer(buf, quoting=csv.QUOTE_ALL)
    writer.writerow(["time", "cage", "status", "summary", "verdict"])

    def _safe(v: object) -> str:
        s = str(v) if v is not None else ""
        # Prevent CSV formula injection
        if s and s[0] in ("=", "+", "-", "@"):
            s = "'" + s
        return s

    for r in rows:
        writer.writerow([
            _safe(r["at"]),
            _safe(r["cage"]),
            _safe(r["status"]),
            _safe(r.get("result", {}).get("summary", "")),
            _safe(r["verdict"]),
        ])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.read()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=flock-report.csv"},
    )
