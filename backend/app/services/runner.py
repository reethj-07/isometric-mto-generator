"""Background worker that runs the (blocking) pipeline off the request thread.

We use a small ``ThreadPoolExecutor`` rather than FastAPI ``BackgroundTasks``
because the pipeline is CPU/IO-blocking (PDF rasterisation + a synchronous Gemini
call). Submitting to a thread pool keeps the async event loop responsive and lets
several uploads process concurrently, which is the point of the async job model.

Durable state is written to Postgres via the async :class:`JobRepository`; the
worker is synchronous, so each persistence call is run with ``asyncio.run`` on a
throwaway loop (safe because the engine uses ``NullPool`` — see ``db/database.py``).
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor

from app.config import Settings
from app.db.repository import JobRepository, repository
from app.errors import PipelineError
from app.services.pipeline import safe_run_pipeline
from app.services.upload_cache import UploadCache, cache

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mto-worker")


def _process(uploads: UploadCache, repo: JobRepository, job_id: str, settings: Settings) -> None:
    upload = uploads.get_upload(job_id)
    if upload is None:
        return
    content, content_type = upload
    asyncio.run(repo.set_status(job_id, "processing"))
    try:
        mto, preview_png = safe_run_pipeline(content, content_type, settings)
        uploads.set_preview(job_id, preview_png)
        asyncio.run(repo.set_done(job_id, mto.model_dump()))
    except PipelineError as exc:
        asyncio.run(repo.set_error(job_id, exc.code, exc.message))
    except Exception as exc:  # noqa: BLE001 - last-resort guard, keep the worker alive
        asyncio.run(repo.set_error(job_id, "internal_error", str(exc)))


def submit_job(job_id: str, settings: Settings) -> None:
    """Schedule a job for background processing."""
    _executor.submit(_process, cache, repository, job_id, settings)


def shutdown() -> None:
    _executor.shutdown(wait=False, cancel_futures=True)
