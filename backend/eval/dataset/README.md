# Eval dataset — labelling schema

Each drawing in `samples/` gets one **ground-truth** file here named
`<name>.gt.json`. Ground truth is the *expected* Material Take-Off for that
drawing — the yardstick the pipeline's output is scored against.

## File format

A `.gt.json` file (validated by `eval/schema.py::GroundTruth`):

| Field | Type | Meaning |
|---|---|---|
| `name` | string | Stable id; matches the `manifest.json` entry. |
| `source_type` | `cad` \| `hand_drawn` \| `scanned` | Drives **slice analysis** (hand-drawn is harder). |
| `file` | string | Sample filename, relative to the repo-root `samples/` dir. |
| `labeled` | bool | `true` only when fully hand-verified. Partial seeds use `false`. |
| `notes` | string | Legibility caveats, assumptions, provenance. |
| `items` | array | The expected MTO line items (see below). |
| `summary` | object | The expected roll-up totals. |

### Item fields

Items mirror `app.models.mto.MTOItem`, so a GT file reads just like an MTO:

| Field | Notes |
|---|---|
| `component_type` | One of `PIPE`, `FITTING`, `FLANGE`, `VALVE`, `GASKET`, `BOLT`, `SUPPORT`, `INSTRUMENT`. |
| `description` | Free text; used only as a tie-breaker during matching. |
| `size_nps` | e.g. `6"`, `1.5"`, `2"x1.5"` (reducer). Matching uses the **primary** leg. |
| `schedule_rating` | Either a wall schedule (`SCH 40`) **or** a pressure class (`CL150`). The metrics split these into *schedule* and *class/rating* automatically. |
| `material_spec`, `end_type` | Reference only. |
| `quantity` | Count for everything except PIPE. |
| `unit` | `M` (pipe), `EA`, or `SET`. |
| `length_m` | PIPE only — the total cut length in metres. This is the quantity PIPE is scored on. |

### Summary fields

`total_pipe_length_m`, `fittings`, `flanges`, `valves`, `gaskets`, `bolt_sets`,
`supports`, `instruments`, `field_welds`, `shop_welds` — same shape as
`MTOSummary`.

## How matching works (so you label consistently)

- A predicted row matches a GT row only if the **component type** is the same and
  the **NPS** matches (within tolerance, default exact).
- Remaining fields (class/rating, schedule, unit, description) refine the score
  and are then reported as **field accuracy** on matched rows.
- **PIPE is scored by `length_m`**; everything else by `quantity`.
- **GASKET/BOLT** are derived by the pipeline (1 each per flanged joint), so label
  them as the *totals* you expect (one gasket row of `quantity = N joints`, one
  bolt-set row of `quantity = N joints`) — matching ignores their (blank) size.

## Adding a new labelled drawing

1. Drop the drawing in the repo-root `samples/` dir.
2. Copy `templates/example.gt.json` to `<name>.gt.json` and fill it in from the
   drawing. Set `labeled: true` when done.
3. Add an entry to `manifest.json` with the right `source_type`.
4. Run `python -m eval.run_eval --mode mock` (deterministic) or `--mode real`
   (needs `GEMINI_API_KEY`) and read `eval/results/report.md`.

## Current state (honest)

- `provided_marked_isometric.gt.json` — **fully labelled** (`labeled: true`). It is
  the verified Loop-3 take-off and also equals the offline mock, so mock-mode eval
  is exact and deterministic for it.
- The other three are **partial seeds** (`labeled: false`) built from the README's
  per-sample notes. They are excluded from scored aggregates until you finish
  labelling them and flip `labeled` to `true`. They exist so slice analysis (cad /
  hand_drawn / scanned) becomes meaningful once labelled and run in real mode.
