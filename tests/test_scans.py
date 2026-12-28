"""Tests for scan endpoints — LLM provider is mocked."""
from __future__ import annotations

import io
from contextlib import contextmanager
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.schemas import BirdResult, ScreenResult

client = TestClient(app)


@contextmanager
def isolated_db(tmp_path):
    """Patch settings.db_path and reset the DB connection singleton."""
    import app.db.repository as repo
    import app.config as cfg

    db_file = str(tmp_path / "test.db")
    orig = cfg.settings.db_path
    cfg.settings.db_path = db_file
    old_conn = repo._conn
    repo._conn = None
    try:
        yield db_file
    finally:
        if repo._conn is not None:
            try:
                repo._conn.close()
            except Exception:
                pass
        repo._conn = old_conn
        cfg.settings.db_path = orig


def mock_screener(result=None, raises=None):
    """Patch _get_screener so it returns a mock that yields `result` or raises `raises`."""
    screen_mock = AsyncMock(return_value=result, side_effect=raises)
    return patch("app.routes.scans._get_screener", return_value=screen_mock)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_jpeg(size: int = 100) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (size, size), color=(100, 150, 100)).save(buf, "JPEG")
    return buf.getvalue()


def _healthy_result() -> ScreenResult:
    return ScreenResult(
        image_quality="good",
        birds_visible=5,
        status="healthy",
        summary="All birds look healthy.",
        flagged_birds=[],
        retake_tip="",
    )


def _urgent_result() -> ScreenResult:
    return ScreenResult(
        image_quality="good",
        birds_visible=5,
        status="urgent",
        summary="One bird has a twisted neck.",
        flagged_birds=[
            BirdResult(
                box_2d=[100, 200, 300, 400],
                signs=["twisted_neck"],
                note="Severe head tilt noted.",
                confidence="high",
            )
        ],
        retake_tip="Retake in a few minutes to confirm posture.",
    )


# ---------------------------------------------------------------------------
# POST /api/scan
# ---------------------------------------------------------------------------

class TestScan:
    def test_healthy_scan(self, tmp_path):
        with isolated_db(tmp_path), mock_screener(_healthy_result()):
            resp = client.post(
                "/api/scan",
                files={"photo": ("test.jpg", _make_jpeg(), "image/jpeg")},
                data={"cage": "A-01"},
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "healthy"
        assert body["birds_visible"] == 5
        assert isinstance(body["id"], int)

    def test_urgent_scan(self, tmp_path):
        with isolated_db(tmp_path), mock_screener(_urgent_result()):
            resp = client.post(
                "/api/scan",
                files={"photo": ("test.jpg", _make_jpeg(), "image/jpeg")},
                data={"cage": "B-07"},
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "urgent"
        assert len(body["flagged_birds"]) == 1
        assert "twisted_neck" in body["flagged_birds"][0]["signs"]

    def test_oversized_upload(self, tmp_path):
        with isolated_db(tmp_path):
            resp = client.post(
                "/api/scan",
                files={"photo": ("big.jpg", b"x" * 12_100_000, "image/jpeg")},
                data={"cage": ""},
            )
        assert resp.status_code == 413

    def test_bad_file(self, tmp_path):
        with isolated_db(tmp_path):
            resp = client.post(
                "/api/scan",
                files={"photo": ("bad.jpg", b"not an image", "image/jpeg")},
                data={"cage": ""},
            )
        assert resp.status_code == 400

    def test_provider_failure_returns_502(self, tmp_path):
        with isolated_db(tmp_path), mock_screener(raises=RuntimeError("provider down")):
            resp = client.post(
                "/api/scan",
                files={"photo": ("test.jpg", _make_jpeg(), "image/jpeg")},
                data={"cage": ""},
            )
        assert resp.status_code == 502


# ---------------------------------------------------------------------------
# GET /api/scans
# ---------------------------------------------------------------------------

class TestListScans:
    def test_empty_list(self, tmp_path):
        with isolated_db(tmp_path):
            resp = client.get("/api/scans")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_scan_appears_in_list(self, tmp_path):
        with isolated_db(tmp_path), mock_screener(_healthy_result()):
            client.post(
                "/api/scan",
                files={"photo": ("test.jpg", _make_jpeg(), "image/jpeg")},
                data={"cage": "C-03"},
            )
            resp = client.get("/api/scans")
        assert resp.status_code == 200
        rows = resp.json()
        assert len(rows) == 1
        assert rows[0]["cage"] == "C-03"


# ---------------------------------------------------------------------------
# POST /api/scans/{id}/verdict
# ---------------------------------------------------------------------------

class TestVerdict:
    def test_set_verdict(self, tmp_path):
        with isolated_db(tmp_path), mock_screener(_healthy_result()):
            scan_resp = client.post(
                "/api/scan",
                files={"photo": ("test.jpg", _make_jpeg(), "image/jpeg")},
                data={"cage": "D-01"},
            )
            scan_id = scan_resp.json()["id"]
            resp = client.post(f"/api/scans/{scan_id}/verdict", data={"value": "correct"})
        assert resp.status_code == 200
        assert resp.json()["ok"] is True


# ---------------------------------------------------------------------------
# GET /api/scans/{id}/thumb
# ---------------------------------------------------------------------------

class TestThumb:
    def test_thumb_returns_jpeg(self, tmp_path):
        with isolated_db(tmp_path), mock_screener(_healthy_result()):
            scan_resp = client.post(
                "/api/scan",
                files={"photo": ("test.jpg", _make_jpeg(), "image/jpeg")},
                data={"cage": "E-05"},
            )
            scan_id = scan_resp.json()["id"]
            resp = client.get(f"/api/scans/{scan_id}/thumb")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/jpeg"


# ---------------------------------------------------------------------------
# GET /api/dashboard
# ---------------------------------------------------------------------------

class TestDashboard:
    def test_dashboard_totals(self, tmp_path):
        with isolated_db(tmp_path), mock_screener(_urgent_result()):
            client.post(
                "/api/scan",
                files={"photo": ("test.jpg", _make_jpeg(), "image/jpeg")},
                data={"cage": "F-01"},
            )
            resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        body = resp.json()
        assert body["totals"]["total"] == 1
        assert body["totals"]["urgent"] == 1
        assert body["totals"]["healthy"] == 0


# ---------------------------------------------------------------------------
# Provider selection
# ---------------------------------------------------------------------------

class TestProviderSelection:
    def test_groq_selected_when_groq_key_set(self, tmp_path):
        import app.config as cfg
        orig = cfg.settings.groq_api_key
        cfg.settings.groq_api_key = "gsk_test"
        try:
            from app.routes.scans import _get_screener
            from app.services import groq as groq_mod
            assert _get_screener() is groq_mod.screen_image
        finally:
            cfg.settings.groq_api_key = orig

    def test_gemini_selected_when_no_groq_key(self, tmp_path):
        import app.config as cfg
        orig = cfg.settings.groq_api_key
        cfg.settings.groq_api_key = ""
        try:
            from app.routes.scans import _get_screener
            from app.services import gemini as gemini_mod
            assert _get_screener() is gemini_mod.screen_image
        finally:
            cfg.settings.groq_api_key = orig
