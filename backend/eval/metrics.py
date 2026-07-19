"""Metric computations over match results.

Every function here is a pure function of hand-checkable inputs (counts, matched
pairs, two summaries) so the eval logic itself is unit-tested against known values
in ``tests/test_eval.py``. Nothing here does I/O or touches the pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from eval.matching import MatchedPair, MatchResult, match_items, split_rating
from eval.schema import ComparableItem, GroundTruthSummary

# Component families reported in the per-type breakdown.
COMPONENT_TYPES = [
    "PIPE",
    "FITTING",
    "FLANGE",
    "VALVE",
    "GASKET",
    "BOLT",
    "SUPPORT",
    "INSTRUMENT",
]

# Default tolerance for "quantity within tolerance" and summary within-tolerance.
DEFAULT_QTY_TOL_FRAC = 0.10


@dataclass
class DetectionMetrics:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        denom = self.tp + self.fp
        return self.tp / denom if denom else 0.0

    @property
    def recall(self) -> float:
        denom = self.tp + self.fn
        return self.tp / denom if denom else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0

    def as_dict(self) -> dict:
        return {
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1": round(self.f1, 4),
        }


def detection_from_result(result: MatchResult) -> DetectionMetrics:
    return DetectionMetrics(tp=result.tp, fp=result.fp, fn=result.fn)


def _by_type(items: list[ComparableItem]) -> dict[str, list[ComparableItem]]:
    out: dict[str, list[ComparableItem]] = {t: [] for t in COMPONENT_TYPES}
    for it in items:
        out.setdefault(it.component_type, []).append(it)
    return out


def per_type_detection(result: MatchResult) -> dict[str, DetectionMetrics]:
    """Split TP/FP/FN by component type (a matched pair is counted on its GT type)."""
    per: dict[str, DetectionMetrics] = {t: DetectionMetrics() for t in COMPONENT_TYPES}
    for pair in result.matched:
        per.setdefault(pair.gt.component_type, DetectionMetrics()).tp += 1
    for fp in result.false_positives:
        per.setdefault(fp.component_type, DetectionMetrics()).fp += 1
    for fn in result.false_negatives:
        per.setdefault(fn.component_type, DetectionMetrics()).fn += 1
    return per


def macro_f1(per_type: dict[str, DetectionMetrics]) -> float:
    """Unweighted mean F1 over types that actually appear (tp+fp+fn > 0)."""
    present = [m for m in per_type.values() if (m.tp + m.fp + m.fn) > 0]
    if not present:
        return 0.0
    return sum(m.f1 for m in present) / len(present)


@dataclass
class FieldAccuracy:
    """Fraction of matched pairs whose field agrees with ground truth."""

    size: float = 0.0
    rating: float = 0.0
    schedule: float = 0.0
    unit: float = 0.0
    n: int = 0

    def as_dict(self) -> dict:
        return {
            "n_matched": self.n,
            "size": round(self.size, 4),
            "rating": round(self.rating, 4),
            "schedule": round(self.schedule, 4),
            "unit": round(self.unit, 4),
        }


def field_accuracy(matched: list[MatchedPair]) -> FieldAccuracy:
    if not matched:
        return FieldAccuracy()
    n = len(matched)
    size_ok = rating_ok = sched_ok = unit_ok = 0
    for pair in matched:
        p, g = pair.pred, pair.gt
        if _norm(p.size_nps) == _norm(g.size_nps):
            size_ok += 1
        pc, ps = split_rating(p.schedule_rating)
        gc, gs = split_rating(g.schedule_rating)
        if pc == gc:
            rating_ok += 1
        if ps == gs:
            sched_ok += 1
        if _norm(p.unit) == _norm(g.unit):
            unit_ok += 1
    return FieldAccuracy(
        size=size_ok / n,
        rating=rating_ok / n,
        schedule=sched_ok / n,
        unit=unit_ok / n,
        n=n,
    )


def _norm(s: str) -> str:
    return (s or "").strip().upper().replace(" ", "")


@dataclass
class QuantityError:
    """Error on matched-item quantities (length for PIPE, count otherwise)."""

    mae: float = 0.0
    mape: float = 0.0
    within_tol_frac: float = 0.0
    n: int = 0

    def as_dict(self) -> dict:
        return {
            "n_matched": self.n,
            "mae": round(self.mae, 4),
            "mape": round(self.mape, 4),
            "within_tol_frac": round(self.within_tol_frac, 4),
        }


def quantity_error(matched: list[MatchedPair], tol_frac: float = DEFAULT_QTY_TOL_FRAC) -> QuantityError:
    if not matched:
        return QuantityError()
    n = len(matched)
    abs_errs: list[float] = []
    pct_errs: list[float] = []
    within = 0
    for pair in matched:
        pv, gv = pair.pred.measure(), pair.gt.measure()
        err = abs(pv - gv)
        abs_errs.append(err)
        if gv != 0:
            pct = err / abs(gv)
        else:
            pct = 0.0 if pv == 0 else 1.0
        pct_errs.append(pct)
        if pct <= tol_frac:
            within += 1
    return QuantityError(
        mae=sum(abs_errs) / n,
        mape=100.0 * sum(pct_errs) / n,
        within_tol_frac=within / n,
        n=n,
    )


@dataclass
class SummaryFieldResult:
    field_name: str
    predicted: float
    expected: float
    exact: bool
    within_tol: bool

    def as_dict(self) -> dict:
        return {
            "field": self.field_name,
            "predicted": self.predicted,
            "expected": self.expected,
            "exact": self.exact,
            "within_tol": self.within_tol,
        }


def summary_metrics(
    predicted: GroundTruthSummary,
    expected: GroundTruthSummary,
    tol_frac: float = DEFAULT_QTY_TOL_FRAC,
) -> dict:
    """Per-field exact & within-tolerance correctness of the recomputed summary."""
    fields = list(GroundTruthSummary.model_fields.keys())
    results: list[SummaryFieldResult] = []
    for f in fields:
        pv = float(getattr(predicted, f))
        ev = float(getattr(expected, f))
        exact = abs(pv - ev) < 1e-9
        if ev != 0:
            within = abs(pv - ev) / abs(ev) <= tol_frac
        else:
            within = pv == 0
        results.append(SummaryFieldResult(f, pv, ev, exact, within))
    n = len(results)
    return {
        "fields": [r.as_dict() for r in results],
        "exact_frac": round(sum(1 for r in results if r.exact) / n, 4),
        "within_tol_frac": round(sum(1 for r in results if r.within_tol) / n, 4),
    }


@dataclass
class SampleMetrics:
    """All metrics for one predicted list vs one ground-truth list."""

    detection: DetectionMetrics
    per_type: dict[str, DetectionMetrics]
    macro_f1: float
    field_acc: FieldAccuracy
    quantity: QuantityError
    summary: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "detection": self.detection.as_dict(),
            "macro_f1": round(self.macro_f1, 4),
            "per_type": {t: m.as_dict() for t, m in self.per_type.items() if (m.tp + m.fp + m.fn) > 0},
            "field_accuracy": self.field_acc.as_dict(),
            "quantity_error": self.quantity.as_dict(),
            "summary": self.summary,
        }


def evaluate_items(
    preds: list[ComparableItem],
    gts: list[ComparableItem],
    pred_summary: GroundTruthSummary,
    gt_summary: GroundTruthSummary,
    qty_tol_frac: float = DEFAULT_QTY_TOL_FRAC,
) -> SampleMetrics:
    """Full metric bundle for one sample (detection + fields + quantity + summary)."""
    result = match_items(preds, gts)
    det = detection_from_result(result)
    per = per_type_detection(result)
    return SampleMetrics(
        detection=det,
        per_type=per,
        macro_f1=macro_f1(per),
        field_acc=field_accuracy(result.matched),
        quantity=quantity_error(result.matched, qty_tol_frac),
        summary=summary_metrics(pred_summary, gt_summary, qty_tol_frac),
    )


@dataclass
class Aggregate:
    """Micro-aggregated detection across many samples, plus mean macro-F1."""

    detection: DetectionMetrics = field(default_factory=DetectionMetrics)
    per_type: dict[str, DetectionMetrics] = field(default_factory=lambda: {t: DetectionMetrics() for t in COMPONENT_TYPES})
    macro_f1_values: list[float] = field(default_factory=list)
    n_samples: int = 0

    def add(self, sample: SampleMetrics) -> None:
        self.detection.tp += sample.detection.tp
        self.detection.fp += sample.detection.fp
        self.detection.fn += sample.detection.fn
        for t, m in sample.per_type.items():
            agg = self.per_type.setdefault(t, DetectionMetrics())
            agg.tp += m.tp
            agg.fp += m.fp
            agg.fn += m.fn
        self.macro_f1_values.append(sample.macro_f1)
        self.n_samples += 1

    def as_dict(self) -> dict:
        macro = sum(self.macro_f1_values) / len(self.macro_f1_values) if self.macro_f1_values else 0.0
        return {
            "n_samples": self.n_samples,
            "micro": self.detection.as_dict(),
            "macro_f1": round(macro, 4),
            "per_type": {t: m.as_dict() for t, m in self.per_type.items() if (m.tp + m.fp + m.fn) > 0},
        }
