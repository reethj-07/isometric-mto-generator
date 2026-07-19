"""Shared FastAPI dependencies.

``current_user_id`` resolves the run *owner*. In this task it is a seam: it reads
an optional ``X-User-Id`` header (handy for local testing / the list endpoint) and
otherwise returns ``None``. Task 3 replaces the body with real Clerk JWT
verification; keeping the dependency name stable means routes and tests do not
change when auth is switched on.
"""

from __future__ import annotations

from fastapi import Header


async def current_user_id(x_user_id: str | None = Header(default=None)) -> str | None:
    """Best-effort owner id for stamping/listing runs (optional until Task 3)."""
    return x_user_id
