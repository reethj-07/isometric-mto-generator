# MTO extraction — evaluation report

- **Mode**: `real`  
- **Provider**: `gemini`  
- **Samples scored (N)**: 4  
- **Quantity tolerance**: ±10.0%  

> Small sample: N=4. Treat all figures as indicative, not statistically robust. Label more drawings in eval/dataset/ to grow N.

## Aggregate detection (post-processed output)

| Scope | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Micro (all items) | 11 | 35 | 9 | 23.9% | 55.0% | 33.3% |

**Macro-F1 (mean over component types): 20.2%**

Per component type:

| Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| PIPE | 3 | 7 | 1 | 30.0% | 75.0% | 42.9% |
| FITTING | 4 | 13 | 3 | 23.5% | 57.1% | 33.3% |
| FLANGE | 1 | 4 | 1 | 20.0% | 50.0% | 28.6% |
| VALVE | 1 | 2 | 2 | 33.3% | 33.3% | 33.3% |
| GASKET | 1 | 3 | 0 | 25.0% | 100.0% | 40.0% |
| BOLT | 1 | 3 | 0 | 25.0% | 100.0% | 40.0% |
| SUPPORT | 0 | 2 | 1 | 0.0% | 0.0% | 0.0% |
| INSTRUMENT | 0 | 1 | 1 | 0.0% | 0.0% | 0.0% |

## Field accuracy & quantity error (matched items)

On **11** matched items:

| Size/NPS | Class/Rating | Schedule | Unit |
|---|---|---|---|
| 90.9% | 81.8% | 36.4% | 100.0% |

Quantity error (length for PIPE, count otherwise):

| MAE | MAPE | Within tolerance |
|---|---|---|
| 6.030 | 65.2% | 18.2% |

## Slice analysis (by source type)

| Source type | N | TP | FP | FN | Precision | Recall | F1 | Macro-F1 |
|---|---|---|---|---|---|---|---|---|
| hand_drawn | 1 | 10 | 2 | 6 | 83.3% | 62.5% | 71.4% | 71.4% |
| cad | 2 | 1 | 17 | 0 | 5.6% | 100.0% | 10.5% | 4.8% |
| scanned | 1 | 0 | 16 | 3 | 0.0% | 0.0% | 0.0% | 0.0% |

## Ablation — raw LLM output vs deterministic post-processing

Same samples, scored before and after the ASME post-processing (unit normalisation, gasket/bolt derivation, summary recompute):

| Stage | TP | FP | FN | Precision | Recall | F1 | Summary exact | Summary ±tol |
|---|---|---|---|---|---|---|---|---|
| Raw LLM | 9 | 29 | 11 | 23.7% | 45.0% | 31.0% | 35.0% | 35.0% |
| Post-processed | 11 | 35 | 9 | 23.9% | 55.0% | 33.3% | 20.0% | 20.0% |

**Post-processing changes micro-F1 by +0.023** (and is what makes summary totals and derived gasket/bolt rows correct).

## Per-sample breakdown (post-processed)

| Sample | Source | Provider | TP | FP | FN | F1 | Summary exact |
|---|---|---|---|---|---|---|---|
| provided_marked_isometric | hand_drawn | gemini | 10 | 2 | 6 | 71.4% | 20.0% |
| sample_clean_isometric | cad | gemini | 0 | 8 | 0 | 0.0% | 40.0% |
| sample_haer_piping_isometric | scanned | mock | 0 | 16 | 3 | 0.0% | 0.0% |
| sample_powerplant_isometric | cad | gemini | 1 | 9 | 0 | 18.2% | 20.0% |

