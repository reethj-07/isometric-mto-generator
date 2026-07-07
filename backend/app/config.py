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
    def use_gemini(self) -> bool:
        """Whether the real Gemini provider should be attempted for this run."""
        if self.mto_provider == "mock":
            return False
        if self.mto_provider == "gemini":
            return True
        # auto
        return bool(self.gemini_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
