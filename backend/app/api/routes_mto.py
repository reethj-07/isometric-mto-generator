"""MTO retrieval endpoints: status/result, history, CSV download, drawing preview."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse

from app.auth import require_user_id
from app.db.models import JobRow
from app.db.repository import repository
from app.models.jobs import (
    JobError,
    JobStatus,
    JobStatusResponse,
    RunList,
    RunSummary,
)
from app.models.mto import MTO
from app.services.csv_export import csv_filename, mto_to_csv
from app.services.upload_cache import cache

router = APIRouter(tags=["mto"])


async def _require_row(job_id: str) -> JobRow:
    row = await repository.get(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "job_not_found", "message": "Unknown job id."})
    return row


def _row_to_mto(row: JobRow) -> MTO | None:
    return MTO.model_validate(row.mto) if row.mto else None


@router.get("/api/runs", response_model=RunList)
async def list_runs(owner: str = Depends(require_user_id)) -> RunList:
    """List the current user's recent runs (most recent first)."""
    rows = await repository.list_for_owner(owner)
    runs = [
        RunSummary(
            job_id=r.job_id,
            status=JobStatus(r.status),
            filename=r.filename,
            created_at=r.created_at,
            drawing_no=(r.mto or {}).get("drawing_meta", {}).get("drawing_no", "") if r.mto else "",
        )
        for r in rows
    ]
    return RunList(runs=runs)


@router.get("/api/mto/{job_id}", response_model=JobStatusResponse)
async def get_mto(job_id: str, _owner: str = Depends(require_user_id)) -> JobStatusResponse:
    """Return job status, plus the MTO when ready or a structured error on failure."""
    row = await _require_row(job_id)
    error = (
        JobError(code=row.error_code, message=row.error_message or "")
        if row.error_code
        else None
    )
    return JobStatusResponse(
        job_id=row.job_id,
        status=JobStatus(row.status),
        mto=_row_to_mto(row),
        error=error,
    )


@router.get("/api/mto/{job_id}/csv")
async def get_mto_csv(job_id: str):
    """Stream the MTO as a downloadable CSV (available once the job is done)."""
    row = await _require_row(job_id)
    mto = _row_to_mto(row)
    if row.status != JobStatus.DONE.value or mto is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "not_ready", "message": f"Job is '{row.status}', not done."},
        )
    csv_text = mto_to_csv(mto)
    filename = csv_filename(mto)
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/mto/{job_id}/preview")
async def get_preview(job_id: str) -> Response:
    """Return a JPEG preview of the normalised drawing, so PDFs and images preview alike."""
    await _require_row(job_id)
    image = cache.get_preview(job_id)
    if image is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "preview_not_ready", "message": "Preview is not ready yet (or lost after a restart)."},
        )
    return Response(content=image, media_type="image/jpeg")
