# Evaluation framework

A reusable harness that measures how well the pipeline turns a drawing into a
Material Take-Off, against hand-labelled ground truth. It reports item-level
detection (P/R/F1, micro + macro + per-type), field accuracy, quantity error,
summary correctness, a **source-type slice analysis**, and an **ablation** of raw
LLM output vs the deterministic ASME post-processing.

```
eval/
├─ dataset/                 # ground truth (see dataset/README.md for the schema)
│  ├─ manifest.json         # index of samples + source_type for slicing
│  ├─ <name>.gt.json        # expected items + summary per drawing
│  └─ templates/            # copy example.gt.json to label a new drawing
├─ schema.py                # ComparableItem / GroundTruth models
├─ matching.py              # NPS parsing, similarity, greedy assignment
├─ metrics.py               # detection / field / quantity / summary metrics
├─ pipeline_eval.py         # runs the real pipeline; exposes raw + post arms
├─ report.py                # renders report.md
├─ run_eval.py              # runner (mock / real modes)
├─ gate.py                  # CI regression gate vs baseline.json
└─ results/
   ├─ baseline.json         # committed gate reference (from a mock run)
   ├─ latest.json           # last run (gitignored)
   └─ report.md             # last run, human-readable (gitignored)
```

## Modes

**MOCK** (default, used by CI) — forces the offline mock provider. Deterministic,
no key, no network. Because the mock returns the labelled Loop-3 MTO for any input,
only the fully-labelled `provided_marked_isometric` sample is scored; the numbers
verify the pipeline + eval plumbing, **not** real extraction accuracy.

```bash
cd backend
python -m eval.run_eval --mode mock      # writes results/latest.json + report.md
python -m eval.gate                       # compares latest vs baseline, exits non-zero on regression
```

**REAL** — uses Gemini when `GEMINI_API_KEY` is set (per-sample mock fallback on
failure, like production). Use this to produce the numbers pasted into the README.

```bash
cd backend
export GEMINI_API_KEY=...        # PowerShell: $env:GEMINI_API_KEY="..."
python -m eval.run_eval --mode real --include-unlabeled \
    --out eval/results/real_latest.json --report eval/results/real_report.md
```

## Regenerating the baseline

The gate reference is generated from a deterministic mock run — never hand-edited:

```bash
python -m eval.run_eval --mode mock --out eval/results/baseline.json
```

## Honesty notes

- Every run prints `N` (samples scored) and a small-sample caveat.
- The README's real-mode accuracy table is a **placeholder** until you run
  `--mode real` and paste the numbers — nothing there is fabricated.
- Partial/unlabeled ground-truth seeds are excluded from scored aggregates until
  you finish labelling them (`labeled: true`).
