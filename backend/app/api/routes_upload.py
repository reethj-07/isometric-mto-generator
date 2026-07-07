"""Upload endpoint: accept a drawing, create a job, kick off async processing."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.config import Settings, get_settings
from app.errors import PipelineError
from app.models.jobs import JobCreated
from app.services.job_store import store
from app.services.preprocess import validate_upload
from app.services.runner import submit_job

router = APIRouter(tags=["mto"])


@router.post("/api/upload", response_model=JobCreated, status_code=202)
async def upload(
    file: UploadFile = File(..., description="Isometric drawing: PDF, PNG or JPG"),
    settings: Settings = Depends(get_settings),
) -> JobCreated:
    """Validate the upload, create a job, and schedule background processing.

    Returns ``202 Accepted`` with a ``job_id`` the client polls via
    ``GET /api/mto/{job_id}``. Bad input is rejected synchronously with a
    structured error so the user gets immediate feedback.
    """
    content = await file.read()

    # Fast, synchronous validation so the client gets an immediate 4xx on bad input.
    try:
        validate_upload(content, file.content_type, settings.max_upload_bytes)
    except PipelineError as exc:
        raise HTTPException(
            status_code=exc.http_status,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    job = store.create(file.filename or "drawing", content, file.content_type)
    submit_job(store, job.job_id, settings)
    return JobCreated(job_id=job.job_id, status=job.status)
