import type { JobStatus } from "@/lib/types";
import Spinner from "./Spinner";

const LABELS: Record<JobStatus, string> = {
  queued: "Queued — waiting for a worker…",
  processing: "Analysing the drawing and extracting components…",
  done: "Done.",
  error: "Failed.",
};

export default function ProcessingState({ status }: { status: JobStatus }) {
  return (
    <div className="flex flex-col items-center justify-center gap-4 rounded-xl border border-slate-200 bg-white p-16">
      <Spinner className="h-10 w-10" />
      <div className="text-center">
        <p className="font-medium text-slate-800">{LABELS[status]}</p>
        <p className="mt-1 text-sm text-slate-500">
          This usually takes a few seconds. The page updates automatically.
        </p>
      </div>
    </div>
  );
}
