"""The end-to-end extraction pipeline: preprocess -> extract -> postprocess.

This is the single orchestration point tying the services together. Its contract:

- It NEVER fails because of the AI provider. If the real extractor errors (bad
  key, timeout, malformed output after a retry), it falls back to the clearly
  labelled mock so the app degrades gracefully.
- It MAY raise a :class:`PipelineError` for genuinely bad input (unreadable /
  corrupt drawing) — the caller turns that into a job error.

Returns the validated :class:`MTO` and the normalised preview PNG (so the API can
serve the exact image the model saw).
"""

from __future__ import annotations

from app.config import Settings
from app.errors import ExtractionError, PipelineError
from app.mock.mock_mto import build_mock_extraction
from app.models.mto import MTO
from app.services.extractor import get_extractor
from app.services.postprocess import postprocess
from app.services.preprocess import preprocess

_MOCK_WARNING = (
    "This MTO is labelled MOCK sample data (no live AI extraction) - it is not "
    "read from your uploaded drawing. Set GEMINI_API_KEY to enable real extraction."
)


def run_pipeline(content: bytes, content_type: str | None, settings: Settings) -> tuple[MTO, bytes]:
    """Run the full pipeline and return (mto, preview_image_bytes)."""
    # 1) Normalise the input (validates + rasterises). May raise PipelineError.
    pre = preprocess(content, content_type, settings.max_upload_bytes)
    warnings = list(pre.warnings)

    # 2) Extract with the selected provider, falling back to mock on failure.
    extractor = get_extractor(settings)
    provider = extractor.name
    try:
        extraction = extractor.extract(pre.png_bytes)
    except ExtractionError as exc:
        extraction = build_mock_extraction()
        provider = "mock"
        warnings.append(f"AI provider failed ({exc.message}). Returned labelled MOCK MTO instead.")

    if provider == "mock":
        warnings.append(_MOCK_WARNING)

    # 3) Deterministic post-processing (units, derivations, summary).
    mto = postprocess(extraction, provider, warnings)
    return mto, pre.preview_jpg


def safe_run_pipeline(content: bytes, content_type: str | None, settings: Settings):
    """Wrapper that maps unexpected exceptions to PipelineError for the worker."""
    try:
        return run_pipeline(content, content_type, settings)
    except PipelineError:
        raise
    except Exception as exc:  # noqa: BLE001 - defensive: never leak a raw stack to the job
        raise PipelineError(f"Unexpected pipeline error: {exc}") from exc
