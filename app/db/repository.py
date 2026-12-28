"""Database access layer.

Uses sqlite3 locally, or libsql-client (Turso) when TURSO_DATABASE_URL is set.
All methods are synchronous; call them from run_in_executor when needed.
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
from datetime import date, datetime, timezone
from typing import Any

from app.config import settings
from app.schemas import DashboardTotals, ScreenResult, ScanRow

_SCHEMA = (pathlib.Path(__file__).parent / "schema.sql").read_text()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(_SCHEMA)
    return conn


# Module-level connection (created once per process)
_conn: sqlite3.Connection | None = None


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = _connect()
    return _conn


# ---------------------------------------------------------------------------
# Writes
# ---------------------------------------------------------------------------

def insert_scan(
    cage: str,
    status: str,
    result: ScreenResult,
    thumb_bytes: bytes,
) -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO scans (at, cage, status, result, thumb) VALUES (?, ?, ?, ?, ?)",
        (
            datetime.now(timezone.utc).isoformat(),
            cage[:40],
            status,
            result.model_dump_json(),
            thumb_bytes,
        ),
    )
    conn.commit()
    return cur.lastrowid  # type: ignore[return-value]


def set_verdict(scan_id: int, verdict: str) -> None:
    conn = get_conn()
    conn.execute("UPDATE scans SET verdict = ? WHERE id = ?", (verdict, scan_id))
    conn.commit()


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

def count_scans_today() -> int:
    conn = get_conn()
    today = date.today().isoformat()
    row = conn.execute(
        "SELECT COUNT(*) FROM scans WHERE at >= ?", (today,)
    ).fetchone()
    return int(row[0])


def get_scan(scan_id: int) -> ScanRow | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
    if row is None:
        return None
    return _row_to_scan(row)


def list_scans(
    page: int = 1,
    page_size: int = 30,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict[str, Any]]:
    """Return lightweight scan list (no thumb bytes)."""
    conn = get_conn()
    params: list[Any] = []
    where = []
    if date_from:
        where.append("at >= ?")
        params.append(date_from)
    if date_to:
        # Include the full end day
        where.append("at < ?")
        params.append(date_to + "T23:59:59Z")
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    offset = (page - 1) * page_size
    rows = conn.execute(
        f"SELECT id, at, cage, status, result, verdict FROM scans {clause} "  # noqa: S608
        "ORDER BY id DESC LIMIT ? OFFSET ?",
        [*params, page_size, offset],
    ).fetchall()
    return [
        {
            "id": r["id"],
            "at": r["at"],
            "cage": r["cage"],
            "status": r["status"],
            "result": json.loads(r["result"]),
            "verdict": r["verdict"],
        }
        for r in rows
    ]


def get_thumb(scan_id: int) -> bytes | None:
    conn = get_conn()
    row = conn.execute("SELECT thumb FROM scans WHERE id = ?", (scan_id,)).fetchone()
    return bytes(row["thumb"]) if row and row["thumb"] else None


def get_dashboard(
    date_from: str | None = None,
    date_to: str | None = None,
) -> DashboardTotals:
    conn = get_conn()
    params: list[Any] = []
    where = []
    if date_from:
        where.append("at >= ?")
        params.append(date_from)
    if date_to:
        where.append("at < ?")
        params.append(date_to + "T23:59:59Z")
    clause = ("WHERE " + " AND ".join(where)) if where else ""

    row = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total,
            SUM(status = 'urgent')    AS urgent,
            SUM(status = 'review')    AS review,
            SUM(status = 'cant_tell') AS cant_tell,
            SUM(status = 'healthy')   AS healthy,
            SUM(verdict = 'correct')  AS correct,
            SUM(verdict = 'wrong')    AS wrong
        FROM scans {clause}
        """,  # noqa: S608
        params,
    ).fetchone()

    return DashboardTotals(
        total=row["total"] or 0,
        urgent=row["urgent"] or 0,
        review=row["review"] or 0,
        cant_tell=row["cant_tell"] or 0,
        healthy=row["healthy"] or 0,
        correct=row["correct"] or 0,
        wrong=row["wrong"] or 0,
    )


def get_sign_trends(
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, int]:
    """Count occurrences of each sign across all flagged birds."""
    conn = get_conn()
    params: list[Any] = []
    where = []
    if date_from:
        where.append("at >= ?")
        params.append(date_from)
    if date_to:
        where.append("at < ?")
        params.append(date_to + "T23:59:59Z")
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    rows = conn.execute(
        f"SELECT result FROM scans {clause}", params  # noqa: S608
    ).fetchall()

    counts: dict[str, int] = {}
    for r in rows:
        result = json.loads(r["result"])
        for bird in result.get("flagged_birds", []):
            for sign in bird.get("signs", []):
                counts[sign] = counts.get(sign, 0) + 1
    return counts


def get_cages_needing_attention(limit: int = 10) -> list[dict[str, Any]]:
    """Cages with the most recent urgent or review scans."""
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT cage, MAX(at) AS last_at, COUNT(*) AS count
        FROM scans
        WHERE status IN ('urgent', 'review')
        GROUP BY cage
        ORDER BY last_at DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _row_to_scan(row: sqlite3.Row) -> ScanRow:
    return ScanRow(
        id=row["id"],
        at=row["at"],
        cage=row["cage"],
        status=row["status"],
        result=ScreenResult.model_validate_json(row["result"]),
        verdict=row["verdict"],
    )
