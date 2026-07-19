"""Application configuration, loaded from environment variables / .env.

All settings are read once at import time via a cached ``get_settings()`` so the
rest of the app can depend on a single, typed source of truth.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings.

    Values come from (in order of precedence) real environment variables, then a
    local ``.env`` file. Nothing here is secret by default — the only sensitive
    value, ``gemini_api_key``, defaults to empty which triggers the mock pipeline.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- AI provider ---------------------------------------------------------
    gemini_api_key: str = Field(default="", description="Google AI Studio key; blank => mock")
    gemini_model: str = Field(default="gemini-2.5-flash")
    mto_provider: Literal["auto", "gemini", "mock"] = Field(default="auto")
    # Per-request timeout for the vision call. On timeout the pipeline degrades to
    # the labelled mock instead of leaving the job stuck in "processing".
    gemini_timeout_s: int = Field(default=60, ge=10, le=300)

    # --- Upload limits -------------------------------------------------------
    max_upload_mb: int = Field(default=20, ge=1, le=100)

    # --- Persistence ---------------------------------------------------------
    # Async SQLAlchemy URL. Defaults to a local SQLite file so the app runs with
    # zero setup; in production point this at Neon's POOLED (-pooler) connection.
    # Plain ``postgres://`` / ``postgresql://`` URLs (as Neon hands them out) are
    # normalised to the asyncpg driver by :attr:`async_database_url`.
    database_url: str = Field(default="sqlite+aiosqlite:///./mto.db")
    # Unpooled (direct) URL used ONLY by Alembic migrations. Blank => fall back to
    # ``database_url``. On Neon this is the connection string WITHOUT ``-pooler``.
    direct_url: str = Field(default="")

    # --- Auth (Clerk) --------------------------------------------------------
    # Clerk Frontend API / issuer URL, e.g. https://your-app.clerk.accounts.dev
    # Blank => auth runs in DEV-BYPASS mode (no token required; owner taken from an
    # optional X-User-Id header) so the app stays runnable with no external setup.
    clerk_issuer_url: str = Field(default="")
    # Optional expected audience ("azp"/"aud") claim. Blank => not checked.
    clerk_audience: str = Field(default="")

    # --- CORS ----------------------------------------------------------------
    # Stored as a raw string (comma-separated) so a plain env value like
    # "http://localhost:3000" is accepted; parsed into a list via the property
    # below. (A bare `list[str]` field makes pydantic-settings JSON-decode the env
    # value, which rejects non-JSON strings.)
    cors_origins: str = Field(default="http://localhost:3000")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def gemini_timeout_ms(self) -> int:
        return self.gemini_timeout_s * 1000

    @property
    def clerk_jwks_url(self) -> str:
        """Clerk's JWKS endpoint, derived from the issuer URL."""
        base = self.clerk_issuer_url.strip().rstrip("/")
        return f"{base}/.well-known/jwks.json" if base else ""

    @property
    def auth_enabled(self) -> bool:
        """Real Clerk verification is enforced only when an issuer is configured."""
        return bool(self.clerk_issuer_url.strip())

    @property
    def async_database_url(self) -> str:
        """``database_url`` normalised to an async driver (asyncpg for Postgres)."""
        return _to_async_url(self.database_url)

    @property
    def is_postgres(self) -> bool:
        return "postgresql" in self.database_url or self.database_url.startswith("postgres")

    @property
    def use_gemini(self) -> bool:
        """Whether the real Gemini provider should be attempted for this run."""
        if self.mto_provider == "mock":
            return False
        if self.mto_provider == "gemini":
            return True
        # auto
        return bool(self.gemini_api_key.strip())


def _to_async_url(url: str) -> str:
    """Coerce a database URL to an async driver.

    Neon (and Render) hand out ``postgresql://`` / ``postgres://`` URLs; asyncpg
    needs the ``postgresql+asyncpg://`` prefix. SQLite gets ``+aiosqlite``. Any URL
    that already names an async driver is returned unchanged.
    """
    if "+" in url.split("://", 1)[0]:
        return url  # driver already specified, e.g. postgresql+asyncpg / sqlite+aiosqlite
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://") :]
    if url.startswith("sqlite://"):
        return "sqlite+aiosqlite://" + url[len("sqlite://") :]
    return url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
