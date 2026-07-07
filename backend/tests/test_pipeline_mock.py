"""End-to-end test of the pipeline through the mock provider (offline)."""

from __future__ import annotations

import io

from PIL import Image

from app.config import get_settings
from app.services.pipeline import run_pipeline


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (1000, 700), "white").save(buf, format="PNG")
    return buf.getvalue()


def test_run_pipeline_mock_returns_consistent_mto():
    settings = get_settings()
    mto, preview = run_pipeline(_png(), "image/png", settings)

    assert mto.provider == "mock"
    assert any("MOCK" in w for w in mto.warnings)
    assert len(mto.items) > 0

    # Summary must equal a fresh recomputation from items.
    pipe_len = round(sum((i.length_m or 0) for i in mto.items if i.category == "PIPE"), 2)
    assert mto.summary.total_pipe_length_m == pipe_len
    assert mto.summary.gaskets == mto.summary.bolt_sets  # one of each per joint

    # A JPEG preview is produced.
    assert preview[:3] == b"\xff\xd8\xff"


def test_pdf_input_is_rasterised(tmp_path):
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "ISO TEST")
    pdf_bytes = doc.tobytes()
    doc.close()

    settings = get_settings()
    mto, preview = run_pipeline(pdf_bytes, "application/pdf", settings)
    assert mto.provider == "mock"
    assert len(preview) > 0
