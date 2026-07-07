"""Liveness / configuration introspection endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/api/health")
def health(settings: Settings = Depends(get_settings)) -> dict:
    """Report liveness and which pipeline mode is active (real vs mock)."""
    using_gemini = settings.use_gemini and bool(settings.gemini_api_key.strip())
    return {
        "status": "ok",
        "provider": "gemini" if using_gemini else "mock",
        "model": settings.gemini_model if using_gemini else None,
        "mock_mode": not using_gemini,
        "max_upload_mb": settings.max_upload_mb,
    }
