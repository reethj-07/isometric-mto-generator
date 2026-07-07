"""Shared test fixtures.

The provider is forced to ``mock`` (and any real key removed) *before* the app is
imported, so the whole suite runs offline, deterministically, with no API calls.
"""

from __future__ import annotations

import io
import os
import time

import pytest

# Force offline mock mode for the entire suite (must happen before app import).
os.environ["MTO_PROVIDER"] = "mock"
os.environ.pop("GEMINI_API_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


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
