import type { DrawingMeta } from "@/lib/types";

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 py-1.5">
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-right font-medium text-slate-800">
        {value?.trim() ? value : <span className="text-slate-400">—</span>}
      </dd>
    </div>
  );
}

export default function MetaPanel({ meta }: { meta: DrawingMeta }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <h3 className="mb-2 text-sm font-semibold text-slate-900">
        Drawing metadata
      </h3>
      <dl className="divide-y divide-slate-100 text-sm">
        <Row label="Drawing no." value={meta.drawing_no} />
        <Row label="Revision" value={meta.revision} />
        <Row label="Line number" value={meta.line_number} />
        <Row label="Nominal size" value={meta.nps} />
        <Row label="Material class" value={meta.material_class} />
        <Row label="Service" value={meta.service} />
      </dl>
    </div>
  );
}
