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
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed origins. |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Backend URL used by the browser. |

Get a free key at https://aistudio.google.com/apikey. **No key is committed anywhere.**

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

| Method & path | Purpose |
|---|---|
| `POST /api/upload` | Accepts the file, validates it, creates a job, returns `{ job_id, status }` (202). |
| `GET /api/mto/{job_id}` | Job status + the MTO when `done`, or a structured error when `error`. |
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
- **In-memory job store** behind a small interface — no database needed for a single-session
  tool; swappable for SQLite/Redis without touching the routes.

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

---

## Assumptions & limitations

- **One drawing per upload**, **first page only** for multi-page PDFs (a warning is surfaced).
- **In-memory jobs**: results live for the server process lifetime (fine for a single-session
  assessment tool; not horizontally scalable as-is).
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

- ✅ **Docker Compose** (one-command run).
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
├─ README.md
├─ docker-compose.yml
├─ .env.example
├─ backend/            # FastAPI + Pydantic + pipeline + tests
│  ├─ app/
│  │  ├─ main.py           # app, CORS, routers, error handler, lifespan
│  │  ├─ config.py         # env-driven settings
│  │  ├─ errors.py         # typed pipeline errors -> structured HTTP
│  │  ├─ models/           # mto.py (domain), jobs.py (lifecycle)
│  │  ├─ api/              # routes_upload / routes_mto / routes_health
│  │  ├─ services/         # preprocess, extractor, prompt, postprocess,
│  │  │                    # csv_export, job_store, runner, pipeline
│  │  └─ mock/mock_mto.py  # hand-authored sample extraction
│  ├─ tests/               # schema, pipeline (mock), endpoints
│  ├─ requirements.txt · Dockerfile · pyproject.toml
├─ frontend/           # Next.js (App Router) + TS + Tailwind
│  ├─ app/                 # layout, upload page, results/[jobId]
│  ├─ components/          # dropzone, table, summary, meta, preview, ...
│  ├─ lib/                 # api.ts, types.ts, validation.ts
│  └─ package.json · next.config.mjs · Dockerfile
├─ samples/            # provided drawing + a clean self-made isometric
└─ screenshots/        # working-app screenshots
```
