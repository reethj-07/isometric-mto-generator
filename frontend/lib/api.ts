// Typed client for the FastAPI backend.
// All calls funnel through `request()` so error bodies ({code, message} or
// {detail:{code,message}}) are surfaced as a consistent ApiError.

import type {
  HealthResponse,
  JobCreated,
  JobStatusResponse,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  code: string;
  status: number;
  constructor(message: string, code: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

async function parseError(res: Response): Promise<ApiError> {
  let code = "http_error";
  let message = `Request failed (${res.status})`;
  try {
    const body = await res.json();
    const detail = body?.detail ?? body;
    if (detail?.message) message = detail.message;
    if (detail?.code) code = detail.code;
  } catch {
    // non-JSON error body; keep defaults
  }
  return new ApiError(message, code, res.status);
}

/** Build an Authorization header from a Clerk token (omitted when null). */
function authHeaders(token?: string | null): HeadersInit {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function uploadDrawing(
  file: File,
  token?: string | null,
): Promise<JobCreated> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/upload`, {
    method: "POST",
    body: form,
    headers: authHeaders(token),
  });
  if (!res.ok) throw await parseError(res);
  return res.json();
}

export async function getJob(
  jobId: string,
  token?: string | null,
): Promise<JobStatusResponse> {
  const res = await fetch(`${API_BASE}/api/mto/${jobId}`, {
    cache: "no-store",
    headers: authHeaders(token),
  });
  if (!res.ok) throw await parseError(res);
  return res.json();
}

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/api/health`, { cache: "no-store" });
  if (!res.ok) throw await parseError(res);
  return res.json();
}

export function csvUrl(jobId: string): string {
  return `${API_BASE}/api/mto/${jobId}/csv`;
}

export function previewUrl(jobId: string): string {
  return `${API_BASE}/api/mto/${jobId}/preview`;
}
