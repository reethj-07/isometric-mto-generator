"""Unit tests for the domain model + post-processing logic (no I/O)."""

from __future__ import annotations

import pytest

from app.errors import EmptyFile, FileTooLarge, UnsupportedFileType
from app.models.mto import Category, ExtractedItem, MTOExtraction, Unit
from app.services.postprocess import postprocess
from app.services.preprocess import validate_upload


def _extraction(**overrides) -> MTOExtraction:
    base = dict(
        items=[
            ExtractedItem(category=Category.PIPE, description="Pipe", size_nps='2"',
                          unit=Unit.M, length_m=10.0, quantity=1, confidence=0.7),
            ExtractedItem(category=Category.FITTING, description="90 Elbow", size_nps='2"',
                          unit=Unit.EA, quantity=4, confidence=0.6),
            ExtractedItem(category=Category.FLANGE, description="WN Flange", size_nps='2"',
                          unit=Unit.EA, quantity=2, confidence=0.6),
            ExtractedItem(category=Category.VALVE, description="Gate Valve", size_nps='2"',
                          unit=Unit.EA, quantity=1, confidence=0.5),
        ],
        flanged_joint_count=2,
        field_welds=3,
        shop_welds=5,
    )
    base.update(overrides)
    return MTOExtraction(**base)


def test_derives_gaskets_and_bolts_from_joints():
    mto = postprocess(_extraction(), provider="mock")
    gaskets = [i for i in mto.items if i.category == Category.GASKET.value]
    bolts = [i for i in mto.items if i.category == Category.BOLT.value]
    assert len(gaskets) == 1 and len(bolts) == 1
    assert gaskets[0].quantity == 2 and gaskets[0].unit == Unit.EA.value
    assert bolts[0].quantity == 2 and bolts[0].unit == Unit.SET.value
    assert mto.summary.gaskets == 2 and mto.summary.bolt_sets == 2


def test_zero_joints_yields_no_consumables():
    mto = postprocess(_extraction(flanged_joint_count=0), provider="mock")
    assert mto.summary.gaskets == 0
    assert mto.summary.bolt_sets == 0
    assert all(i.category not in (Category.GASKET.value, Category.BOLT.value) for i in mto.items)


def test_summary_is_recomputed_from_items():
    mto = postprocess(_extraction(), provider="mock")
    assert mto.summary.total_pipe_length_m == 10.0
    assert mto.summary.fittings == 4
    assert mto.summary.flanges == 2
    assert mto.summary.valves == 1
    assert mto.summary.field_welds == 3
    assert mto.summary.shop_welds == 5


def test_pipe_rows_forced_to_metres_and_counted_rows_have_no_length():
    mto = postprocess(_extraction(), provider="mock")
    for item in mto.items:
        if item.category == Category.PIPE.value:
            assert item.unit == Unit.M.value and item.length_m is not None
        else:
            assert item.length_m is None


def test_model_supplied_gaskets_are_dropped_not_double_counted():
    ext = _extraction()
    ext.items.append(
        ExtractedItem(category=Category.GASKET, description="stray gasket", quantity=9, unit=Unit.EA)
    )
    mto = postprocess(ext, provider="mock")
    # Only the derived gaskets (2) remain; the stray 9 is discarded.
    assert mto.summary.gaskets == 2


def test_items_are_sequentially_numbered_in_category_order():
    mto = postprocess(_extraction(), provider="mock")
    assert [i.item_no for i in mto.items] == list(range(1, len(mto.items) + 1))
    assert mto.items[0].category == Category.PIPE.value


def test_validate_upload_rejects_bad_inputs():
    with pytest.raises(EmptyFile):
        validate_upload(b"", "application/pdf", 1000)
    with pytest.raises(FileTooLarge):
        validate_upload(b"x" * 2000, "application/pdf", 1000)
    with pytest.raises(UnsupportedFileType):
        validate_upload(b"hello world", "text/plain", 10_000)


def test_validate_upload_sniffs_magic_bytes_when_type_missing():
    assert validate_upload(b"%PDF-1.7 ...", None, 10_000) == "pdf"
    assert validate_upload(b"\x89PNG\r\n\x1a\n....", "", 10_000) == "image"
