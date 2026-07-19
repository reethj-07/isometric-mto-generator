"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import DrawingPreview from "@/components/DrawingPreview";
import ErrorState from "@/components/ErrorState";
import MetaPanel from "@/components/MetaPanel";
import MockBadge from "@/components/MockBadge";
import MtoTable from "@/components/MtoTable";
import ProcessingState from "@/components/ProcessingState";
import SummaryCards from "@/components/SummaryCards";
import WarningsBanner from "@/components/WarningsBanner";
import { ApiError, csvUrl, getJob } from "@/lib/api";
import { useApiToken } from "@/lib/clerk";
import type { JobStatusResponse } from "@/lib/types";

const POLL_MS = 1500;
const POLL_TIMEOUT_MS = 120_000;

export default function ResultsPage() {
  const params = useParams<{ jobId: string }>();
  const jobId = params.jobId;
  const getToken = useApiToken();

  const [job, setJob] = useState<JobStatusResponse | null>(null);
  const [fatal, setFatal] = useState<string | null>(null);
  const startedAt = useRef<number>(Date.now());

  const poll = useCallback(async () => {
    try {
      const token = await getToken();
      const data = await getJob(jobId, token);
      setJob(data);
      return data.status === "done" || data.status === "error";
    } catch (e) {
      // Tolerate transient network hiccups until the timeout elapses.
      if (Date.now() - startedAt.current > POLL_TIMEOUT_MS) {
        setFatal(
          e instanceof ApiError
            ? e.message
            : "Lost connection to the backend.",
        );
        return true;
      }
      return false;
    }
  }, [jobId, getToken]);

  useEffect(() => {
    let active = true;
    startedAt.current = Date.now();

    (async () => {
      if (await poll()) return;
      const timer = setInterval(async () => {
        if (!active) return;
        if (Date.now() - startedAt.current > POLL_TIMEOUT_MS) {
          setFatal("Timed out waiting for processing to finish.");
          clearInterval(timer);
          return;
        }
        const done = await poll();
        if (done) clearInterval(timer);
      }, POLL_MS);

      return () => clearInterval(timer);
    })();

    return () => {
      active = false;
    };
  }, [poll]);

  if (fatal) {
    return <ErrorState title="Connection problem" message={fatal} />;
  }

  if (!job || job.status === "queued" || job.status === "processing") {
    return <ProcessingState status={job?.status ?? "queued"} />;
  }

  if (job.status === "error") {
    return (
      <ErrorState
        title="Could not process this drawing"
        message={job.error?.message ?? "Unknown error."}
        code={job.error?.code}
      />
    );
  }

  const mto = job.mto!;

  return (
    <div className="space-y-6">
      {/* Header / actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold text-slate-900">
            Material Take-Off
          </h1>
          {mto.provider === "mock" && <MockBadge />}
        </div>
        <div className="flex items-center gap-2">
          <a
            href={csvUrl(jobId)}
            className="inline-flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-medium text-white hover:bg-brand-dark"
          >
            ↓ Export CSV
          </a>
          <Link
            href="/"
            className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            New upload
          </Link>
        </div>
      </div>

      <WarningsBanner warnings={mto.warnings} />

      <SummaryCards summary={mto.summary} />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-1">
          <DrawingPreview jobId={jobId} />
          <MetaPanel meta={mto.drawing_meta} />
        </div>
        <div className="lg:col-span-2">
          <h2 className="mb-2 text-sm font-semibold text-slate-900">
            Components ({mto.items.length})
          </h2>
          <MtoTable items={mto.items} />
        </div>
      </div>
    </div>
  );
}
