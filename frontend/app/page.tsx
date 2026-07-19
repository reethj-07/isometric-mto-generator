"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import UploadDropzone from "@/components/UploadDropzone";
import { ApiError, getHealth, uploadDrawing } from "@/lib/api";
import { useApiToken } from "@/lib/clerk";
import type { HealthResponse } from "@/lib/types";

export default function UploadPage() {
  const router = useRouter();
  const getToken = useApiToken();
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    getHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  async function handleFile(file: File) {
    setError(null);
    setUploading(true);
    try {
      const token = await getToken();
      const { job_id } = await uploadDrawing(file, token);
      router.push(`/results/${job_id}`);
    } catch (e) {
      const msg =
        e instanceof ApiError
          ? e.message
          : "Could not reach the backend. Is it running on port 8000?";
      setError(msg);
      setUploading(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-900">
          Generate a Material Take-Off
        </h1>
        <p className="mt-1 text-slate-600">
          Upload a single piping isometric drawing. The AI pipeline extracts the
          components and returns a structured MTO with a CSV export.
        </p>
      </div>

      {health && (
        <div
          className={[
            "mb-4 flex items-center gap-2 rounded-md px-3 py-2 text-sm",
            health.mock_mode
              ? "bg-amber-50 text-amber-800"
              : "bg-teal-50 text-teal-800",
          ].join(" ")}
        >
          <span
            className={[
              "inline-block h-2 w-2 rounded-full",
              health.mock_mode ? "bg-amber-500" : "bg-teal-500",
            ].join(" ")}
          />
          {health.mock_mode ? (
            <span>
              <strong>Mock mode:</strong> no API key configured — results are
              labelled sample data. Set <code>GEMINI_API_KEY</code> for real
              extraction.
            </span>
          ) : (
            <span>
              <strong>Live mode:</strong> using{" "}
              <code>{health.provider}</code>
              {health.model ? ` (${health.model})` : ""}.
            </span>
          )}
        </div>
      )}

      {uploading ? (
        <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-slate-200 bg-white p-12">
          <Spinner />
          <p className="text-slate-600">Uploading and queuing your drawing…</p>
        </div>
      ) : (
        <UploadDropzone onFile={handleFile} disabled={uploading} />
      )}

      {error && (
        <p className="mt-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}

      <div className="mt-8 rounded-lg border border-slate-200 bg-white p-4 text-sm text-slate-600">
        <p className="font-medium text-slate-800">What happens next</p>
        <ol className="mt-2 list-decimal space-y-1 pl-5">
          <li>The file is validated and normalised (PDF → image).</li>
          <li>A vision model reads components, sizes and weld marks.</li>
          <li>
            Post-processing enforces MTO conventions (pipe by length, fittings
            by count, gaskets &amp; bolts derived per flanged joint).
          </li>
          <li>You get a table, summary and CSV download.</li>
        </ol>
      </div>
    </div>
  );
}

function Spinner() {
  return (
    <svg
      className="h-8 w-8 animate-spin text-brand"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <circle
        className="opacity-25"
        cx="12"
        cy="12"
        r="10"
        stroke="currentColor"
        strokeWidth="4"
      />
      <path
        className="opacity-75"
        fill="currentColor"
        d="M4 12a8 8 0 0 1 8-8V0C5.4 0 0 5.4 0 12h4z"
      />
    </svg>
  );
}
