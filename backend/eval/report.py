"""Render a machine-readable results dict into a human-readable Markdown report."""

from __future__ import annotations


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _det_row(label: str, d: dict) -> str:
    return (
        f"| {label} | {d['tp']} | {d['fp']} | {d['fn']} | "
        f"{_pct(d['precision'])} | {_pct(d['recall'])} | {_pct(d['f1'])} |"
    )


def _aggregate_block(agg: dict) -> list[str]:
    lines = [
        "| Scope | TP | FP | FN | Precision | Recall | F1 |",
        "|---|---|---|---|---|---|---|",
        _det_row("Micro (all items)", agg["micro"]),
    ]
    lines.append(f"\n**Macro-F1 (mean over component types): {_pct(agg['macro_f1'])}**")
    if agg.get("per_type"):
        lines += [
            "",
            "Per component type:",
            "",
            "| Type | TP | FP | FN | Precision | Recall | F1 |",
            "|---|---|---|---|---|---|---|",
        ]
        for t, d in agg["per_type"].items():
            lines.append(_det_row(t, d))
    return lines


def render_report(results: dict) -> str:
    """Build the full report.md content from the results dict produced by run_eval."""
    out: list[str] = []
    out.append("# MTO extraction — evaluation report")
    out.append("")
    out.append(f"- **Mode**: `{results['mode']}`  ")
    out.append(f"- **Provider**: `{results['provider']}`  ")
    out.append(f"- **Samples scored (N)**: {results['n_samples']}  ")
    out.append(f"- **Quantity tolerance**: ±{_pct(results['qty_tol_frac'])}  ")
    out.append("")

    for note in results.get("notes", []):
        out.append(f"> {note}")
        out.append("")

    if results["n_samples"] == 0:
        out.append("_No labelled samples were scored. Label a drawing "
                   "(`labeled: true`) and re-run._")
        return "\n".join(out) + "\n"

    # --- Aggregate (post-processed = the served MTO) ------------------------
    out.append("## Aggregate detection (post-processed output)")
    out.append("")
    out += _aggregate_block(results["aggregate"])
    out.append("")

    # --- Field accuracy + quantity error -----------------------------------
    fa = results.get("field_accuracy", {})
    qe = results.get("quantity_error", {})
    if fa or qe:
        out.append("## Field accuracy & quantity error (matched items)")
        out.append("")
        if fa:
            out.append(f"On **{fa.get('n_matched', 0)}** matched items:")
            out.append("")
            out.append("| Size/NPS | Class/Rating | Schedule | Unit |")
            out.append("|---|---|---|---|")
            out.append(f"| {_pct(fa.get('size', 0))} | {_pct(fa.get('rating', 0))} | "
                       f"{_pct(fa.get('schedule', 0))} | {_pct(fa.get('unit', 0))} |")
            out.append("")
        if qe:
            out.append("Quantity error (length for PIPE, count otherwise):")
            out.append("")
            out.append("| MAE | MAPE | Within tolerance |")
            out.append("|---|---|---|")
            out.append(f"| {qe.get('mae', 0):.3f} | {qe.get('mape', 0):.1f}% | "
                       f"{_pct(qe.get('within_tol_frac', 0))} |")
            out.append("")

    # --- Slice analysis ----------------------------------------------------
    slices = results.get("slices", {})
    if slices:
        out.append("## Slice analysis (by source type)")
        out.append("")
        out.append("| Source type | N | TP | FP | FN | Precision | Recall | F1 | Macro-F1 |")
        out.append("|---|---|---|---|---|---|---|---|---|")
        for stype, agg in slices.items():
            m = agg["micro"]
            out.append(
                f"| {stype} | {agg['n_samples']} | {m['tp']} | {m['fp']} | {m['fn']} | "
                f"{_pct(m['precision'])} | {_pct(m['recall'])} | {_pct(m['f1'])} | "
                f"{_pct(agg['macro_f1'])} |"
            )
        out.append("")

    # --- Ablation ----------------------------------------------------------
    ab = results.get("ablation", {})
    if ab:
        out.append("## Ablation — raw LLM output vs deterministic post-processing")
        out.append("")
        out.append("Same samples, scored before and after the ASME post-processing "
                   "(unit normalisation, gasket/bolt derivation, summary recompute):")
        out.append("")
        out.append("| Stage | TP | FP | FN | Precision | Recall | F1 | Summary exact | Summary ±tol |")
        out.append("|---|---|---|---|---|---|---|---|---|")
        for stage in ("raw", "post"):
            if stage not in ab:
                continue
            a = ab[stage]
            m = a["micro"]
            se = a.get("summary_exact_frac", 0.0)
            sw = a.get("summary_within_tol_frac", 0.0)
            label = "Raw LLM" if stage == "raw" else "Post-processed"
            out.append(
                f"| {label} | {m['tp']} | {m['fp']} | {m['fn']} | "
                f"{_pct(m['precision'])} | {_pct(m['recall'])} | {_pct(m['f1'])} | "
                f"{_pct(se)} | {_pct(sw)} |"
            )
        out.append("")
        if "raw" in ab and "post" in ab:
            d_f1 = ab["post"]["micro"]["f1"] - ab["raw"]["micro"]["f1"]
            out.append(f"**Post-processing changes micro-F1 by {d_f1:+.3f}** "
                       "(and is what makes summary totals and derived gasket/bolt "
                       "rows correct).")
            out.append("")

    # --- Per-sample --------------------------------------------------------
    out.append("## Per-sample breakdown (post-processed)")
    out.append("")
    out.append("| Sample | Source | Provider | TP | FP | FN | F1 | Summary exact |")
    out.append("|---|---|---|---|---|---|---|---|")
    for s in results.get("per_sample", []):
        p = s["post"]["detection"]
        se = s["post"]["summary"].get("exact_frac", 0.0)
        out.append(
            f"| {s['name']} | {s['source_type']} | {s['provider']} | "
            f"{p['tp']} | {p['fp']} | {p['fn']} | {_pct(p['f1'])} | {_pct(se)} |"
        )
    out.append("")
    return "\n".join(out) + "\n"
