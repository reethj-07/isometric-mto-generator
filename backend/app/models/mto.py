"""Domain models for the Material Take-Off (MTO).

Two layers are defined here:

1. **Extraction layer** (``MTOExtraction`` / ``ExtractedItem``) — the *narrow*
   schema the vision LLM is asked to fill. It contains only what a model can
   reasonably read off a drawing: components it can see, plus a couple of counts
   (flanged joints, welds). It deliberately does **not** include gaskets/bolts or
   summary totals — those are *derived* deterministically in post-processing so we
   never depend on the LLM's arithmetic.

2. **Serving layer** (``MTO`` / ``MTOItem`` / ``MTOSummary``) — the validated,
   enriched object returned by the API and rendered in the UI.

Keeping the two apart makes the LLM contract small (better accuracy, easier to
validate) while the served object stays rich and internally consistent.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Category(str, Enum):
    """Component families quantified on an MTO (see brief Section 2)."""

    PIPE = "PIPE"
    FITTING = "FITTING"
    FLANGE = "FLANGE"
    VALVE = "VALVE"
    GASKET = "GASKET"
    BOLT = "BOLT"
    SUPPORT = "SUPPORT"
    INSTRUMENT = "INSTRUMENT"


class Unit(str, Enum):
    """Measurement units: metres for pipe, each for counts, set for bolt/gasket sets."""

    M = "M"
    EA = "EA"
    SET = "SET"


# ---------------------------------------------------------------------------
# Extraction layer — what the LLM returns
# ---------------------------------------------------------------------------


class ExtractedItem(BaseModel):
    """A single component the model believes it can see on the drawing.

    ``item_no`` is intentionally absent — sequential numbering is assigned during
    post-processing. GASKET/BOLT categories should NOT appear here; they are
    derived from ``flanged_joint_count``.
    """

    model_config = ConfigDict(use_enum_values=True)

    category: Category = Field(description="Component family")
    description: str = Field(description='Engineering spec, e.g. "90 deg LR Elbow, BW, ASME B16.9"')
    size_nps: str = Field(default="", description='Nominal Pipe Size, e.g. 6" or 6"x4"')
    schedule_rating: str = Field(default="", description="Wall schedule or pressure class, e.g. SCH 40 / CL150")
    material_spec: str = Field(default="", description="ASTM/ASME grade, e.g. ASTM A106 Gr.B")
    end_type: str = Field(default="", description="Connection type: BW / SW / THD / FLGD")
    quantity: float = Field(default=1, ge=0, description="Count (EA/SET) or 1 for a pipe length row")
    unit: Unit = Field(default=Unit.EA)
    length_m: float | None = Field(default=None, description="Total cut length in metres (PIPE rows only)")
    confidence: float = Field(default=0.5, ge=0, le=1, description="0..1 self-reported reliability")
    remarks: str = Field(default="", description='Free notes, e.g. "field weld", "reducing tee"')


class DrawingMeta(BaseModel):
    """Title-block / line metadata read from the drawing."""

    model_config = ConfigDict(use_enum_values=True)

    drawing_no: str = Field(default="", description="Drawing number")
    revision: str = Field(default="", description="Revision")
    line_number: str = Field(default="", description='Full line number, e.g. 6"-P-1501-A1A-IH')
    nps: str = Field(default="", description="Headline nominal size of the line")
    material_class: str = Field(default="", description="Piping material class, e.g. A1A")
    service: str = Field(default="", description="Fluid / service, e.g. Process")


class MTOExtraction(BaseModel):
    """The full structured payload the LLM is constrained to return."""

    model_config = ConfigDict(use_enum_values=True)

    drawing_meta: DrawingMeta = Field(default_factory=DrawingMeta)
    items: list[ExtractedItem] = Field(default_factory=list)
    flanged_joint_count: int = Field(
        default=0,
        ge=0,
        description="Number of flanged joints (each => 1 gasket + 1 bolt set, derived downstream)",
    )
    field_welds: int = Field(default=0, ge=0, description="Count of field (site) welds")
    shop_welds: int = Field(default=0, ge=0, description="Count of shop welds")
    notes: str = Field(default="", description="Any caveats about legibility / ambiguity")


# ---------------------------------------------------------------------------
# Serving layer — what the API returns
# ---------------------------------------------------------------------------


class MTOItem(ExtractedItem):
    """An extracted item with an assigned sequential number."""

    item_no: int = Field(ge=1)


class MTOSummary(BaseModel):
    """Roll-up totals, always recomputed from ``items`` — never trusted from the LLM."""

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


class MTO(BaseModel):
    """The validated, enriched Material Take-Off served to the client."""

    drawing_meta: DrawingMeta
    items: list[MTOItem]
    summary: MTOSummary
    provider: str = Field(description='"gemini" or "mock"')
    warnings: list[str] = Field(default_factory=list)
