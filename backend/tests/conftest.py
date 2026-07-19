"""Shared test fixtures.

The provider is forced to ``mock`` (and any real key removed) *before* the app is
imported, so the whole suite runs offline, deterministically, with no API calls.
Persistence is pointed at a throwaway SQLite file (never Neon) so DB-backed
behaviour is exercised without any live database.
"""

from __future__ import annotations

import io
import os
import tempfile
import time
from pathlib import Path

import pytest

# Force offline mock mode + a local SQLite DB for the whole suite (before app import).
os.environ["MTO_PROVIDER"] = "mock"
os.environ.pop("GEMINI_API_KEY", None)

_DB_FILE = Path(tempfile.gettempdir()) / "mto_test.db"
_DB_FILE.unlink(missing_ok=True)
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_DB_FILE.as_posix()}"

from fastapi import Header  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.auth import require_user_id  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402

get_settings.cache_clear()


async def fake_require_user_id(x_user_id: str | None = Header(default=None)) -> str:
    """Test bypass for Clerk verification: owner comes from an X-User-Id header.

    Installed as a FastAPI dependency override so the offline suite never touches
    the network or needs a Clerk key, while still letting tests exercise per-owner
    behaviour by setting the header.
    """
    return x_user_id or "test-user"


# Bypass real Clerk JWT verification for the whole suite.
app.dependency_overrides[require_user_id] = fake_require_user_id


@pytest.fixture(scope="session")
def client():
    # The context manager runs the app lifespan, which creates the jobs table.
    with TestClient(app) as test_client:
        yield test_client
    # Best-effort cleanup; on Windows a worker thread may still hold the file.
    try:
        _DB_FILE.unlink(missing_ok=True)
    except PermissionError:
        pass


@pytest.fixture()
def png_bytes() -> bytes:
    """A small valid PNG standing in for an uploaded drawing."""
    img = Image.new("RGB", (1200, 800), "white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def poll_until_done(client: TestClient, job_id: str, timeout: float = 10.0) -> dict:
    """Poll a job until it reaches a terminal state (or the timeout)."""
    deadline = time.time() + timeout
    body: dict = {}
    while time.time() < deadline:
        body = client.get(f"/api/mto/{job_id}").json()
        if body["status"] in ("done", "error"):
            return body
        time.sleep(0.05)
    return body
