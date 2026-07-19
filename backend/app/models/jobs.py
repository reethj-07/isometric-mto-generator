"""Job model for the async upload -> process -> result flow."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel

from app.models.mto import MTO


class JobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    ERROR = "error"


class JobError(BaseModel):
    """Structured error surfaced to the client when a job fails."""

    code: str
    message: str


class JobCreated(BaseModel):
    """Response body for POST /api/upload."""

    job_id: str
    status: JobStatus


class JobStatusResponse(BaseModel):
    """Response body for GET /api/mto/{job_id}."""

    job_id: str
    status: JobStatus
    mto: MTO | None = None
    error: JobError | None = None


class RunSummary(BaseModel):
    """One row in the current user's run history."""

    job_id: str
    status: JobStatus
    filename: str = ""
    created_at: datetime | None = None
    drawing_no: str = ""


class RunList(BaseModel):
    """Response body for GET /api/runs."""

    runs: list[RunSummary]
