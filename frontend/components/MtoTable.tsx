import type { Category, MTOItem } from "@/lib/types";
import ConfidenceBar from "./ConfidenceBar";

const CATEGORY_STYLES: Record<Category, string> = {
  PIPE: "bg-sky-100 text-sky-800",
  FITTING: "bg-indigo-100 text-indigo-800",
  FLANGE: "bg-violet-100 text-violet-800",
  VALVE: "bg-rose-100 text-rose-800",
  GASKET: "bg-emerald-100 text-emerald-800",
  BOLT: "bg-lime-100 text-lime-800",
  SUPPORT: "bg-slate-200 text-slate-700",
  INSTRUMENT: "bg-amber-100 text-amber-800",
};

function CategoryTag({ category }: { category: Category }) {
  return (
    <span
      className={`inline-block rounded px-1.5 py-0.5 text-xs font-medium ${CATEGORY_STYLES[category] ?? "bg-slate-100"}`}
    >
      {category}
    </span>
  );
}

export default function MtoTable({ items }: { items: MTOItem[] }) {
  if (items.length === 0) {
    return (
      <div className="rounded-lg border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
        No components were identified on this drawing.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th className="px-3 py-2">#</th>
            <th className="px-3 py-2">Category</th>
            <th className="px-3 py-2">Description</th>
            <th className="px-3 py-2">Size</th>
            <th className="px-3 py-2">Sched / Rating</th>
            <th className="px-3 py-2">Material</th>
            <th className="px-3 py-2">End</th>
            <th className="px-3 py-2 text-right">Qty</th>
            <th className="px-3 py-2">Unit</th>
            <th className="px-3 py-2 text-right">Length (m)</th>
            <th className="px-3 py-2">Confidence</th>
            <th className="px-3 py-2">Remarks</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {items.map((item) => (
            <tr key={item.item_no} className="hover:bg-slate-50">
              <td className="px-3 py-2 tabular-nums text-slate-400">{item.item_no}</td>
              <td className="px-3 py-2"><CategoryTag category={item.category} /></td>
              <td className="px-3 py-2 text-slate-800">{item.description}</td>
              <td className="px-3 py-2 whitespace-nowrap">{item.size_nps || "—"}</td>
              <td className="px-3 py-2 whitespace-nowrap">{item.schedule_rating || "—"}</td>
              <td className="px-3 py-2 whitespace-nowrap">{item.material_spec || "—"}</td>
              <td className="px-3 py-2">{item.end_type || "—"}</td>
              <td className="px-3 py-2 text-right tabular-nums">{item.quantity}</td>
              <td className="px-3 py-2">{item.unit}</td>
              <td className="px-3 py-2 text-right tabular-nums">
                {item.length_m ?? "—"}
              </td>
              <td className="px-3 py-2"><ConfidenceBar value={item.confidence} /></td>
              <td className="px-3 py-2 text-slate-500">{item.remarks || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
