# MTO extraction — evaluation report

- **Mode**: `mock`  
- **Provider**: `mock`  
- **Samples scored (N)**: 1  
- **Quantity tolerance**: ±10.0%  

> MOCK mode: the offline provider returns the labelled Loop-3 MTO for any input, so only fully-labelled samples that match it are scored. These numbers verify the pipeline + eval plumbing deterministically; they are NOT real extraction accuracy. Run `--mode real` with a key for that.

> Small sample: N=1. Treat all figures as indicative, not statistically robust. Label more drawings in eval/dataset/ to grow N.

> Skipped (unlabeled or missing): sample_clean_isometric, sample_haer_piping_isometric, sample_powerplant_isometric. Set `labeled: true` after hand-labelling, or pass --include-unlabeled.

## Aggregate detection (post-processed output)

| Scope | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Micro (all items) | 16 | 0 | 0 | 100.0% | 100.0% | 100.0% |

**Macro-F1 (mean over component types): 100.0%**

Per component type:

| Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| PIPE | 3 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| FITTING | 7 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| FLANGE | 2 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| VALVE | 1 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| GASKET | 1 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| BOLT | 1 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| SUPPORT | 1 | 0 | 0 | 100.0% | 100.0% | 100.0% |

## Field accuracy & quantity error (matched items)

On **16** matched items:

| Size/NPS | Class/Rating | Schedule | Unit |
|---|---|---|---|
| 100.0% | 100.0% | 100.0% | 100.0% |

Quantity error (length for PIPE, count otherwise):

| MAE | MAPE | Within tolerance |
|---|---|---|
| 0.000 | 0.0% | 100.0% |

## Slice analysis (by source type)

| Source type | N | TP | FP | FN | Precision | Recall | F1 | Macro-F1 |
|---|---|---|---|---|---|---|---|---|
| hand_drawn | 1 | 16 | 0 | 0 | 100.0% | 100.0% | 100.0% | 100.0% |

## Ablation — raw LLM output vs deterministic post-processing

Same samples, scored before and after the ASME post-processing (unit normalisation, gasket/bolt derivation, summary recompute):

| Stage | TP | FP | FN | Precision | Recall | F1 | Summary exact | Summary ±tol |
|---|---|---|---|---|---|---|---|---|
| Raw LLM | 14 | 0 | 2 | 100.0% | 87.5% | 93.3% | 80.0% | 80.0% |
| Post-processed | 16 | 0 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

**Post-processing changes micro-F1 by +0.067** (and is what makes summary totals and derived gasket/bolt rows correct).

## Per-sample breakdown (post-processed)

| Sample | Source | Provider | TP | FP | FN | F1 | Summary exact |
|---|---|---|---|---|---|---|---|
| provided_marked_isometric | hand_drawn | mock | 16 | 0 | 0 | 100.0% | 100.0% |

