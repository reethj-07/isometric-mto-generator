"""Clerk JWT verification for protected routes.

A protected route depends on :func:`require_user_id`, which:

- extracts the Bearer token from the ``Authorization`` header,
- verifies its signature against Clerk's JWKS (fetched and cached from
  ``CLERK_ISSUER_URL``), plus the issuer and expiry, and
- returns the Clerk user id (the ``sub`` claim) as the run owner.

Missing/invalid tokens yield ``401``. When ``CLERK_ISSUER_URL`` is not configured
the app runs in **dev-bypass** mode (no token required; owner taken from an
optional ``X-User-Id`` header), keeping it runnable with zero external setup —
mirroring how a blank ``GEMINI_API_KEY`` degrades to the mock pipeline.

Tests bypass real verification with a FastAPI dependency override (see conftest),
so the offline suite needs no network and no keys.
"""

from __future__ import annotations

from functools import lru_cache

import jwt
from fastapi import Depends, Header, HTTPException

from app.config import Settings, get_settings


class ClerkVerifier:
    """Verifies Clerk session JWTs against a cached JWKS."""

    def __init__(self, issuer_url: str, jwks_url: str, audience: str = "") -> None:
        self._issuer = issuer_url.rstrip("/")
        self._audience = audience.strip()
        # PyJWKClient fetches the JWKS lazily and caches signing keys in-process.
        self._jwks_client = jwt.PyJWKClient(jwks_url)

    def verify(self, token: str) -> dict:
        """Return the token claims, or raise ``jwt.PyJWTError`` on any failure."""
        signing_key = self._jwks_client.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=self._issuer,
            options={"require": ["exp", "sub", "iss"], "verify_aud": False},
        )
        # Clerk puts the authorized party in `azp`; check it if an audience is set.
        if self._audience and claims.get("azp") not in (self._audience, None):
            raise jwt.InvalidAudienceError("azp does not match the configured audience")
        return claims


@lru_cache(maxsize=1)
def get_verifier() -> ClerkVerifier | None:
    """Build the verifier once from settings, or ``None`` in dev-bypass mode."""
    settings = get_settings()
    if not settings.auth_enabled:
        return None
    return ClerkVerifier(settings.clerk_issuer_url, settings.clerk_jwks_url, settings.clerk_audience)


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=401,
        detail={"code": "unauthorized", "message": message},
        headers={"WWW-Authenticate": "Bearer"},
    )


async def require_user_id(
    authorization: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> str:
    """Resolve the authenticated Clerk user id, or raise 401.

    In dev-bypass mode (no issuer configured) this returns the ``X-User-Id`` header
    if present, else ``"dev-user"`` — so local/docker runs work without Clerk.
    """
    if not settings.auth_enabled:
        return x_user_id or "dev-user"

    if not authorization or not authorization.lower().startswith("bearer "):
        raise _unauthorized("Missing or malformed Authorization header.")
    token = authorization.split(" ", 1)[1].strip()

    verifier = get_verifier()
    assert verifier is not None  # auth_enabled guarantees this
    try:
        claims = verifier.verify(token)
    except jwt.PyJWTError as exc:
        raise _unauthorized(f"Invalid token: {exc}") from exc

    sub = claims.get("sub")
    if not sub:
        raise _unauthorized("Token has no subject.")
    return sub
