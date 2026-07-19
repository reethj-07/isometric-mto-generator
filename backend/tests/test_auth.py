"""Auth tests — Clerk verification behaviour, fully offline (no network, no keys).

Real signature verification against Clerk's JWKS needs a live key set, so here we
test the dependency's control flow: dev-bypass, the 401 paths, and that the
endpoint-level protection engages when auth is enabled.
"""

from __future__ import annotations

import os

import jwt
import pytest
from fastapi import HTTPException

from app import auth
from app.auth import require_user_id
from app.config import Settings, get_settings
from app.main import app
from tests.conftest import fake_require_user_id


def _settings(**over) -> Settings:
    base = dict(mto_provider="mock", gemini_api_key="", database_url=os.environ["DATABASE_URL"])
    base.update(over)
    return Settings(**base)


async def test_dev_bypass_returns_header_or_default():
    s = _settings(clerk_issuer_url="")  # auth disabled
    assert await require_user_id(authorization=None, x_user_id="alice", settings=s) == "alice"
    assert await require_user_id(authorization=None, x_user_id=None, settings=s) == "dev-user"


async def test_missing_bearer_is_401_when_auth_enabled():
    s = _settings(clerk_issuer_url="https://example.clerk.accounts.dev")
    with pytest.raises(HTTPException) as ei:
        await require_user_id(authorization=None, x_user_id=None, settings=s)
    assert ei.value.status_code == 401
    with pytest.raises(HTTPException):
        await require_user_id(authorization="Basic xyz", x_user_id=None, settings=s)


async def test_invalid_token_is_401(monkeypatch):
    s = _settings(clerk_issuer_url="https://example.clerk.accounts.dev")

    class _BadVerifier:
        def verify(self, token: str) -> dict:
            raise jwt.InvalidSignatureError("bad signature")

    monkeypatch.setattr(auth, "get_verifier", lambda: _BadVerifier())
    with pytest.raises(HTTPException) as ei:
        await require_user_id(authorization="Bearer abc.def.ghi", x_user_id=None, settings=s)
    assert ei.value.status_code == 401
    assert ei.value.detail["code"] == "unauthorized"


async def test_valid_token_returns_sub(monkeypatch):
    s = _settings(clerk_issuer_url="https://example.clerk.accounts.dev")

    class _GoodVerifier:
        def verify(self, token: str) -> dict:
            return {"sub": "user_123", "iss": "https://example.clerk.accounts.dev"}

    monkeypatch.setattr(auth, "get_verifier", lambda: _GoodVerifier())
    sub = await require_user_id(authorization="Bearer good.token.here", x_user_id=None, settings=s)
    assert sub == "user_123"


def test_protected_endpoint_returns_401_without_token(client):
    """With auth enabled and the test bypass removed, /api/runs must 401."""
    app.dependency_overrides.pop(require_user_id, None)
    app.dependency_overrides[get_settings] = lambda: _settings(
        clerk_issuer_url="https://example.clerk.accounts.dev"
    )
    try:
        r = client.get("/api/runs")  # no Authorization header
        assert r.status_code == 401
        assert r.json()["detail"]["code"] == "unauthorized"
    finally:
        app.dependency_overrides.pop(get_settings, None)
        app.dependency_overrides[require_user_id] = fake_require_user_id
