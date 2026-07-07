"""Background worker that runs the (blocking) pipeline off the request thread.

We use a small ``ThreadPoolExecutor`` rather than FastAPI ``BackgroundTasks``
because the pipeline is CPU/IO-blocking (PDF rasterisation + a synchronous Gemini
call). Submitting to a thread pool keeps the async event loop responsive and lets
several uploads process concurrently, which is the point of the async job model.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from app.config import Settings
from app.errors import PipelineError
from app.services.job_store import JobStore
from app.services.pipeline import safe_run_pipeline

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mto-worker")


def _process(store: JobStore, job_id: str, settings: Settings) -> None:
    upload = store.get_upload(job_id)
    if upload is None:
        return
    content, content_type = upload
    store.set_processing(job_id)
    try:
        mto, preview_png = safe_run_pipeline(content, content_type, settings)
        store.set_done(job_id, mto, preview_png)
    except PipelineError as exc:
        store.set_error(job_id, exc.code, exc.message)
    except Exception as exc:  # noqa: BLE001 - last-resort guard, keep the worker alive
        store.set_error(job_id, "internal_error", str(exc))


def submit_job(store: JobStore, job_id: str, settings: Settings) -> None:
    """Schedule a job for background processing."""
    _executor.submit(_process, store, job_id, settings)


def shutdown() -> None:
    _executor.shutdown(wait=False, cancel_futures=True)
