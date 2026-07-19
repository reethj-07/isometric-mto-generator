"""Predicted-vs-ground-truth item matching as an assignment problem.

The matcher gates on *component type* + *size within tolerance* (an elbow can only
match an elbow of the same NPS), scores the remaining fields into a similarity in
``(0, 1]``, and then assigns pairs **greedily** highest-similarity-first — a
dependency-free stand-in for the Hungarian algorithm that is optimal enough for
the small, well-separated item sets an MTO produces. Each row ends up classified
as a true positive (matched), false positive (extra/hallucinated prediction), or
false negative (missed ground-truth row).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from eval.schema import ComparableItem

# Default gate: two rows may only match if their primary NPS differs by <= this
# many inches. 0.0 means exact size; a small tolerance absorbs e.g. 1.5 vs 1-1/2.
DEFAULT_SIZE_TOL_IN = 0.0
# Similarity floor for a pair to be considered a match at all.
DEFAULT_MATCH_THRESHOLD = 0.5

_FRACTION_RE = re.compile(r"(\d+)\s*-\s*(\d+)\s*/\s*(\d+)")  # 1-1/2
_SIMPLE_FRACTION_RE = re.compile(r"(\d+)\s*/\s*(\d+)")  # 1/2
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


def parse_nps(size: str) -> float | None:
    """Parse the *primary* nominal size (in inches) from a size string.

    Handles ``6"``, ``1.5"``, ``1-1/2"``, ``3/4"`` and reducer forms like
    ``2"x1.5"`` (returns the larger/primary leg, 2.0). Returns ``None`` when no
    number is present.
    """
    if not size:
        return None
    # Reducers "2x1.5" -> take the primary (first) leg.
    primary = re.split(r"[x×X]", size.strip())[0].strip()

    m = _FRACTION_RE.search(primary)
    if m:
        whole, num, den = (int(g) for g in m.groups())
        return whole + num / den if den else float(whole)
    m = _SIMPLE_FRACTION_RE.search(primary)
    if m:
        num, den = (int(g) for g in m.groups())
        return num / den if den else None
    m = _NUMBER_RE.search(primary)
    return float(m.group()) if m else None


def sizes_match(a: str, b: str, tol: float = DEFAULT_SIZE_TOL_IN) -> bool:
    """Whether two size strings refer to the same NPS within ``tol`` inches."""
    na, nb = parse_nps(a), parse_nps(b)
    if na is None and nb is None:
        return True  # both size-less (e.g. gasket/bolt sets) — size is not a discriminator
    if na is None or nb is None:
        return False
    return abs(na - nb) <= tol


def split_rating(schedule_rating: str) -> tuple[str, str]:
    """Split a combined ``schedule_rating`` into (class_rating, schedule).

    ``"SCH 40"`` -> ``("", "SCH 40")``; ``"CL150"`` -> ``("CL150", "")``. A pure
    number is treated as a pressure class (``"300"`` -> class). Anything else is
    kept on the schedule side so it is not silently lost.
    """
    s = (schedule_rating or "").strip()
    if not s:
        return "", ""
    upper = s.upper().replace(" ", "")
    if upper.startswith("SCH") or upper.startswith("STD") or upper.startswith("XS") or upper.startswith("XXS"):
        return "", _norm_token(s)
    if upper.startswith("CL") or upper.startswith("CLASS") or upper.startswith("#") or upper.endswith("LB"):
        return _norm_token(s), ""
    if re.fullmatch(r"\d{2,4}", upper):
        return _norm_token(s), ""
    return "", _norm_token(s)


def _norm_token(s: str) -> str:
    """Normalise a rating/schedule token for equality: upper, no spaces, no 'CL'/'#'."""
    t = (s or "").upper().replace(" ", "")
    t = t.replace("CLASS", "").replace("CL", "").replace("#", "").replace("LB", "")
    t = t.replace("SCH", "").replace("SCHEDULE", "")
    return t.strip()


def units_compatible(a: str, b: str) -> bool:
    """EA and SET are both 'counted' units; treat them as compatible."""
    a, b = (a or "").upper(), (b or "").upper()
    if a == b:
        return True
    counted = {"EA", "SET", ""}
    return a in counted and b in counted


def item_similarity(pred: ComparableItem, gt: ComparableItem, size_tol: float = DEFAULT_SIZE_TOL_IN) -> float:
    """Similarity in ``(0, 1]`` for a candidate pair, or 0.0 if incompatible.

    A pair is *incompatible* (0.0) unless the component type matches and the sizes
    match within tolerance. Otherwise the score rewards matching size / rating /
    schedule / unit so the greedy assignment prefers the best available pairing.
    """
    if pred.component_type != gt.component_type:
        return 0.0
    if not sizes_match(pred.size_nps, gt.size_nps, size_tol):
        return 0.0

    score = 0.5  # base: right type + right size
    pr_cls, pr_sch = split_rating(pred.schedule_rating)
    gt_cls, gt_sch = split_rating(gt.schedule_rating)
    if pr_cls == gt_cls:
        score += 0.15
    if pr_sch == gt_sch:
        score += 0.15
    if units_compatible(pred.unit, gt.unit):
        score += 0.10
    # A small tie-breaker so identical descriptions win over merely-compatible rows.
    if pred.description and gt.description and _norm_desc(pred.description) == _norm_desc(gt.description):
        score += 0.10
    return min(1.0, score)


def _norm_desc(d: str) -> str:
    return re.sub(r"\s+", " ", (d or "").strip().lower())


@dataclass
class MatchedPair:
    pred: ComparableItem
    gt: ComparableItem
    similarity: float


@dataclass
class MatchResult:
    """Outcome of matching one predicted list against one ground-truth list."""

    matched: list[MatchedPair] = field(default_factory=list)
    false_positives: list[ComparableItem] = field(default_factory=list)  # predicted, no GT
    false_negatives: list[ComparableItem] = field(default_factory=list)  # GT, not predicted

    @property
    def tp(self) -> int:
        return len(self.matched)

    @property
    def fp(self) -> int:
        return len(self.false_positives)

    @property
    def fn(self) -> int:
        return len(self.false_negatives)


def match_items(
    preds: list[ComparableItem],
    gts: list[ComparableItem],
    threshold: float = DEFAULT_MATCH_THRESHOLD,
    size_tol: float = DEFAULT_SIZE_TOL_IN,
) -> MatchResult:
    """Greedily assign predicted rows to ground-truth rows by descending similarity."""
    # Build all viable (sim >= threshold) candidate pairs.
    candidates: list[tuple[float, int, int]] = []
    for pi, p in enumerate(preds):
        for gi, g in enumerate(gts):
            sim = item_similarity(p, g, size_tol)
            if sim >= threshold:
                candidates.append((sim, pi, gi))

    # Highest similarity first; stable tie-break on indices for determinism.
    candidates.sort(key=lambda c: (-c[0], c[1], c[2]))

    used_pred: set[int] = set()
    used_gt: set[int] = set()
    result = MatchResult()
    for sim, pi, gi in candidates:
        if pi in used_pred or gi in used_gt:
            continue
        used_pred.add(pi)
        used_gt.add(gi)
        result.matched.append(MatchedPair(pred=preds[pi], gt=gts[gi], similarity=sim))

    result.false_positives = [p for i, p in enumerate(preds) if i not in used_pred]
    result.false_negatives = [g for i, g in enumerate(gts) if i not in used_gt]
    return result
