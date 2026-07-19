"""Evaluation framework for the isometric -> MTO pipeline.

This package is a *reusable* eval harness (not a one-off script). It measures how
well the pipeline turns a drawing into a Material Take-Off, against hand-labelled
ground truth, with:

- item-level detection metrics (precision / recall / F1, micro + macro + per-type),
- field accuracy on matched items (size / rating / schedule / unit),
- quantity error (MAE / MAPE / within-tolerance),
- summary-level correctness,
- slice analysis by ``source_type`` (cad / hand_drawn / scanned), and
- an ablation of RAW LLM output vs the deterministic ASME post-processing.

Run it with :mod:`eval.run_eval` (MOCK or REAL mode) and gate CI with
:mod:`eval.gate`. See ``eval/dataset/README.md`` for the labelling schema.
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "1.0.0"
