"""Data shapes for the eval framework: ground truth in, results out.

A ``ComparableItem`` is the single canonical form both a *ground-truth* row and a
*predicted* row are reduced to before matching, so the metric code never has to
care whether a row came from a GT file, a raw LLM extraction, or a post-processed
MTO. It deliberately mirrors the fields of :class:`app.models.mto.MTOItem` so a
ground-truth file reads like an MTO (easy to author by hand).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ComparableItem(BaseModel):
    """One MTO line reduced to the fields the matcher / metrics care about.

    ``schedule_rating`` intentionally carries *either* a wall schedule (``SCH 40``)
    or a pressure class (``CL150``) exactly as the pipeline emits it; the metric
    code splits the two apart (see :func:`eval.matching.split_rating`) so field
    accuracy can be reported for *class/rating* and *schedule* separately.
    """

    model_config = ConfigDict(extra="ignore")

    component_type: str = Field(description="PIPE / FITTING / FLANGE / VALVE / GASKET / BOLT / SUPPORT / INSTRUMENT")
    description: str = ""
    size_nps: str = ""
    schedule_rating: str = ""
    material_spec: str = ""
    end_type: str = ""
    quantity: float = 0.0
    unit: str = ""
    length_m: float | None = None

    def measure(self) -> float:
        """The quantity that *matters* for this row.

        PIPE is quantified by length (metres); everything else by count. Using one
        accessor keeps quantity-error metrics uniform across families.
        """
        if self.component_type == "PIPE":
            return float(self.length_m or 0.0)
        return float(self.quantity or 0.0)


class GroundTruthSummary(BaseModel):
    """Expected roll-up totals for a drawing (same fields as ``MTOSummary``)."""

    model_config = ConfigDict(extra="ignore")

    total_pipe_length_m: float = 0.0
    fittings: int = 0
    flanges: int = 0
    valves: int = 0
    gaskets: int = 0
    bolt_sets: int = 0
    supports: int = 0
    instruments: int = 0
    field_welds: int = 0
    shop_welds: int = 0


class GroundTruth(BaseModel):
    """A labelled drawing: expected items + expected summary.

    ``labeled`` marks whether this file is fully hand-verified. Partially-labelled
    seeds (e.g. derived from README notes, pending a real pass) set it ``False`` so
    the runner can surface an honesty note and optionally exclude them.
    """

    model_config = ConfigDict(extra="ignore")

    name: str
    source_type: str = Field(default="cad", description="cad | hand_drawn | scanned")
    file: str = Field(default="", description="Sample file this GT labels, relative to samples/")
    labeled: bool = Field(default=True, description="True if fully hand-verified")
    notes: str = ""
    items: list[ComparableItem] = Field(default_factory=list)
    summary: GroundTruthSummary = Field(default_factory=GroundTruthSummary)
