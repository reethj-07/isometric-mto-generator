"""Regression gate for CI.

Compares the latest eval run against a committed baseline and fails (exit 1) if
aggregate micro-F1 regressed by more than ``--epsilon`` below the baseline, or
fell below an absolute ``--floor``. Run ``eval.run_eval`` first to produce
``latest.json``.

Usage:
    python -m eval.gate
    python -m eval.gate --latest eval/results/latest.json \
        --baseline eval/results/baseline.json --epsilon 0.02 --floor 0.0
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def _micro_f1(path: Path) -> float:
    data = json.loads(path.read_text(encoding="utf-8"))
    return float(data["aggregate"]["micro"]["f1"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fail if eval F1 regressed vs baseline.")
    parser.add_argument("--latest", type=Path, default=RESULTS_DIR / "latest.json")
    parser.add_argument("--baseline", type=Path, default=RESULTS_DIR / "baseline.json")
    parser.add_argument("--epsilon", type=float, default=0.02,
                        help="Allowed drop below baseline F1 before failing.")
    parser.add_argument("--floor", type=float, default=0.0,
                        help="Absolute minimum acceptable F1 regardless of baseline.")
    args = parser.parse_args(argv)

    if not args.latest.exists():
        print(f"[gate] FAIL: {args.latest} not found — run `python -m eval.run_eval` first.")
        return 1
    if not args.baseline.exists():
        print(f"[gate] FAIL: {args.baseline} not found — generate it from a mock run "
              "(`python -m eval.run_eval --mode mock --out eval/results/baseline.json`).")
        return 1

    latest = _micro_f1(args.latest)
    baseline = _micro_f1(args.baseline)
    threshold = max(args.floor, baseline - args.epsilon)

    print(f"[gate] latest micro-F1 = {latest:.4f}")
    print(f"[gate] baseline micro-F1 = {baseline:.4f} (epsilon={args.epsilon}, floor={args.floor})")
    print(f"[gate] required >= {threshold:.4f}")

    if latest + 1e-9 < threshold:
        print("[gate] FAIL: aggregate F1 regressed below the allowed threshold.")
        return 1
    print("[gate] PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
