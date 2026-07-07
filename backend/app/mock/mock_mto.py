"""Hand-authored mock extraction used when no Gemini key is configured.

This is a *plausible* Material Take-Off for the provided sample drawing
(`3. Marked isometric (1).pdf` — the Xtechs "Loop-3" hand-drawn inspection
isometric, CDU-II unit, lines 2"/1.5"/1"). It is deliberately realistic so the
app demonstrates a full, domain-correct MTO end-to-end with **no API key and no
network calls**.

It returns an :class:`MTOExtraction` — exactly what the real Gemini extractor
returns — so it flows through the identical post-processing path (unit
normalisation, gasket/bolt derivation, summary recomputation). The only thing
that marks it as mock is the ``provider="mock"`` label attached downstream.

The mock is intentionally drawing-agnostic: in mock mode we do not read the
uploaded file, so the same Loop-3 MTO is returned for any upload. The UI shows a
clear "MOCK DATA" badge and a warning explains this.
"""

from __future__ import annotations

from app.models.mto import Category, DrawingMeta, ExtractedItem, MTOExtraction, Unit


def _item(**kwargs) -> ExtractedItem:
    return ExtractedItem(**kwargs)


def build_mock_extraction() -> MTOExtraction:
    """Return a realistic sample extraction for the Loop-3 inspection isometric."""

    meta = DrawingMeta(
        drawing_no="LOOP-3",
        revision="0",
        line_number='2"-P-CDU-II-LOOP-3',
        nps='2"',
        material_class="A1A",
        service="Process (Hydrocarbon)",
    )

    items: list[ExtractedItem] = [
        # --- Pipe (quantified by total cut length) ---------------------------
        _item(
            category=Category.PIPE,
            description="Pipe, Seamless, BE, ASME B36.10M",
            size_nps='2"',
            schedule_rating="SCH 40",
            material_spec="ASTM A106 Gr.B",
            end_type="BW",
            quantity=1,
            unit=Unit.M,
            length_m=18.5,
            confidence=0.62,
            remarks="Summed length of 2\" runs",
        ),
        _item(
            category=Category.PIPE,
            description="Pipe, Seamless, BE, ASME B36.10M",
            size_nps='1.5"',
            schedule_rating="SCH 40",
            material_spec="ASTM A106 Gr.B",
            end_type="BW",
            quantity=1,
            unit=Unit.M,
            length_m=9.0,
            confidence=0.58,
            remarks="Summed length of 1.5\" runs",
        ),
        _item(
            category=Category.PIPE,
            description="Pipe, Seamless, BE, ASME B36.10M",
            size_nps='1"',
            schedule_rating="SCH 80",
            material_spec="ASTM A106 Gr.B",
            end_type="BW",
            quantity=1,
            unit=Unit.M,
            length_m=4.5,
            confidence=0.55,
            remarks="Summed length of 1\" runs",
        ),
        # --- Fittings (by count) --------------------------------------------
        _item(
            category=Category.FITTING,
            description="90 deg Elbow, LR, BW, ASME B16.9",
            size_nps='2"',
            schedule_rating="SCH 40",
            material_spec="ASTM A234 WPB",
            end_type="BW",
            quantity=6,
            unit=Unit.EA,
            confidence=0.6,
        ),
        _item(
            category=Category.FITTING,
            description="90 deg Elbow, LR, BW, ASME B16.9",
            size_nps='1.5"',
            schedule_rating="SCH 40",
            material_spec="ASTM A234 WPB",
            end_type="BW",
            quantity=3,
            unit=Unit.EA,
            confidence=0.55,
        ),
        _item(
            category=Category.FITTING,
            description="45 deg Elbow, LR, BW, ASME B16.9",
            size_nps='2"',
            schedule_rating="SCH 40",
            material_spec="ASTM A234 WPB",
            end_type="BW",
            quantity=1,
            unit=Unit.EA,
            confidence=0.5,
        ),
        _item(
            category=Category.FITTING,
            description="Equal Tee, BW, ASME B16.9",
            size_nps='2"',
            schedule_rating="SCH 40",
            material_spec="ASTM A234 WPB",
            end_type="BW",
            quantity=1,
            unit=Unit.EA,
            confidence=0.55,
        ),
        _item(
            category=Category.FITTING,
            description="Reducing Tee, BW, ASME B16.9",
            size_nps='2"x1.5"',
            schedule_rating="SCH 40",
            material_spec="ASTM A234 WPB",
            end_type="BW",
            quantity=1,
            unit=Unit.EA,
            confidence=0.5,
            remarks="Branch reduction 2\" -> 1.5\"",
        ),
        _item(
            category=Category.FITTING,
            description="Concentric Reducer, BW, ASME B16.9",
            size_nps='2"x1.5"',
            schedule_rating="SCH 40",
            material_spec="ASTM A234 WPB",
            end_type="BW",
            quantity=1,
            unit=Unit.EA,
            confidence=0.5,
        ),
        _item(
            category=Category.FITTING,
            description="Concentric Reducer, BW, ASME B16.9",
            size_nps='1.5"x1"',
            schedule_rating="SCH 40",
            material_spec="ASTM A234 WPB",
            end_type="BW",
            quantity=1,
            unit=Unit.EA,
            confidence=0.5,
        ),
        # --- Flanges (by count) ---------------------------------------------
        _item(
            category=Category.FLANGE,
            description="Weld Neck Flange, RF, ASME B16.5",
            size_nps='2"',
            schedule_rating="CL150",
            material_spec="ASTM A105",
            end_type="FLGD",
            quantity=2,
            unit=Unit.EA,
            confidence=0.6,
        ),
        _item(
            category=Category.FLANGE,
            description="Weld Neck Flange, RF, ASME B16.5",
            size_nps='1.5"',
            schedule_rating="CL150",
            material_spec="ASTM A105",
            end_type="FLGD",
            quantity=1,
            unit=Unit.EA,
            confidence=0.55,
        ),
        # --- Valves (by count) ----------------------------------------------
        _item(
            category=Category.VALVE,
            description="Gate Valve, Flanged, RF, CL150",
            size_nps='2"',
            schedule_rating="CL150",
            material_spec="A216 WCB body",
            end_type="FLGD",
            quantity=1,
            unit=Unit.EA,
            confidence=0.5,
            remarks="Bowtie symbol on 2\" run",
        ),
        # --- Supports (bonus family) ----------------------------------------
        _item(
            category=Category.SUPPORT,
            description="Pipe Support, Shoe type",
            size_nps='2"',
            schedule_rating="",
            material_spec="ASTM A36",
            end_type="",
            quantity=2,
            unit=Unit.EA,
            confidence=0.4,
        ),
    ]

    return MTOExtraction(
        drawing_meta=meta,
        items=items,
        # 3 flanged joints (2x 2" + 1x 1.5") -> derived: 3 gaskets + 3 bolt sets
        flanged_joint_count=3,
        field_welds=8,
        shop_welds=12,
        notes=(
            "MOCK sample for the Loop-3 hand-drawn inspection isometric. "
            "Quantities are illustrative, not read from the uploaded file."
        ),
    )
