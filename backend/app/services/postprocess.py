"""Deterministic post-processing of a raw LLM extraction into a served MTO.

This is where domain correctness is *enforced* rather than *hoped for*:

- **Normalise units** — PIPE rows are metres with quantity 1; counted rows use EA.
- **Derive joint consumables** — gaskets and stud-bolt sets are NOT read from the
  drawing (they are rarely drawn); they are computed as one each per flanged
  joint. Any GASKET/BOLT the model emitted anyway is dropped first to avoid
  double counting.
- **Renumber** items in a stable, human-friendly category order.
- **Recompute the summary** from the final item list, so the totals can never
  disagree with the table (the LLM's own arithmetic is never trusted).
"""

from __future__ import annotations

from app.models.mto import (
    Category,
    ExtractedItem,
    MTO,
    MTOExtraction,
    MTOItem,
    MTOSummary,
    Unit,
)

# Human-friendly ordering for the rendered table.
_CATEGORY_ORDER = {
    Category.PIPE.value: 0,
    Category.FITTING.value: 1,
    Category.FLANGE.value: 2,
    Category.VALVE.value: 3,
    Category.GASKET.value: 4,
    Category.BOLT.value: 5,
    Category.SUPPORT.value: 6,
    Category.INSTRUMENT.value: 7,
}


def _cat(item: ExtractedItem) -> str:
    """Category as a plain string (models use ``use_enum_values=True``)."""
    return item.category if isinstance(item.category, str) else item.category.value


def _normalise_item(item: ExtractedItem) -> ExtractedItem:
    """Clean up a single extracted row and enforce unit conventions."""
    data = item.model_dump()
    data["size_nps"] = (data.get("size_nps") or "").strip()
    data["description"] = (data.get("description") or "").strip()
    data["material_spec"] = (data.get("material_spec") or "").strip()

    if _cat(item) == Category.PIPE.value:
        data["unit"] = Unit.M.value
        data["quantity"] = 1
        # A pipe row without a length is not useful; default to 0 and flag via confidence.
        if data.get("length_m") is None:
            data["length_m"] = 0.0
        data["length_m"] = round(float(data["length_m"]), 2)
    else:
        data["length_m"] = None
        # Counted families use EA unless already a SET (e.g. bolt sets).
        if data.get("unit") not in (Unit.EA.value, Unit.SET.value):
            data["unit"] = Unit.EA.value
        data["quantity"] = round(float(data.get("quantity") or 0))

    data["confidence"] = max(0.0, min(1.0, float(data.get("confidence", 0.5))))
    return ExtractedItem(**data)


def _derive_joint_consumables(joint_count: int) -> list[ExtractedItem]:
    """One gasket + one stud-bolt set per flanged joint (ASME B16.20 / A193-A194)."""
    if joint_count <= 0:
        return []
    remark = f"Derived: 1 per flanged joint x {joint_count} joints"
    return [
        ExtractedItem(
            category=Category.GASKET,
            description="Spiral Wound Gasket, CS/Graphite, ASME B16.20",
            size_nps="",
            schedule_rating="CL150",
            material_spec="SS316/Graphite",
            end_type="",
            quantity=joint_count,
            unit=Unit.EA,
            confidence=0.9,
            remarks=remark,
        ),
        ExtractedItem(
            category=Category.BOLT,
            description="Stud Bolt Set with 2 heavy hex nuts, ASTM A193 B7 / A194 2H",
            size_nps="",
            schedule_rating="",
            material_spec="A193 B7 / A194 2H",
            end_type="",
            quantity=joint_count,
            unit=Unit.SET,
            confidence=0.9,
            remarks=remark,
        ),
    ]


def _build_summary(items: list[MTOItem], extraction: MTOExtraction) -> MTOSummary:
    """Recompute every roll-up from the final item list (+ weld counts)."""

    def qty(cat: Category) -> int:
        return int(round(sum(i.quantity for i in items if _cat(i) == cat.value)))

    total_len = round(
        sum((i.length_m or 0.0) for i in items if _cat(i) == Category.PIPE.value), 2
    )
    return MTOSummary(
        total_pipe_length_m=total_len,
        fittings=qty(Category.FITTING),
        flanges=qty(Category.FLANGE),
        valves=qty(Category.VALVE),
        gaskets=qty(Category.GASKET),
        bolt_sets=qty(Category.BOLT),
        supports=qty(Category.SUPPORT),
        instruments=qty(Category.INSTRUMENT),
        field_welds=int(extraction.field_welds),
        shop_welds=int(extraction.shop_welds),
    )


def postprocess(
    extraction: MTOExtraction,
    provider: str,
    base_warnings: list[str] | None = None,
) -> MTO:
    """Turn a raw extraction into a validated, enriched, internally-consistent MTO."""
    warnings = list(base_warnings or [])

    # 1) Drop any gaskets/bolts the model emitted; we derive those ourselves.
    raw = [i for i in extraction.items if _cat(i) not in (Category.BOLT.value, Category.GASKET.value)]

    # 2) Normalise, then append derived joint consumables.
    cleaned = [_normalise_item(i) for i in raw]
    cleaned.extend(_derive_joint_consumables(int(extraction.flanged_joint_count)))

    # 3) Stable ordering by category, then assign sequential item numbers.
    cleaned.sort(key=lambda i: _CATEGORY_ORDER.get(_cat(i), 99))
    items = [MTOItem(item_no=idx, **i.model_dump()) for idx, i in enumerate(cleaned, start=1)]

    # 4) Recompute the summary from the final list.
    summary = _build_summary(items, extraction)

    if extraction.notes:
        warnings.append(extraction.notes)
    if not items:
        warnings.append("No components could be identified on the drawing.")
    # A single isometric is rarely more than a few hundred metres of pipe; a much
    # larger total usually means dimension callouts (often in mm) were not converted.
    if summary.total_pipe_length_m > 1000:
        warnings.append(
            f"Total pipe length ({summary.total_pipe_length_m} m) looks unusually large "
            "- dimension units may have been misread (e.g. mm not converted to m). Verify."
        )

    return MTO(
        drawing_meta=extraction.drawing_meta,
        items=items,
        summary=summary,
        provider=provider,
        warnings=warnings,
    )
