"""Render an MTO to CSV for download.

The column set mirrors the on-screen table (brief Section 2.2). A short metadata
preamble is included as comment-style rows so the exported file is
self-describing when opened in Excel, without breaking the main table parse.
"""

from __future__ import annotations

import csv
import io

from app.models.mto import MTO

_COLUMNS = [
    "item_no",
    "category",
    "description",
    "size_nps",
    "schedule_rating",
    "material_spec",
    "end_type",
    "quantity",
    "unit",
    "length_m",
    "confidence",
    "remarks",
]


def mto_to_csv(mto: MTO) -> str:
    """Serialise an MTO to a CSV string (header preamble + item rows)."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")

    meta = mto.drawing_meta
    writer.writerow(["# Material Take-Off"])
    writer.writerow(["# provider", mto.provider])
    writer.writerow(["# drawing_no", meta.drawing_no, "revision", meta.revision])
    writer.writerow(["# line_number", meta.line_number, "material_class", meta.material_class])
    writer.writerow([])

    writer.writerow(_COLUMNS)
    for item in mto.items:
        writer.writerow(
            [
                item.item_no,
                item.category,
                item.description,
                item.size_nps,
                item.schedule_rating,
                item.material_spec,
                item.end_type,
                item.quantity,
                item.unit,
                "" if item.length_m is None else item.length_m,
                round(item.confidence, 2),
                item.remarks,
            ]
        )

    writer.writerow([])
    s = mto.summary
    writer.writerow(["# Summary"])
    writer.writerow(["# total_pipe_length_m", s.total_pipe_length_m])
    writer.writerow(["# fittings", s.fittings, "flanges", s.flanges, "valves", s.valves])
    writer.writerow(["# gaskets", s.gaskets, "bolt_sets", s.bolt_sets])
    writer.writerow(["# field_welds", s.field_welds, "shop_welds", s.shop_welds])
    return buf.getvalue()


def csv_filename(mto: MTO) -> str:
    """A friendly download filename derived from the drawing number."""
    base = (mto.drawing_meta.drawing_no or "mto").strip().replace(" ", "_")
    safe = "".join(c for c in base if c.isalnum() or c in ("-", "_")) or "mto"
    return f"{safe}_mto.csv"
