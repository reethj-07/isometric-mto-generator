"""Run the evaluation over the dataset and write machine- + human-readable results.

Two modes:

- ``--mode mock`` (default) — forces the offline mock provider. Fully deterministic,
  no key, no network. This is what CI runs and what ``baseline.json`` is generated
  from. Because the mock returns the labelled Loop-3 MTO for any input, only the
  fully-labelled ``provided_marked_isometric`` sample is scored in mock mode.
- ``--mode real`` — uses the real Gemini provider when ``GEMINI_API_KEY`` is set
  (falls back to mock per sample if a call fails, exactly like production). Use this
  to produce the numbers that go in the README.

Outputs ``eval/results/latest.json`` and ``eval/results/report.md``.

Usage:
    python -m eval.run_eval --mode mock
    python -m eval.run_eval --mode real --include-unlabeled
    python -m eval.run_eval --mode mock --out eval/results/baseline.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.config import Settings
from eval.matching import match_items
from eval.metrics import (
    Aggregate,
    evaluate_items,
    field_accuracy,
    quantity_error,
)
from eval.pipeline_eval import predict
from eval.report import render_report
from eval.schema import GroundTruth

EVAL_DIR = Path(__file__).resolve().parent
DATASET_DIR = EVAL_DIR / "dataset"
RESULTS_DIR = EVAL_DIR / "results"
REPO_ROOT = EVAL_DIR.parents[1]  # backend/eval -> backend -> repo root
SAMPLES_DIR = REPO_ROOT / "samples"

_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

SMALL_SAMPLE_THRESHOLD = 5


def _content_type(path: Path) -> str:
    return _CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")


def _load_manifest(dataset_dir: Path) -> list[dict]:
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    return manifest["samples"]


def _build_settings(mode: str) -> Settings:
    """Force mock in mock-mode; use auto (Gemini-if-key) in real-mode.

    Explicit kwargs take precedence over env, so mock-mode is deterministic even if
    a ``GEMINI_API_KEY`` happens to be set in the environment.
    """
    if mode == "mock":
        return Settings(mto_provider="mock", gemini_api_key="")
    return Settings(mto_provider="auto")


def run(mode: str, include_unlabeled: bool, qty_tol: float) -> dict:
    settings = _build_settings(mode)
    samples = _load_manifest(DATASET_DIR)

    per_sample: list[dict] = []
    agg_post = Aggregate()
    slices: dict[str, Aggregate] = {}
    ablation_raw = Aggregate()
    ablation_post = Aggregate()
    pooled_matched: list = []  # matched pairs (post arm) for pooled field/qty metrics
    raw_summary_flags: list[dict] = []
    post_summary_flags: list[dict] = []

    n_labeled_available = sum(1 for s in samples if s.get("labeled"))
    skipped: list[str] = []

    for entry in samples:
        if not entry.get("labeled") and not include_unlabeled:
            skipped.append(entry["name"])
            continue

        gt = GroundTruth.model_validate_json(
            (DATASET_DIR / entry["gt"]).read_text(encoding="utf-8")
        )
        sample_path = SAMPLES_DIR / entry["file"]
        if not sample_path.exists():
            skipped.append(f"{entry['name']} (missing sample file)")
            continue

        content = sample_path.read_bytes()
        pred = predict(content, _content_type(sample_path), settings)

        post_metrics = evaluate_items(pred.post_items, gt.items, pred.post_summary, gt.summary, qty_tol)
        raw_metrics = evaluate_items(pred.raw_items, gt.items, pred.raw_summary, gt.summary, qty_tol)

        agg_post.add(post_metrics)
        ablation_post.add(post_metrics)
        ablation_raw.add(raw_metrics)
        slices.setdefault(gt.source_type, Aggregate()).add(post_metrics)

        # Pool matched pairs (post arm) for overall field/quantity accuracy.
        pooled_matched.extend(match_items(pred.post_items, gt.items).matched)
        post_summary_flags.append(post_metrics.summary)
        raw_summary_flags.append(raw_metrics.summary)

        per_sample.append(
            {
                "name": entry["name"],
                "source_type": gt.source_type,
                "provider": pred.provider,
                "post": post_metrics.as_dict(),
                "raw": raw_metrics.as_dict(),
            }
        )

    # Pooled field accuracy + quantity error across all matched (post) pairs.
    fa = field_accuracy(pooled_matched).as_dict()
    qe = quantity_error(pooled_matched, qty_tol).as_dict()

    def _summary_fracs(flags: list[dict]) -> tuple[float, float]:
        if not flags:
            return 0.0, 0.0
        exact = sum(f.get("exact_frac", 0.0) for f in flags) / len(flags)
        within = sum(f.get("within_tol_frac", 0.0) for f in flags) / len(flags)
        return round(exact, 4), round(within, 4)

    post_exact, post_within = _summary_fracs(post_summary_flags)
    raw_exact, raw_within = _summary_fracs(raw_summary_flags)

    ablation = {
        "raw": {**ablation_raw.as_dict(), "summary_exact_frac": raw_exact, "summary_within_tol_frac": raw_within},
        "post": {**ablation_post.as_dict(), "summary_exact_frac": post_exact, "summary_within_tol_frac": post_within},
    }

    notes: list[str] = []
    if mode == "mock":
        notes.append(
            "MOCK mode: the offline provider returns the labelled Loop-3 MTO for any "
            "input, so only fully-labelled samples that match it are scored. These "
            "numbers verify the pipeline + eval plumbing deterministically; they are "
            "NOT real extraction accuracy. Run `--mode real` with a key for that."
        )
    if agg_post.n_samples and agg_post.n_samples < SMALL_SAMPLE_THRESHOLD:
        notes.append(
            f"Small sample: N={agg_post.n_samples}. Treat all figures as indicative, "
            "not statistically robust. Label more drawings in eval/dataset/ to grow N."
        )
    if skipped:
        notes.append("Skipped (unlabeled or missing): " + ", ".join(skipped) +
                     ". Set `labeled: true` after hand-labelling, or pass --include-unlabeled.")

    return {
        "mode": mode,
        "provider": "gemini" if (mode == "real" and settings.use_gemini) else "mock",
        "n_samples": agg_post.n_samples,
        "n_labeled_available": n_labeled_available,
        "qty_tol_frac": qty_tol,
        "generated_by": "eval.run_eval",
        "aggregate": agg_post.as_dict(),
        "field_accuracy": fa,
        "quantity_error": qe,
        "slices": {k: v.as_dict() for k, v in slices.items()},
        "ablation": ablation,
        "per_sample": per_sample,
        "notes": notes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the isometric -> MTO pipeline.")
    parser.add_argument("--mode", choices=["mock", "real"], default="mock")
    parser.add_argument("--include-unlabeled", action="store_true",
                        help="Also score partial/unlabeled ground-truth files.")
    parser.add_argument("--qty-tol", type=float, default=0.10,
                        help="Fractional tolerance for quantity/summary within-tolerance metrics.")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR / "latest.json",
                        help="Where to write the JSON results.")
    parser.add_argument("--report", type=Path, default=RESULTS_DIR / "report.md",
                        help="Where to write the Markdown report.")
    args = parser.parse_args(argv)

    results = run(args.mode, args.include_unlabeled, args.qty_tol)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render_report(results), encoding="utf-8")

    agg = results["aggregate"]["micro"]
    print(f"[eval] mode={results['mode']} provider={results['provider']} "
          f"N={results['n_samples']}  micro-F1={agg['f1']:.3f} "
          f"(P={agg['precision']:.3f} R={agg['recall']:.3f})")
    for note in results["notes"]:
        print(f"[eval] note: {note}")
    print(f"[eval] wrote {args.out} and {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
