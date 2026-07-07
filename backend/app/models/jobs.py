"""Job model for the async upload -> process -> result flow."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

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


class Job(BaseModel):
    """A single upload's processing lifecycle and result."""

    job_id: str
    status: JobStatus = JobStatus.QUEUED
    filename: str = ""
    mto: MTO | None = None
    error: JobError | None = None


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
