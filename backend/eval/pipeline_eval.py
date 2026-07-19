"""Bridge between the production pipeline and the eval framework.

Runs the real pipeline stages on a sample and exposes BOTH intermediate products
needed for the ablation:

- ``raw``  — the LLM's :class:`MTOExtraction` reduced to comparable items and a
  *naively* summed summary (no unit normalisation, no gasket/bolt derivation,
  no recomputation), i.e. what you'd get if you trusted the model directly.
- ``post`` — the deterministic post-processed :class:`MTO`.

Comparing the two against the same ground truth is the ablation that quantifies
the "don't trust the LLM's arithmetic" design.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.models.mto import MTO, Category, MTOExtraction
from app.services.extractor import get_extractor
from app.services.postprocess import postprocess
from app.services.preprocess import preprocess
from eval.schema import ComparableItem, GroundTruthSummary


def _cat(value) -> str:
    return value if isinstance(value, str) else value.value


def extraction_to_items(extraction: MTOExtraction) -> list[ComparableItem]:
    """Reduce raw LLM items to comparable rows (verbatim — no derivation)."""
    return [
        ComparableItem(
            component_type=_cat(it.category),
            description=it.description,
            size_nps=it.size_nps,
            schedule_rating=it.schedule_rating,
            material_spec=it.material_spec,
            end_type=it.end_type,
            quantity=it.quantity,
            unit=it.unit if isinstance(it.unit, str) else it.unit.value,
            length_m=it.length_m,
        )
        for it in extraction.items
    ]


def raw_summary(extraction: MTOExtraction) -> GroundTruthSummary:
    """Summary as it would be if computed *naively* from the raw extraction.

    Deliberately does NOT derive gaskets/bolts or normalise units — it sums the
    model's own rows as-is, so the ablation can show what post-processing fixes.
    """
    items = extraction.items

    def count(cat: Category) -> int:
        return int(round(sum(i.quantity for i in items if _cat(i.category) == cat.value)))

    pipe_len = round(sum((i.length_m or 0.0) for i in items if _cat(i.category) == Category.PIPE.value), 2)
    return GroundTruthSummary(
        total_pipe_length_m=pipe_len,
        fittings=count(Category.FITTING),
        flanges=count(Category.FLANGE),
        valves=count(Category.VALVE),
        gaskets=count(Category.GASKET),
        bolt_sets=count(Category.BOLT),
        supports=count(Category.SUPPORT),
        instruments=count(Category.INSTRUMENT),
        field_welds=int(extraction.field_welds),
        shop_welds=int(extraction.shop_welds),
    )


def mto_to_items(mto: MTO) -> list[ComparableItem]:
    """Reduce a post-processed MTO to comparable rows."""
    return [
        ComparableItem(
            component_type=_cat(it.category),
            description=it.description,
            size_nps=it.size_nps,
            schedule_rating=it.schedule_rating,
            material_spec=it.material_spec,
            end_type=it.end_type,
            quantity=it.quantity,
            unit=it.unit if isinstance(it.unit, str) else it.unit.value,
            length_m=it.length_m,
        )
        for it in mto.items
    ]


def mto_summary(mto: MTO) -> GroundTruthSummary:
    return GroundTruthSummary(**mto.summary.model_dump())


@dataclass
class Prediction:
    """Both ablation arms for one sample."""

    provider: str
    raw_items: list[ComparableItem]
    raw_summary: GroundTruthSummary
    post_items: list[ComparableItem]
    post_summary: GroundTruthSummary


def predict(content: bytes, content_type: str | None, settings: Settings) -> Prediction:
    """Run preprocess -> extract -> postprocess and return both ablation arms.

    Mirrors :func:`app.services.pipeline.run_pipeline` but keeps the raw extraction
    so the eval can score before/after post-processing. Provider selection and the
    graceful mock fallback are identical to production.
    """
    pre = preprocess(content, content_type, settings.max_upload_bytes)

    extractor = get_extractor(settings)
    provider = extractor.name
    try:
        extraction = extractor.extract(pre.png_bytes)
    except Exception:  # noqa: BLE001 - mirror production's graceful degradation
        from app.mock.mock_mto import build_mock_extraction

        extraction = build_mock_extraction()
        provider = "mock"

    mto = postprocess(extraction, provider, [])
    return Prediction(
        provider=provider,
        raw_items=extraction_to_items(extraction),
        raw_summary=raw_summary(extraction),
        post_items=mto_to_items(mto),
        post_summary=mto_summary(mto),
    )
