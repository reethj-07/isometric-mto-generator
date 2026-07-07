"""Typed pipeline errors with stable codes for structured API responses."""

from __future__ import annotations


class PipelineError(Exception):
    """Base class for all pipeline/validation errors.

    ``code`` is a short, stable, machine-readable identifier the frontend can
    branch on; ``http_status`` maps it to an HTTP response at the API boundary.
    """

    code: str = "pipeline_error"
    http_status: int = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class UnsupportedFileType(PipelineError):
    code = "unsupported_file_type"
    http_status = 415


class FileTooLarge(PipelineError):
    code = "file_too_large"
    http_status = 413


class EmptyFile(PipelineError):
    code = "empty_file"
    http_status = 400


class UnreadableDrawing(PipelineError):
    code = "unreadable_drawing"
    http_status = 422


class ExtractionError(PipelineError):
    """Raised when the AI provider fails irrecoverably (before mock fallback)."""

    code = "extraction_failed"
    http_status = 502
