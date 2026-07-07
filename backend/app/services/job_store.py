"""Thread-safe in-memory job store.

Kept behind a small, explicit API so it can be swapped for SQLite/Redis without
touching the routes. Each record holds the lifecycle ``Job`` plus the raw upload
(consumed by the background worker) and the normalised preview PNG (served to the
UI). A single lock guards all mutations — the executor threads and the request
threads both touch this.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field

from app.models.jobs import Job, JobError, JobStatus
from app.models.mto import MTO


@dataclass
class _Record:
    job: Job
    upload: bytes
    content_type: str | None
    preview_png: bytes | None = None


class JobStore:
    def __init__(self) -> None:
        self._records: dict[str, _Record] = {}
        self._lock = threading.Lock()

    def create(self, filename: str, content: bytes, content_type: str | None) -> Job:
        job_id = uuid.uuid4().hex
        job = Job(job_id=job_id, status=JobStatus.QUEUED, filename=filename)
        with self._lock:
            self._records[job_id] = _Record(job=job, upload=content, content_type=content_type)
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            rec = self._records.get(job_id)
            return rec.job if rec else None

    def get_upload(self, job_id: str) -> tuple[bytes, str | None] | None:
        with self._lock:
            rec = self._records.get(job_id)
            return (rec.upload, rec.content_type) if rec else None

    def get_preview(self, job_id: str) -> bytes | None:
        with self._lock:
            rec = self._records.get(job_id)
            return rec.preview_png if rec else None

    def set_processing(self, job_id: str) -> None:
        with self._lock:
            rec = self._records.get(job_id)
            if rec:
                rec.job.status = JobStatus.PROCESSING

    def set_done(self, job_id: str, mto: MTO, preview_png: bytes) -> None:
        with self._lock:
            rec = self._records.get(job_id)
            if rec:
                rec.job.status = JobStatus.DONE
                rec.job.mto = mto
                rec.preview_png = preview_png

    def set_error(self, job_id: str, code: str, message: str) -> None:
        with self._lock:
            rec = self._records.get(job_id)
            if rec:
                rec.job.status = JobStatus.ERROR
                rec.job.error = JobError(code=code, message=message)


# Process-wide singleton store.
store = JobStore()
