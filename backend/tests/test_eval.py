"""Unit tests for the eval matching + metric functions.

These use small, HAND-COMPUTED inputs so the eval logic itself is trustworthy
(the framework that measures accuracy must be correct before its numbers mean
anything). No I/O, no pipeline, no network.
"""

from __future__ import annotations

import math

from eval.matching import (
    item_similarity,
    match_items,
    parse_nps,
    sizes_match,
    split_rating,
    units_compatible,
)
from eval.metrics import (
    DetectionMetrics,
    detection_from_result,
    evaluate_items,
    field_accuracy,
    macro_f1,
    per_type_detection,
    quantity_error,
    summary_metrics,
)
from eval.schema import ComparableItem, GroundTruthSummary


def _item(**kw) -> ComparableItem:
    return ComparableItem(**kw)


# --------------------------------------------------------------------------- #
# parsing
# --------------------------------------------------------------------------- #

def test_parse_nps_handles_common_forms():
    assert parse_nps('6"') == 6.0
    assert parse_nps('1.5"') == 1.5
    assert parse_nps('1-1/2"') == 1.5
    assert parse_nps('3/4"') == 0.75
    assert parse_nps('2"x1.5"') == 2.0  # reducer -> primary leg
    assert parse_nps("") is None


def test_sizes_match_with_tolerance():
    assert sizes_match('2"', '2"')
    assert not sizes_match('2"', '4"')
    assert sizes_match('2"', '2.4"', tol=0.5)
    assert sizes_match("", "")  # both size-less


def test_split_rating_separates_class_and_schedule():
    assert split_rating("SCH 40") == ("", "40")
    assert split_rating("CL150") == ("150", "")
    assert split_rating("300") == ("300", "")
    assert split_rating("") == ("", "")


def test_units_compatible_treats_ea_and_set_as_counted():
    assert units_compatible("EA", "EA")
    assert units_compatible("EA", "SET")
    assert not units_compatible("M", "EA")


# --------------------------------------------------------------------------- #
# similarity
# --------------------------------------------------------------------------- #

def test_similarity_is_one_for_identical_rows():
    a = _item(component_type="FITTING", size_nps='2"', schedule_rating="SCH 40",
              unit="EA", description="90 Elbow")
    assert item_similarity(a, a) == 1.0


def test_similarity_zero_for_type_or_size_mismatch():
    a = _item(component_type="FITTING", size_nps='2"')
    b = _item(component_type="FLANGE", size_nps='2"')
    c = _item(component_type="FITTING", size_nps='4"')
    assert item_similarity(a, b) == 0.0
    assert item_similarity(a, c) == 0.0


# --------------------------------------------------------------------------- #
# matching (greedy assignment) — hand-computed TP/FP/FN
# --------------------------------------------------------------------------- #

def test_match_items_classifies_tp_fp_fn():
    preds = [
        _item(component_type="FITTING", size_nps='2"', schedule_rating="SCH 40", unit="EA", description="90 Elbow"),
        _item(component_type="VALVE", size_nps='2"', schedule_rating="CL150", unit="EA", description="Gate"),
        _item(component_type="FITTING", size_nps='4"', schedule_rating="SCH 40", unit="EA"),  # extra
    ]
    gts = [
        _item(component_type="FITTING", size_nps='2"', schedule_rating="SCH 40", unit="EA", description="90 Elbow"),
        _item(component_type="FLANGE", size_nps='2"', schedule_rating="CL150", unit="EA"),  # missed
    ]
    result = match_items(preds, gts)
    assert result.tp == 1  # elbow <-> elbow
    assert result.fp == 2  # valve + 4" fitting have no GT
    assert result.fn == 1  # the flange was missed


def test_greedy_prefers_higher_similarity_when_two_preds_compete():
    # Two predicted fittings could both match one GT elbow; the one with the
    # matching description (higher similarity) must win.
    preds = [
        _item(component_type="FITTING", size_nps='2"', schedule_rating="SCH 40", unit="EA", description="Tee"),
        _item(component_type="FITTING", size_nps='2"', schedule_rating="SCH 40", unit="EA", description="90 Elbow"),
    ]
    gts = [_item(component_type="FITTING", size_nps='2"', schedule_rating="SCH 40", unit="EA", description="90 Elbow")]
    result = match_items(preds, gts)
    assert result.tp == 1 and result.fp == 1
    assert result.matched[0].pred.description == "90 Elbow"


# --------------------------------------------------------------------------- #
# detection metrics
# --------------------------------------------------------------------------- #

def test_detection_precision_recall_f1():
    m = DetectionMetrics(tp=1, fp=2, fn=1)
    assert math.isclose(m.precision, 1 / 3)
    assert math.isclose(m.recall, 1 / 2)
    assert math.isclose(m.f1, 0.4)  # 2*(1/3)*(1/2)/(1/3+1/2)


