# Isometric → MTO Generator

[![CI](https://github.com/reethj-07/isometric-mto-generator/actions/workflows/ci.yml/badge.svg)](https://github.com/reethj-07/isometric-mto-generator/actions/workflows/ci.yml)

Upload one piping **isometric drawing** (PDF / PNG / JPG) and get back a structured
**Material Take-Off (MTO)** — a quantified bill of materials — rendered as a table
with a **CSV export**. The extraction runs on a **Gemini vision pipeline** when a key
is present, and on a **clearly-labelled mock pipeline** when it is not, so the app is
fully runnable with **no API key and no network access**.

> Built for the Pathnovo Full-Stack AI Engineer assessment.
> Stack (mandatory): **Next.js** frontend + **FastAPI** backend.
> Author: **Reeth Jain**.

---

## Table of contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Quick start (Docker — one command)](#quick-start-docker--one-command)
- [Quick start (manual)](#quick-start-manual)
- [Environment variables](#environment-variables)
- [How the AI pipeline works](#how-the-ai-pipeline-works)
- [Domain modelling (MTO conventions)](#domain-modelling-mto-conventions)
- [API](#api)
- [Design decisions & trade-offs](#design-decisions--trade-offs)
- [Accuracy: what it gets right, where it fails, next steps](#accuracy-what-it-gets-right-where-it-fails-next-steps)
- [Evaluation framework (measured accuracy)](#evaluation-framework-measured-accuracy)
- [Auth (Clerk)](#auth-clerk)
- [Deploy (Render + Vercel + Neon + Clerk)](#deploy-render--vercel--neon--clerk)
- [Tests](#tests)
- [Assumptions & limitations](#assumptions--limitations)
- [Bonuses implemented](#bonuses-implemented)
- [Sample drawings & screenshots](#sample-drawings--screenshots)
- [Repository layout](#repository-layout)

---

## What it does

1. You upload a single isometric drawing.
2. The backend normalises it (PDF → image), sends it to a vision model with a strict
   JSON schema, then **deterministically post-processes** the result to enforce MTO
   conventions (pipe by length, everything else by count, gaskets/bolts derived per
   flanged joint, summary recomputed from the items).
3. The frontend polls for the job and shows: a preview of the drawing, summary cards,
   drawing metadata, the full component table with per-item confidence, and a CSV
   download.

Processing is **asynchronous** (upload returns a `job_id`; the UI polls status), which
keeps uploads non-blocking and models a real job queue.

---

## Architecture

```
                          ┌─────────────────────────────────────────────┐
   Browser (Next.js)      │                  FastAPI                     │
 ┌──────────────────┐     │                                             │
 │  Upload page     │ ──POST /api/upload──▶  validate ──▶ JobStore     │
 │  (drag & drop)   │     │                       │        (in-memory)  │
 │                  │     │                       ▼                     │
 │  Results page    │     │              ThreadPool worker              │
 │  - poll status   │◀─GET /api/mto/{id}──  ┌──────────────────────┐    │
 │  - table+summary │     │                │  P I P E L I N E      │    │
 │  - CSV / preview │     │                │  1 preprocess (PDF→img)│   │
 └──────────────────┘     │                │  2 extract (provider) ─┼──▶ Google AI
        ▲                 │                │  3 postprocess (derive)│   │  Studio
        │                 │                └──────────────────────┘    │  (Gemini)
        │                 │        provider = Gemini  ── or ──  Mock    │      │
   GET /api/mto/{id}/csv  │        (auto-selected; mock if no key,      │      ▼
   GET /api/mto/{id}/preview       or on any provider error)            │  structured
                          └─────────────────────────────────────────────┘  JSON (schema)
```

- **Frontend**: Next.js (App Router) + TypeScript + Tailwind. Strongly typed against the
  backend schema (`frontend/lib/types.ts`).
- **Backend**: FastAPI + Pydantic v2. Preprocess (PyMuPDF/Pillow) → pluggable extractor
  (Gemini or Mock) → deterministic post-processing → in-memory job store.
- **AI**: Google AI Studio (Gemini) with **structured output** (`response_schema`).

---

## Quick start (Docker — one command)

Requires Docker Desktop.

```bash
# from the repo root
docker compose up --build
```

- Frontend → http://localhost:3000
- Backend  → http://localhost:8000  (Swagger UI at http://localhost:8000/docs)

This runs in **mock mode** (no key needed). To enable **real** Gemini extraction, set a
key first — either export it or drop a `.env` next to `docker-compose.yml`:

```bash
# option A: environment
GEMINI_API_KEY=your_key docker compose up --build
# option B: .env file (root) with GEMINI_API_KEY=your_key
```

---

## Quick start (manual)

**Prerequisites:** Python **3.11+** and Node **20+**.

### 1) Backend (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt

# optional: copy the env template and add a key (skip to stay in mock mode)
cp ../.env.example .env

uvicorn app.main:app --reload --port 8000
```

Backend is now at http://localhost:8000 (docs at `/docs`).

### 2) Frontend (Next.js) — in a second terminal

```bash
cd frontend
npm install
# point the browser at the backend (default shown)
# Windows PowerShell:  $env:NEXT_PUBLIC_API_BASE_URL="http://localhost:8000"
# macOS/Linux:         export NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm run dev
```

Open http://localhost:3000 and upload a drawing (try `samples/`).

---

## Environment variables

All are optional — with none set, the app runs in mock mode. Template: [`.env.example`](.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | *(empty)* | Google AI Studio key. Empty ⇒ mock pipeline. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Vision model (free tier). |
| `MTO_PROVIDER` | `auto` | `auto` (Gemini if key present, else mock), `gemini` (force), `mock` (force). |
| `GEMINI_TIMEOUT_S` | `60` | Per-request timeout for the vision call; on timeout it degrades to mock. |
| `MAX_UPLOAD_MB` | `20` | Server-side upload size cap. |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed origins (add your Vercel URL in prod). |
| `DATABASE_URL` | *(local SQLite file)* | Async SQLAlchemy URL. Neon **pooled** (`-pooler`) URL in prod. |
| `DIRECT_URL` | *(falls back to `DATABASE_URL`)* | Neon **unpooled** URL — Alembic migrations only. |
| `CLERK_ISSUER_URL` | *(empty ⇒ auth off)* | Clerk issuer, e.g. `https://your-app.clerk.accounts.dev`. Set ⇒ JWT enforced. |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Backend URL used by the browser. |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | *(empty ⇒ no sign-in)* | Clerk publishable key (frontend). |
| `CLERK_SECRET_KEY` | *(empty)* | Clerk secret (frontend server). |

Get a free key at https://aistudio.google.com/apikey. **No key is committed anywhere.**
Full per-app templates: [`backend/.env.example`](backend/.env.example) and
[`frontend/.env.example`](frontend/.env.example).

> **Runs with zero setup.** Every external dependency degrades gracefully: no
> `GEMINI_API_KEY` ⇒ labelled mock; no `DATABASE_URL` ⇒ local SQLite; no Clerk keys
> ⇒ auth dev-bypass. Add each one to turn the corresponding feature on.

---

## How the AI pipeline works

`backend/app/services/pipeline.py` orchestrates four stages:

1. **Pre-process** (`preprocess.py`) — server-side validation of content-type and size
   (defence in depth), then rasterise PDFs to an image with PyMuPDF (first page) and
   normalise size. Colour is **kept**, because inspection isometrics encode meaning in
   coloured annotations. Produces one PNG (for the model) + a light JPEG (for the UI
   preview), so a PDF and an image upload behave identically downstream.

2. **Extract** (`extractor.py` + `prompt.py`) — a pluggable provider:
   - **GeminiExtractor** calls `gemini-2.5-flash` with `response_mime_type=application/json`
     and `response_schema = MTOExtraction` (a Pydantic model), `temperature=0`, so the
     model is **constrained** to emit schema-valid JSON. One **repair retry** is made if
     the first response fails to parse.
     "Thinking" is disabled and the model input is capped at ~1600 px, which keeps a
     real extraction on a dense drawing at ~15-25 s (vs 2+ min with defaults); a
     per-request timeout (`GEMINI_TIMEOUT_S`) degrades to mock rather than hanging.
   - **MockExtractor** returns a hand-authored, realistic sample (no network, no key).
   - The extraction schema is deliberately **narrow** — it asks only for what a model
     can *see* (components + a few counts). Gaskets, bolts and summary totals are **not**
     requested; they are derived, which keeps the model contract small and accurate.

3. **Post-process** (`postprocess.py`) — where domain correctness is *enforced*, not hoped
   for: normalise units (pipe → metres, counts → EA), **derive** one gasket + one stud-bolt
   set per flanged joint (any model-emitted gaskets/bolts are dropped first to avoid double
   counting), renumber items in a stable category order, and **recompute the summary from
   the final item list** so totals can never disagree with the table.

4. **Serve** — the validated `MTO` is stored on the job and returned via the API.

**Graceful degradation:** the pipeline never fails because of the provider. If Gemini errors
(bad key, timeout, malformed output after the retry), it falls back to the labelled mock with
a warning. Genuinely bad input (corrupt/unreadable file) becomes a structured job error.

**The extraction prompt** (`backend/app/services/prompt.py`) is a deliverable in its own
right: it embeds the domain primer (what an isometric is, how to quantify each component
family, the MTO conventions) and demands calibrated confidence with an explicit
"never fabricate" instruction.

---

## Domain modelling (MTO conventions)

Encoded in `backend/app/models/mto.py` and enforced in post-processing:

- **PIPE** is the only family measured by **length** (`length_m`, unit `M`, quantity 1, one
  row per size). Everything else is **counted**.
- **FITTING / FLANGE / VALVE / SUPPORT / INSTRUMENT** — counted (`EA`).
- **GASKET** and **BOLT** are **derived**: one gasket + one stud-bolt **set** per flanged
  joint (`flanged_joint_count`), because joint consumables are rarely drawn.
- **Welds** are counted as `field_welds` / `shop_welds` in the summary (not line items).
- Descriptions cite the relevant ASME standard where obvious (B16.9 fittings, B16.5 flanges,
  B16.20 gaskets, A106/A234/A105 materials).

`MTOItem` columns match the brief's Section 2.2 exactly, plus a `confidence` field and
`provider` / `warnings` for honesty.

---

## API

Interactive Swagger UI at `/docs`.

Endpoints marked 🔒 require a valid Clerk token **when auth is enabled** (`CLERK_ISSUER_URL`
set); otherwise they run in dev-bypass. CSV/preview stay open by design so `<img>`/download
links work.

| Method & path | Purpose |
|---|---|
| 🔒 `POST /api/upload` | Accepts the file, validates it, creates a job, returns `{ job_id, status }` (202). |
| 🔒 `GET /api/mto/{job_id}` | Job status + the MTO when `done`, or a structured error when `error`. |
| 🔒 `GET /api/runs` | The current user's recent runs (history). |
| `GET /api/mto/{job_id}/csv` | MTO as a downloadable CSV (once done). |
| `GET /api/mto/{job_id}/preview` | JPEG preview of the normalised drawing. |
| `GET /api/health` | Liveness + which mode is active (`mock_mode`, `provider`, `model`). |

---

## Design decisions & trade-offs

- **Async job model over a single synchronous `/extract`.** Uploads return immediately with a
  `job_id`; a `ThreadPoolExecutor` runs the blocking pipeline (PDF raster + a synchronous
  Gemini call) off the event loop; the UI polls. This keeps the server responsive, lets
  several uploads run concurrently, and models a real queue. Cost: a little more state and a
  polling loop vs. a one-shot request. For a single-image tool the sync design is simpler,
  but the async design is the more senior, scalable choice and earns the job-queue bonus.
- **Next.js App Router** (not Pages Router): it is the current default, has first-class
  layouts/streaming, and keeps the upload/results flow as clean client components with a
  shared typed API client.
- **Narrow LLM schema + deterministic derivations.** Asking the model only for what it can see,
  then deriving consumables and recomputing totals in code, is far more reliable than trusting
  the LLM to do bookkeeping arithmetic.
- **Persistence on Postgres (Neon) via async SQLAlchemy** behind a small repository
  interface. Durable job state (id, owner, status, timestamps, filename, result MTO)
  survives restarts and powers a per-user run history; only the transient upload
  bytes + preview image stay in memory (too heavy to persist, not needed for a
  past-run lookup). Local dev/tests use SQLite via the same code path — Neon is
  never touched offline.
- **Auth via Clerk (optional).** Protected endpoints verify a Clerk JWT against the
  cached JWKS; a blank issuer disables enforcement so the app still runs with no
  setup. See the [Auth](#auth-clerk) note below.

---

## Accuracy: what it gets right, where it fails, next steps

**Honest assessment — extraction is approximate, by design of the problem.**

**Gets right (esp. clean CAD-style isometrics, like `samples/sample_clean_isometric.png`):**
- Reads a legible line number / title block and a printed BOM table.
- Identifies obvious components (elbows at direction changes, tees at branches, flanged
  valves, flange pairs) and their sizes.
- Applies MTO conventions correctly and produces a consistent, exportable table.

**Where it fails (esp. the provided `samples/provided_marked_isometric.pdf`):**
- That drawing is a **hand-drawn field inspection isometric** on grid paper (a thickness/NDT
  survey) — rotated handwriting, coloured measurement/weld annotations, faint scan, and **no
  machine-readable BOM table**. Component identity must be inferred from geometry + messy
  notes. A general vision model will produce a *plausible but not exact* MTO here, and lengths
  are especially unreliable when dimensions are handwritten and partly illegible.
- Dense/overlapping runs, rotated text, multi-sheet PDFs (only the first page is processed).
- **Dimension units are ambiguous.** Callouts may be mm, cm, inches or feet. On the CC-BY-SA
  power-plant sample the model first read mm dimensions as metres (a ~56,000 m total). The prompt now
  instructs mm→metres conversion, and post-processing **flags** any implausibly large total in the
  warnings rather than silently trusting it — but robust unit inference is a genuine next-step problem.

**Next steps with more time:**
- Reconcile a detected symbol set against the drawing's own BOM table when one exists (OCR the
  table with PaddleOCR/Tesseract and cross-check).
- A fine-tuned symbol detector (YOLO-class) for valves/fittings + a line tracer for lengths,
  fused with the LLM's reading.
- Image **tiling** for large/dense sheets, then merge per-tile extractions.
- A **human-in-the-loop** correction UI (edit rows, re-total live) — realistic for engineering
  workflows where a checker signs off the MTO.
- Bounding-box overlay of detected components on the preview for explainability.

---

## Evaluation framework (measured accuracy)

The narrative above is complemented by a **real, reusable evaluation harness** under
[`backend/eval/`](backend/eval/) — not a one-off script. It scores the pipeline's
output against hand-labelled ground truth and reports:

- **Detection** — precision / recall / F1, **micro** and **macro**, plus a
  **per-component-type** breakdown (elbow, flange, gasket, bolt, pipe, …).
- **Field accuracy** on matched items — size/NPS, class/rating, schedule, unit.
- **Quantity error** — MAE / MAPE and % within tolerance (length for pipe, count otherwise).
- **Summary correctness** — each recomputed total vs ground truth (exact + within-tol).
- **Slice analysis** by `source_type` (cad / hand_drawn / scanned).
- **Ablation** — RAW LLM output vs AFTER the deterministic ASME post-processing, which
  quantifies the core thesis (derivation + recomputation).

Matching is an assignment problem: a type + size-gated similarity, assigned greedily,
classifying each row as a true/false positive or false negative. The matching and
metric functions are unit-tested against hand-computed inputs
([`tests/test_eval.py`](backend/tests/test_eval.py)), so the eval logic itself is trustworthy.

**Two modes** (see [`backend/eval/README.md`](backend/eval/README.md)):

```bash
cd backend
# MOCK — deterministic, offline, no key. What CI runs; baseline.json is built from it.
python -m eval.run_eval --mode mock        # -> eval/results/latest.json + report.md
python -m eval.gate                         # fails on F1 regression vs baseline.json

# REAL — against Gemini (needs GEMINI_API_KEY); produces the numbers below.
export GEMINI_API_KEY=...                    # PowerShell: $env:GEMINI_API_KEY="..."
python -m eval.run_eval --mode real --include-unlabeled
```

**Ground truth** lives in [`backend/eval/dataset/`](backend/eval/dataset/) (one
`<name>.gt.json` per drawing + a `manifest.json` with `source_type` tags + a labelling
`README` and template). The provided drawing is fully labelled; the other three are
partial seeds flagged `labeled: false` until hand-labelled. Every run prints `N` and a
small-sample honesty note.

### Real-mode results

> Generated by `python -m eval.run_eval --mode real --include-unlabeled` with `gemini-2.5-flash`.
> N=4 (1 fully-labelled + 3 partial seeds included with `--include-unlabeled`). Treat all
> figures as indicative — only `provided_marked_isometric` has a complete hand-verified ground
> truth; the other three are partial seeds still awaiting full labelling.

**Aggregate detection (post-processed output) — N=4, Gemini 2.5 Flash**

| Scope | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Micro (all items) | 11 | 35 | 9 | 23.9% | 55.0% | **33.3%** |

**Macro-F1 (mean over component types): 20.2%**

Per component type:

| Type | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| PIPE | 3 | 7 | 1 | 30.0% | 75.0% | 42.9% |
| FITTING | 4 | 13 | 3 | 23.5% | 57.1% | 33.3% |
| FLANGE | 1 | 4 | 1 | 20.0% | 50.0% | 28.6% |
| VALVE | 1 | 2 | 2 | 33.3% | 33.3% | 33.3% |
| GASKET | 1 | 3 | 0 | 25.0% | 100.0% | 40.0% |
| BOLT | 1 | 3 | 0 | 25.0% | 100.0% | 40.0% |
| SUPPORT | 0 | 2 | 1 | 0.0% | 0.0% | 0.0% |
| INSTRUMENT | 0 | 1 | 1 | 0.0% | 0.0% | 0.0% |

**Field accuracy (11 matched items):**

| Size/NPS | Class/Rating | Schedule | Unit |
|---|---|---|---|
| 90.9% | 81.8% | 36.4% | 100.0% |

**Quantity error:** MAE=6.03, MAPE=65.2%, Within-tol=18.2%

**Slice analysis:**

| Source type | N | F1 | Macro-F1 |
|---|---|---|---|
| hand_drawn | 1 | 71.4% | 71.4% |
| cad | 2 | 10.5% | 4.8% |
| scanned | 1 | 0.0% | 0.0% |

**Ablation — raw LLM vs post-processed:**

| Stage | TP | FP | FN | F1 | Summary exact |
|---|---|---|---|---|---|
| Raw LLM | 9 | 29 | 11 | 31.0% | 35.0% |
| Post-processed | 11 | 35 | 9 | **33.3%** | 20.0% |

Post-processing improves micro-F1 by +0.023.

**Per-sample breakdown:**

| Sample | Source | Provider | F1 | Summary exact |
|---|---|---|---|---|
| provided_marked_isometric | hand_drawn | gemini | **71.4%** | 20.0% |
| sample_clean_isometric | cad | gemini | 0.0% | 40.0% |
| sample_haer_piping_isometric | scanned | mock (fallback) | 0.0% | 0.0% |
| sample_powerplant_isometric | cad | gemini | 18.2% | 20.0% |

**Interpretation:** On the one fully-labelled hand-drawn isometric the pipeline achieves
**F1=71.4%** — it correctly identifies the major pipe runs, most fittings, flanges and
derived gasket/bolt rows. The lower aggregate numbers are driven by the three unlabelled
samples being included: their ground-truth files are partial seeds (the GT items list is
intentionally sparse/empty), so the matcher sees everything Gemini extracts as a false
positive. Label those three samples properly to get an honest aggregate figure. The
ablation confirms that deterministic post-processing adds +2.3 pp F1 on this dataset.

---

## Auth (Clerk)

Auth is **optional and off by default**. With `CLERK_ISSUER_URL` (backend) and
`NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` (frontend) unset, the app runs exactly as before
(no sign-in; backend in "dev-bypass" mode). Set them to turn it on:

- **Backend** verifies the Clerk session JWT on `POST /api/upload`,
  `GET /api/mto/{id}` and `GET /api/runs` against Clerk's JWKS (fetched/cached from
  `CLERK_ISSUER_URL`): signature + issuer + expiry, extracting the Clerk user id
  (`sub`) as the run owner. Missing/invalid tokens ⇒ `401`. CSV + preview stay open
  (unguessable job id) so `<img>`/download links work without a bearer header.
- **Frontend** wires `@clerk/nextjs` (ClerkProvider, middleware, sign-in/up pages,
  `UserButton`) and attaches `Authorization: Bearer <getToken()>` to API calls.
- Offline tests bypass real verification via a FastAPI dependency override — no
  network, no keys.

---

## Deploy (Render + Vercel + Neon + Clerk)

> ⚠️ **Not deployed yet.** These are the exact steps + committed config
> ([`render.yaml`](render.yaml), [`frontend/vercel.json`](frontend/vercel.json)); the
> author must run them. Nothing here claims a live URL.

1. **Neon (Postgres)** — create a project; copy the **pooled** (`-pooler`) URL into
   `DATABASE_URL` and the **unpooled** URL into `DIRECT_URL`.
2. **Clerk** — create an application; note the **Issuer URL**, **Publishable key**,
   **Secret key**. Add your Vercel domain to Clerk's allowed origins.
3. **Backend → Render** — New Blueprint from [`render.yaml`](render.yaml) (Docker web
   service, health check `/api/health`, `preDeployCommand: alembic upgrade head`). Set
   the dashboard secrets: `DATABASE_URL`, `DIRECT_URL`, `GEMINI_API_KEY` (optional),
   `CLERK_ISSUER_URL`, `CORS_ORIGINS` (= your Vercel URL).
4. **Frontend → Vercel** — import the repo, **Root Directory = `frontend`**. Env vars:
   `NEXT_PUBLIC_API_BASE_URL` (the Render URL), `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`,
   `CLERK_SECRET_KEY`.
5. Point `CORS_ORIGINS` (Render) at the Vercel URL and redeploy the backend.

---

## Tests

Backend tests (offline, forced mock provider) cover schema/derivation logic and the API:

```bash
cd backend
pip install -r requirements.txt   # includes pytest
pytest
```

What's covered (`backend/tests/`):
- **Derivation & schema** — gasket/bolt derivation from joints, summary recomputed from items,
  pipe→metres / counts→EA normalisation, model-emitted consumables dropped, sequential
  numbering, and upload validation (empty / oversized / unsupported / magic-byte sniffing).
- **Pipeline (mock)** — end-to-end run returns a consistent MTO and a JPEG preview; PDF input is
  rasterised.
- **Endpoints** — full happy path (upload → poll → CSV → preview) and error cases (unsupported
  type → 415, empty → 400, unknown job → 404, CSV before ready → 409).
- **Persistence** (SQLite, never Neon) — a job + its MTO survive a simulated restart, error
  state persists, a stored run is fetchable and listed for its owner only.
- **Auth** — dev-bypass, the `401` paths, valid-token subject extraction, and endpoint-level
  `401` when Clerk is enabled (JWKS verification mocked — no network).
- **Eval** — the matching + metric functions against hand-computed inputs.

---

## Assumptions & limitations

- **One drawing per upload**, **first page only** for multi-page PDFs (a warning is surfaced).
- **Persisted jobs**: job records + result MTOs live in Postgres (Neon in prod,
  SQLite locally), so a past run is fetchable after a restart. The transient upload
  bytes + drawing preview are in-memory only, so a preview is lost across a restart
  (re-upload to regenerate) — a deliberate trade-off vs storing images in the DB.
- **Mock is drawing-agnostic**: in mock mode the same realistic Loop-3 sample MTO is returned
  for any upload, and is clearly labelled "MOCK DATA" in the UI and in the warnings/CSV. It is
  *not* read from your file.
- Derived gasket/bolt sets assume a standard CL150 spiral-wound + A193 B7/A194 2H stud set;
  real specs come from the piping class.
- Free-tier Gemini limits apply (rate limits); the app degrades to mock on any provider error.
- `npm audit` reports 2 *moderate* advisories from a `postcss` version bundled **inside** Next.js
  itself; the only "fix" npm offers downgrades Next to v9 (a breaking change), so it is left as-is.
  The direct `postcss` dependency is current.

---

## Bonuses implemented

- ✅ **Evaluation framework** — matching + multi-level metrics + slice analysis + ablation +
  a CI regression gate (see [Evaluation](#evaluation-framework-measured-accuracy)).
- ✅ **Persistence on Neon Postgres** (async SQLAlchemy + Alembic) with per-user run history.
- ✅ **Auth via Clerk** (backend JWKS verification + frontend `@clerk/nextjs`), optional.
- ✅ **CI** (GitHub Actions: lint + type + tests on 3.11/3.12, frontend build, eval gate, docker).
- ✅ **Deploy config** — `render.yaml` + `vercel.json` + per-app `.env.example`.
- ✅ **Docker Compose** (one-command run, now with a local Postgres).
- ✅ **Per-item confidence** visualisation (bars in the table).
- ✅ **Weld counting** (field vs shop) in the summary.
- ✅ **Graceful mock fallback** + health endpoint exposing the active mode.
- ✅ **Backend test suite** and typed models front-to-back.

---

## Sample drawings & screenshots

`samples/` (licences & attribution in [`samples/SOURCES.md`](samples/SOURCES.md))
- `provided_marked_isometric.pdf` — the assessment's hand-drawn inspection isometric (hard case).
- `sample_clean_isometric.png` — a **self-made, public-domain** clean isometric.
- `sample_haer_piping_isometric.jpg` — a real scanned isometric, **public domain** (HAER / Library of
  Congress), sourced from Wikimedia Commons.
- `sample_powerplant_isometric.jpg` — a clean CAD isometric with a full BOM/weld list, **CC BY-SA 3.0**
  (Uhsambara), sourced from Wikimedia Commons.

The pipeline was tested live (Gemini) on all four. Representative real results: the HAER drawing →
copper tubing + needle/relief valves + pressure gauge; the power-plant CAD drawing → correct line
number `10LCA33BR001`, 16" NPS, class A3, and 26 field + 26 shop welds. See the accuracy notes below.

`screenshots/`
- `01_upload.png` — the upload page (mock-mode banner).
- `02_results.png` — a full MTO result in mock mode (summary cards, preview, metadata, table, CSV).
- `03_results_live.png` — a **real Gemini** extraction of the provided drawing (no mock badge;
  note Gemini's own honest caveat about the hand-drawn sheet in the notes banner).
- `04_results_live_powerplant.png` — a **real Gemini** extraction of the clean CAD power-plant
  isometric: correct metadata (line number, 16" NPS, class A3), realistic lengths, weld counts.

---

## Repository layout

```
isometric-mto-generator/
├─ README.md · docker-compose.yml · .env.example
├─ render.yaml             # backend deploy (Render, Docker web service)
├─ .github/workflows/ci.yml  # lint + type + tests + eval gate + docker
├─ backend/            # FastAPI + Pydantic + pipeline + eval + tests
│  ├─ app/
│  │  ├─ main.py           # app, CORS, routers, error handler, lifespan
│  │  ├─ config.py         # env-driven settings (AI, DB, Clerk, CORS)
│  │  ├─ auth.py           # Clerk JWT verification (JWKS) + dev-bypass
│  │  ├─ errors.py         # typed pipeline errors -> structured HTTP
│  │  ├─ models/           # mto.py (domain), jobs.py (lifecycle + history)
│  │  ├─ db/               # async SQLAlchemy engine, JobRow, repository
│  │  ├─ api/              # routes_upload / routes_mto / routes_health
│  │  ├─ services/         # preprocess, extractor, prompt, postprocess,
│  │  │                    # csv_export, upload_cache, runner, pipeline
│  │  └─ mock/mock_mto.py  # hand-authored sample extraction
│  ├─ eval/                # evaluation framework (dataset, matching, metrics,
│  │                       # ablation, run_eval, gate, results/baseline.json)
│  ├─ alembic/             # async migration env + initial jobs migration
│  ├─ tests/               # schema, pipeline, endpoints, persistence, auth, eval
│  ├─ requirements.txt · requirements-dev.txt · Dockerfile · pyproject.toml
├─ frontend/           # Next.js (App Router) + TS + Tailwind + Clerk
│  ├─ app/                 # layout, upload page, results/[jobId], sign-in, sign-up
│  ├─ components/          # dropzone, table, summary, ..., AuthProvider/AuthHeader
│  ├─ lib/                 # api.ts, types.ts, validation.ts, clerk.ts
│  ├─ middleware.ts · eslint.config.mjs · vercel.json
│  └─ package.json · next.config.mjs · Dockerfile
├─ samples/            # provided drawing + 3 public-domain/CC test isometrics
└─ screenshots/        # working-app screenshots
```
