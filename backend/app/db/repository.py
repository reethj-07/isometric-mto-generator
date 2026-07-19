"""Async CRUD for jobs — the durable replacement for the in-memory job store.

Every method opens its own short-lived session (see ``database.py`` for the
NullPool rationale), so the repository is safe to call from async routes AND from
the sync worker thread via ``asyncio.run``.
"""

from __future__ import annotations

from sqlalchemy import select

from app.db.database import get_sessionmaker
from app.db.models import JobRow


class JobRepository:
    """Persistence operations for :class:`JobRow`."""

    async def create(self, job_id: str, filename: str, owner: str | None) -> None:
        async with get_sessionmaker()() as session:
            session.add(JobRow(job_id=job_id, filename=filename, owner=owner, status="queued"))
            await session.commit()

    async def get(self, job_id: str) -> JobRow | None:
        async with get_sessionmaker()() as session:
            return await session.get(JobRow, job_id)

    async def set_status(self, job_id: str, status: str) -> None:
        await self._update(job_id, status=status)

    async def set_done(self, job_id: str, mto: dict) -> None:
        await self._update(job_id, status="done", mto=mto, error_code=None, error_message=None)

    async def set_error(self, job_id: str, code: str, message: str) -> None:
        await self._update(job_id, status="error", error_code=code, error_message=message)

    async def list_for_owner(self, owner: str | None, limit: int = 20) -> list[JobRow]:
        async with get_sessionmaker()() as session:
            stmt = (
                select(JobRow)
                .where(JobRow.owner == owner)
                .order_by(JobRow.created_at.desc())
                .limit(limit)
            )
            result = await session.execute(stmt)
            return list(result.scalars().all())

    async def _update(self, job_id: str, **fields) -> None:
        async with get_sessionmaker()() as session:
            row = await session.get(JobRow, job_id)
            if row is None:
                return
            for key, value in fields.items():
                setattr(row, key, value)
            await session.commit()


# Process-wide singleton repository (stateless — safe to share).
repository = JobRepository()