def test_macro_f1_averages_only_present_types():
    preds = [_item(component_type="FITTING", size_nps='2"', unit="EA")]
    gts = [
        _item(component_type="FITTING", size_nps='2"', unit="EA"),
        _item(component_type="VALVE", size_nps='2"', unit="EA"),  # missed entirely
    ]
    result = match_items(preds, gts)
    per = per_type_detection(result)
    # FITTING F1 = 1.0, VALVE F1 = 0.0 -> macro over the 2 present types = 0.5
    assert math.isclose(macro_f1(per), 0.5)
    det = detection_from_result(result)
    assert det.tp == 1 and det.fn == 1


# --------------------------------------------------------------------------- #
# field accuracy
# --------------------------------------------------------------------------- #

def test_field_accuracy_counts_matching_fields():
    preds = [
        _item(component_type="FITTING", size_nps='2"', schedule_rating="SCH 40", unit="EA"),
        _item(component_type="FLANGE", size_nps='3"', schedule_rating="CL300", unit="EA"),  # size wrong vs GT
    ]
    gts = [
        _item(component_type="FITTING", size_nps='2"', schedule_rating="SCH 40", unit="EA"),
        _item(component_type="FLANGE", size_nps='3"', schedule_rating="CL150", unit="EA"),  # rating differs
    ]
    result = match_items(preds, gts)
    fa = field_accuracy(result.matched)
    assert fa.n == 2
    assert math.isclose(fa.size, 1.0)      # both sizes agree
    assert math.isclose(fa.rating, 0.5)    # only the fitting's (blank) rating agrees
    assert math.isclose(fa.unit, 1.0)


# --------------------------------------------------------------------------- #
# quantity error
# --------------------------------------------------------------------------- #

def test_quantity_error_mae_mape_within_tol():
    preds = [
        _item(component_type="FITTING", size_nps='2"', unit="EA", quantity=10),
        _item(component_type="FITTING", size_nps='3"', unit="EA", quantity=8),
    ]
    gts = [
        _item(component_type="FITTING", size_nps='2"', unit="EA", quantity=10),
        _item(component_type="FITTING", size_nps='3"', unit="EA", quantity=10),
    ]
    result = match_items(preds, gts)
    qe = quantity_error(result.matched, tol_frac=0.10)
    assert math.isclose(qe.mae, 1.0)             # (0 + 2) / 2
    assert math.isclose(qe.mape, 10.0)           # (0% + 20%) / 2
    assert math.isclose(qe.within_tol_frac, 0.5)  # only the exact one is within 10%


def test_quantity_error_uses_length_for_pipe():
    preds = [_item(component_type="PIPE", size_nps='2"', unit="M", quantity=1, length_m=18.0)]
    gts = [_item(component_type="PIPE", size_nps='2"', unit="M", quantity=1, length_m=20.0)]
    result = match_items(preds, gts)
    qe = quantity_error(result.matched)
    assert math.isclose(qe.mae, 2.0)  # 18 vs 20 by length, not the quantity=1


# --------------------------------------------------------------------------- #
# summary metrics
# --------------------------------------------------------------------------- #

def test_summary_metrics_exact_and_within_tolerance():
    predicted = GroundTruthSummary(total_pipe_length_m=32.0, fittings=14, flanges=3)
    expected = GroundTruthSummary(total_pipe_length_m=30.0, fittings=14, flanges=4)
    res = summary_metrics(predicted, expected, tol_frac=0.10)
    # 10 fields total. Exact: total_len? 32 vs 30 -> no. fittings 14==14 -> yes.
    # flanges 3 vs 4 -> no. The other 7 fields are 0==0 -> yes. => 8/10 exact.
    assert math.isclose(res["exact_frac"], 0.8)
    # within 10%: total_len |32-30|/30=6.7% -> yes; flanges |3-4|/4=25% -> no.
    # => 9/10 within tol.
    assert math.isclose(res["within_tol_frac"], 0.9)


def test_evaluate_items_end_to_end_on_known_lists():
    preds = [
        _item(component_type="PIPE", size_nps='2"', unit="M", quantity=1, length_m=10.0),
        _item(component_type="FITTING", size_nps='2"', unit="EA", quantity=4),
    ]
    gts = [
        _item(component_type="PIPE", size_nps='2"', unit="M", quantity=1, length_m=10.0),
        _item(component_type="FITTING", size_nps='2"', unit="EA", quantity=4),
        _item(component_type="VALVE", size_nps='2"', unit="EA", quantity=1),  # missed
    ]
    ps = GroundTruthSummary(total_pipe_length_m=10.0, fittings=4)
    gs = GroundTruthSummary(total_pipe_length_m=10.0, fittings=4, valves=1)
    m = evaluate_items(preds, gts, ps, gs)
    assert m.detection.tp == 2 and m.detection.fn == 1 and m.detection.fp == 0
    assert math.isclose(m.detection.recall, 2 / 3)
