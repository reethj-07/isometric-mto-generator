"""ORM model for a persisted job / run."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class JobRow(Base):
    """A single upload's durable lifecycle + result.

    Transient working data (the raw upload bytes and the preview image) is NOT
    stored here — it lives in the in-memory upload cache for the duration of
    processing. What survives a restart is the job's status, owner, filename and
    the resulting MTO JSON, which is exactly what a past-run lookup needs.
    """

    __tablename__ = "jobs"

    job_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False)
    filename: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    mto: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
