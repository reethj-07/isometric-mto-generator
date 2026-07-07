import type { MTOSummary } from "@/lib/types";

function Card({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
        {value}
      </div>
      {hint && <div className="text-xs text-slate-400">{hint}</div>}
    </div>
  );
}

export default function SummaryCards({ summary }: { summary: MTOSummary }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
      <Card label="Pipe length" value={`${summary.total_pipe_length_m} m`} />
      <Card label="Fittings" value={summary.fittings} />
      <Card label="Flanges" value={summary.flanges} />
      <Card label="Valves" value={summary.valves} />
      <Card label="Gasket sets" value={summary.gaskets} hint="1 per flanged joint" />
      <Card label="Bolt sets" value={summary.bolt_sets} hint="1 per flanged joint" />
      <Card
        label="Welds"
        value={summary.field_welds + summary.shop_welds}
        hint={`${summary.field_welds} field · ${summary.shop_welds} shop`}
      />
      <Card label="Supports" value={summary.supports} />
    </div>
  );
}
