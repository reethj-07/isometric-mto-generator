// TypeScript mirror of the backend Pydantic MTO schema (app/models/mto.py).
// Kept in one place so the whole UI is strongly typed against the API contract.

export type Category =
  | "PIPE"
  | "FITTING"
  | "FLANGE"
  | "VALVE"
  | "GASKET"
  | "BOLT"
  | "SUPPORT"
  | "INSTRUMENT";

export type Unit = "M" | "EA" | "SET";

export interface MTOItem {
  item_no: number;
  category: Category;
  description: string;
  size_nps: string;
  schedule_rating: string;
  material_spec: string;
  end_type: string;
  quantity: number;
  unit: Unit;
  length_m: number | null;
  confidence: number;
  remarks: string;
}

export interface DrawingMeta {
  drawing_no: string;
  revision: string;
  line_number: string;
  nps: string;
  material_class: string;
  service: string;
}

export interface MTOSummary {
  total_pipe_length_m: number;
  fittings: number;
  flanges: number;
  valves: number;
  gaskets: number;
  bolt_sets: number;
  supports: number;
  instruments: number;
  field_welds: number;
  shop_welds: number;
}

export interface MTO {
  drawing_meta: DrawingMeta;
  items: MTOItem[];
  summary: MTOSummary;
  provider: string; // "gemini" | "mock"
  warnings: string[];
}

export type JobStatus = "queued" | "processing" | "done" | "error";

export interface JobError {
  code: string;
  message: string;
}

export interface JobCreated {
  job_id: string;
  status: JobStatus;
}

export interface JobStatusResponse {
  job_id: string;
  status: JobStatus;
  mto: MTO | null;
  error: JobError | null;
}

export interface HealthResponse {
  status: string;
  provider: string;
  model: string | null;
  mock_mode: boolean;
  max_upload_mb: number;
}
