"use client";

import { useState } from "react";
import { previewUrl } from "@/lib/api";

export default function DrawingPreview({ jobId }: { jobId: string }) {
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3">
      <h3 className="mb-2 text-sm font-semibold text-slate-900">
        Uploaded drawing
      </h3>
      <div className="relative flex min-h-[240px] items-center justify-center overflow-hidden rounded bg-slate-50">
        {!loaded && !failed && (
          <span className="text-sm text-slate-400">Loading preview…</span>
        )}
        {failed ? (
          <span className="p-6 text-sm text-slate-400">
            Preview unavailable.
          </span>
        ) : (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={previewUrl(jobId)}
            alt="Uploaded isometric drawing"
            className={`max-h-[520px] w-full object-contain ${loaded ? "" : "opacity-0"}`}
            onLoad={() => setLoaded(true)}
            onError={() => setFailed(true)}
          />
        )}
      </div>
    </div>
  );
}
