"""MTO retrieval endpoints: status/result, CSV download, drawing preview."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import StreamingResponse

from app.models.jobs import JobStatus, JobStatusResponse
from app.services.csv_export import csv_filename, mto_to_csv
from app.services.job_store import store

router = APIRouter(tags=["mto"])


def _require_job(job_id: str):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail={"code": "job_not_found", "message": "Unknown job id."})
    return job


@router.get("/api/mto/{job_id}", response_model=JobStatusResponse)
def get_mto(job_id: str) -> JobStatusResponse:
    """Return job status, plus the MTO when ready or a structured error on failure."""
    job = _require_job(job_id)
    return JobStatusResponse(job_id=job.job_id, status=job.status, mto=job.mto, error=job.error)


@router.get("/api/mto/{job_id}/csv")
def get_mto_csv(job_id: str):
    """Stream the MTO as a downloadable CSV (available once the job is done)."""
    job = _require_job(job_id)
    if job.status != JobStatus.DONE or job.mto is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "not_ready", "message": f"Job is '{job.status.value}', not done."},
        )
    csv_text = mto_to_csv(job.mto)
    filename = csv_filename(job.mto)
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/mto/{job_id}/preview")
def get_preview(job_id: str) -> Response:
    """Return a JPEG preview of the normalised drawing, so PDFs and images preview alike."""
    _require_job(job_id)
    image = store.get_preview(job_id)
    if image is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "preview_not_ready", "message": "Preview is not ready yet."},
        )
    return Response(content=image, media_type="image/jpeg")
