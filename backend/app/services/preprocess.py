"""Input normalisation: validate the upload and turn it into a clean PNG.

Responsibilities:
- Server-side validation of content-type and size (defence in depth; the client
  validates too, but we never trust the client).
- Rasterise PDFs to an image with PyMuPDF (first page; multi-sheet is a
  documented limitation).
- Produce a single normalised PNG used BOTH as the vision-model input and as the
  drawing preview shown in the UI — so a PDF and a PNG upload behave identically
  downstream.

Normalisation is intentionally light: we upscale small scans and cap very large
ones, but we keep colour, because inspection isometrics encode meaning in
coloured annotations (red tags, orange spool numbers, blue measurement points).
"""

from __future__ import annotations

import io
from dataclasses import dataclass

import fitz  # PyMuPDF
from PIL import Image

from app.errors import EmptyFile, FileTooLarge, UnreadableDrawing, UnsupportedFileType

# Accepted content types -> logical kind
_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg"}
_PDF_TYPES = {"application/pdf"}

# Rendering / sizing knobs
_PDF_RENDER_DPI = 200
_MAX_DIMENSION = 1600  # cap the longest edge of the model input (tokens + latency)
_MIN_DIMENSION = 1100  # upscale small scans so handwriting stays legible
_PREVIEW_DIMENSION = 1400  # lighter image sent to the browser for display


@dataclass(slots=True)
class PreprocessResult:
    """The normalised drawing plus a little provenance metadata.

    ``png_bytes`` is the high-res image sent to the vision model; ``preview_jpg``
    is a smaller JPEG served to the UI so the page stays snappy.
    """

    png_bytes: bytes
    preview_jpg: bytes
    width: int
    height: int
    source_kind: str  # "pdf" | "image"
    page_count: int
    warnings: list[str]


def validate_upload(content: bytes, content_type: str | None, max_bytes: int) -> str:
    """Validate size and content-type; return the logical kind ("pdf"|"image").

    Raises a typed :class:`PipelineError` subclass on failure.
    """
    if not content:
        raise EmptyFile("Uploaded file is empty.")
    if len(content) > max_bytes:
        mb = max_bytes / (1024 * 1024)
        raise FileTooLarge(f"File exceeds the {mb:.0f} MB limit.")

    ctype = (content_type or "").split(";")[0].strip().lower()
    if ctype in _PDF_TYPES:
        return "pdf"
    if ctype in _IMAGE_TYPES:
        return "image"

    # Fall back to sniffing the magic bytes when the browser omits/garbles the type.
    if content[:5] == b"%PDF-":
        return "pdf"
    if content[:8] == b"\x89PNG\r\n\x1a\n" or content[:3] == b"\xff\xd8\xff":
        return "image"

    raise UnsupportedFileType(
        f"Unsupported file type '{content_type or 'unknown'}'. Upload a PDF, PNG or JPG."
    )


def _render_pdf(content: bytes) -> tuple[Image.Image, int, list[str]]:
    warnings: list[str] = []
    try:
        doc = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - normalise any parser error
        raise UnreadableDrawing(f"Could not open PDF: {exc}") from exc

    if doc.page_count == 0:
        raise UnreadableDrawing("PDF has no pages.")
    if doc.page_count > 1:
        warnings.append(
            f"PDF has {doc.page_count} pages; only the first sheet was processed."
        )

    page = doc.load_page(0)
    zoom = _PDF_RENDER_DPI / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    page_count = doc.page_count
    doc.close()
    return img, page_count, warnings


def _load_image(content: bytes) -> Image.Image:
    try:
        return Image.open(io.BytesIO(content)).convert("RGB")
    except Exception as exc:  # noqa: BLE001
        raise UnreadableDrawing(f"Could not read image: {exc}") from exc


def _resize(img: Image.Image) -> tuple[Image.Image, list[str]]:
    warnings: list[str] = []
    w, h = img.size
    longest = max(w, h)
    if longest > _MAX_DIMENSION:
        scale = _MAX_DIMENSION / longest
        img = img.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
    elif longest < _MIN_DIMENSION:
        scale = _MIN_DIMENSION / longest
        img = img.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
        warnings.append("Low-resolution input was upscaled; extraction may be less reliable.")
    return img, warnings


def preprocess(content: bytes, content_type: str | None, max_bytes: int) -> PreprocessResult:
    """Validate and normalise an upload into a single PNG ready for extraction."""
    kind = validate_upload(content, content_type, max_bytes)

    if kind == "pdf":
        img, page_count, warnings = _render_pdf(content)
    else:
        img = _load_image(content)
        page_count = 1
        warnings = []

    img, resize_warnings = _resize(img)
    warnings.extend(resize_warnings)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)

    # A lighter JPEG for the browser preview.
    preview = img.copy()
    longest = max(preview.size)
    if longest > _PREVIEW_DIMENSION:
        scale = _PREVIEW_DIMENSION / longest
        preview = preview.resize(
            (round(preview.width * scale), round(preview.height * scale)), Image.Resampling.LANCZOS
        )
    pbuf = io.BytesIO()
    preview.save(pbuf, format="JPEG", quality=85, optimize=True)

    return PreprocessResult(
        png_bytes=buf.getvalue(),
        preview_jpg=pbuf.getvalue(),
        width=img.width,
        height=img.height,
        source_kind=kind,
        page_count=page_count,
        warnings=warnings,
    )
