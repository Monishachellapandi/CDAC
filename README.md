# HPC-Based Intelligent AI Sales Agent with Queue-Aware RAG Processing

An AI sales agent platform for businesses. Each business creates its own agent from company
information (products, services, pricing, policies) and optional documents. The agent answers
customers 24/7 by **text or voice**, and places **scheduled outbound phone calls** in the
customer's time zone.

Document ingestion for the RAG knowledge base runs through a **queue-aware HPC scheduler**:
jobs are prioritised, their runtime and wait time are predicted with **scikit-learn**, and
large documents are split across **MPI** ranks, with **OpenMP** used inside each rank. Jobs can
also be submitted to **Slurm**.

> CDAC project. Based on the project document "HPC-Based Intelligent AI Sales Agent with Queue-Aware RAG Processing".

---

## Features

| Area | What it does |
|---|---|
| Agent creation | 4-step wizard: company profile → documents (optional) → outbound call schedule (optional) → review |
| Knowledge preparation | Upload → PyMuPDF text extraction → OpenMP text cleaning → sentence-aware chunking → Sentence-Transformers embeddings → FAISS index per agent |
| HPC execution | Backends: `local` (in-process, multi-threaded), `mpi` (`mpirun` + `mpi4py`, pages block-distributed across ranks) and `slurm` (`sbatch` + `srun`) |
| Queue-aware scheduling | Ranks jobs by priority, aging and shortest-job-first, checks free cores and concurrency slots, sizes each job's ranks × threads, and predicts each job's wait time |
| Workload prediction | `RandomForestRegressor` on (size, pages, ranks, threads, queue length), trained only on measured runtimes of real jobs and HPC Lab runs; retrained after every run |
| HPC Lab | Processes one real uploaded document twice (normal: 1 process × 1 thread, then HPC: MPI ranks × OpenMP threads) and compares time per stage, per-rank work, speed-up, efficiency and whether the vectors match |
| App tour | Guided walkthrough of every screen (opens on first visit, or with **App tour** in the top bar) |
| Customer chat | RAG retrieval → Gemini LLM → answer with cited sources (document and page) |
| Voice | Browser Web Speech API for STT and TTS. Voice mode gives spoken answers, with hands-free turn-taking and an optional transcript |
| Outbound calls | Twilio calls at the scheduled local time, with consent and calling-hours checks (09:00–21:00 local). AI phone conversation uses Twilio `<Gather input="speech">` |
| Inbound calls | Point a Twilio number at `/api/voice/inbound/{agent_id}` and the agent answers the phone |
| Customer link | `/widget/{agent_id}`: standalone chat/voice page to share with customers |
| Dashboard | Material Dashboard-style UI: KPIs, message trends, predicted vs actual runtime, backend usage, cores, integrations |

## Architecture

```mermaid
flowchart LR
  subgraph Frontend [React + MUI, Material Dashboard theme]
    UI[Dashboard / Agents / Chat & Voice / Jobs / Calls]
  end
  subgraph Backend [FastAPI]
    API[REST API]
    SCH[Queue-aware scheduler<br/>priority + aging + SJF]
    PRED[scikit-learn<br/>workload predictor]
    RAG[RAG: retrieve + Gemini]
    DISP[Call dispatcher]
    DB[(SQLite)]
    VS[(FAISS indexes)]
  end
  subgraph HPC
    LOCAL[local: threads + OpenMP]
    MPI[mpirun: N ranks × OpenMP threads]
    SLURM[Slurm sbatch/srun]
  end
  UI -->|/api| API
  API --> SCH --> PRED
  SCH --> LOCAL & MPI & SLURM --> VS
  API --> RAG --> VS
  RAG --> GEM[Gemini API]
  DISP --> TW[Twilio] -->|TwiML webhooks| API
  API --> DB
```

**Workflows (from the project document)**

- Knowledge preparation: Document Upload → Text Extraction → Chunking → Embedding Generation → Vector Database
- Customer interaction: Customer → Text/Voice Input → RAG Retrieval → LLM → Text/Voice Response
- Scheduled calling: Calling Schedule → Scheduler → Outbound Call → AI Voice Conversation

## Tech stack

| Component | Technology |
|---|---|
| Frontend | ReactJS (Vite), Material UI, Recharts |
| Backend | Python, FastAPI, SQLAlchemy (SQLite) |
| Document processing | PyMuPDF, Python |
| Embeddings | Sentence Transformers (`all-MiniLM-L6-v2`) |
| LLM | Google Gemini API |
| Vector database | FAISS |
| HPC | MPI (Open MPI + mpi4py), OpenMP (C kernel + torch/FAISS threads) |
| Job scheduling | Python asyncio scheduler, Slurm |
| Workload prediction | scikit-learn |
| Voice | Web Speech API (STT/TTS) in the browser; Twilio speech recognition and `<Say>` on phone calls |
| Outbound calls | Twilio Programmable Voice |

## Project structure

```
backend/
  app/
    main.py                 FastAPI app, startup (scheduler + call dispatcher), serves built frontend
    config.py               Settings loaded from backend/.env
    models.py / schemas.py  SQLAlchemy models / Pydantic schemas
    api/                    agents, documents, jobs (HPC), lab (HPC Lab), chat, calls, voice (Twilio webhooks), dashboard
    rag/                    extract (PyMuPDF), chunking, embeddings, vector_store (FAISS)
    hpc/                    pipeline, mpi_worker (mpi4py), openmp_clean (ctypes binding), resources, lab (normal vs HPC comparison)
    scheduler/              queue (queue-aware scheduler), predictor (scikit-learn)
    services/               llm (Gemini), agent_brain (RAG answer), telephony (Twilio), call_dispatcher
  hpc_native/textclean.c    OpenMP text-cleaning kernel (compiled automatically on first use)
  scripts/                  benchmark.py (serial vs MPI from the command line)
  tests/                    pytest suite
frontend/
  src/pages                 Dashboard, Agents, CreateAgent, AgentDetail, Chat, Widget, Jobs, HpcLab, Calls
  src/components            Layout (sidenav), Tour (guided app tour), ChatPanel (text + voice), panels, UI cards
  src/theme.js              Material Dashboard theme (gradients, colored shadows)
slurm/rag_job.sbatch.tmpl   Slurm batch template used by the slurm backend
```

## Getting started

### Prerequisites

- Python 3.10+
- Node.js 18+ and npm
- `gcc` with OpenMP support (for the OpenMP kernel; a pure-Python fallback is used without it)
- Open MPI, optional (for the `mpi` backend): `sudo apt install openmpi-bin libopenmpi-dev`
- Slurm, optional (for the `slurm` backend on a cluster)

### 1. Backend

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # optional: smaller CPU-only torch
pip install -r backend/requirements.txt

cd backend
cp .env.example .env        # then fill in GEMINI_API_KEY and the Twilio values
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

The embedding model (~90 MB) downloads on first use. Without internet access, a hashing-based embedder is used automatically.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev                 # http://localhost:5173 (proxies /api to :8000)
```

**Production build:** run `npm run build`. FastAPI then serves `frontend/dist` itself, so the whole app runs at http://localhost:8000.

### 3. Try it

Use your own company documents (product catalogues, price lists, policies). Any real public PDF
also works, e.g. the Raspberry Pi Compute Module 4 datasheet
(https://datasheets.raspberrypi.com/cm4/cm4-datasheet.pdf, 30 pages).

1. Open **Create Agent**, fill in the profile, upload the PDF and finish.
2. Watch the job in **HPC Job Queue**. Documents with 8 or more pages are split across MPI ranks when MPI is available.
3. Open **HPC Lab**, pick the document and press **Run** to compare normal and HPC processing.
4. Open **Chat & Voice** and ask a question about the document. Switch to **Voice** to talk to the agent (Chrome or Edge).
5. Share **Customer link** (`/widget/{id}`) with customers.

## Configuration (`backend/.env`)

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | – | Google AI Studio key. Without it, the agent replies with the best-matching passage |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Any `generateContent` model |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Sentence-Transformers model |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` / `TOP_K` | 800 / 120 / 4 | RAG parameters |
| `EXECUTION_BACKEND` | `auto` | `auto`, `local`, `mpi` or `slurm` |
| `MAX_CONCURRENT_JOBS` | 2 | Concurrency slots of the scheduler |
| `TOTAL_CORES` | CPU count | Cores the scheduler may allocate |
| Resource utilization | — | Jobs and HPC Lab show measured host CPU/RAM, backend process memory, and scheduler-allocated cores |
| `MPI_MAX_RANKS` | 4 | Upper bound on MPI ranks per job |
| `MPIRUN_PATH` / `MPIRUN_EXTRA_ARGS` | `mpirun` / – | MPI launcher and extra flags |
| `SLURM_PARTITION` | `compute` | Partition for `sbatch` |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` / `TWILIO_FROM_NUMBER` | – | Twilio credentials and caller ID (E.164) |
| `PUBLIC_BASE_URL` | – | Public HTTPS URL of the backend that Twilio can reach |
| `TWILIO_VALIDATE_SIGNATURE` | `true` | Verify `X-Twilio-Signature` on webhooks |
| `CALL_WINDOW_START_HOUR` / `CALL_WINDOW_END_HOUR` | 9 / 21 | Permitted calling hours in the customer's local time |

## Gemini setup

1. Create a key at https://aistudio.google.com/app/apikey.
2. Set `GEMINI_API_KEY=...` in `backend/.env` and restart the backend. The dashboard's **Integrations** card shows `Gemini (model)`.

## Twilio setup (outbound and inbound calls)

1. Create a Twilio account and buy or verify a voice-capable number. Trial accounts can only call verified numbers.
2. Expose the backend publicly, e.g. `ngrok http 8000`, and set `PUBLIC_BASE_URL=https://<id>.ngrok-free.app`.
3. Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` and `TWILIO_FROM_NUMBER` in `backend/.env`, then restart.
4. Schedule a call on an agent's **Outbound calls** tab, or press **Call now**.
5. Inbound (optional): in the Twilio console, set the number's *A call comes in* webhook to
   `POST {PUBLIC_BASE_URL}/api/voice/inbound/{agent_id}`.

Call flow: the dispatcher checks due schedules every `CALL_POLL_SECONDS`. It verifies consent and
the customer's local calling hours, then creates the call. Twilio fetches
`/api/voice/outbound/{id}`, gathers the customer's speech, and posts it to
`/api/voice/respond/{agent_id}`. The RAG answer is spoken back, and the conversation loops until
the customer says goodbye. Call status updates arrive at `/api/voice/status/{id}`.

> Compliance: calls are only placed with recorded consent and inside the configured local-time
> window. Check the regulations that apply to you (e.g. TRAI/DND in India, TCPA in the USA,
> Ofcom/PECR in the UK) before calling real customers.

## HPC design

### Queue-aware scheduler (`backend/app/scheduler/queue.py`)

- Every upload becomes a `Job` with the agent's priority (low, normal or high).
- **Score** = `100 × priority + seconds_waited / 10 − predicted_runtime_s`. Priority dominates,
  short jobs go first within a priority level, and aging stops large jobs from starving.
- A job starts only when a concurrency slot (`MAX_CONCURRENT_JOBS`) and free cores are available.
- **Allocation** (`hpc/resources.py`): documents with fewer than 8 pages run locally with all free
  cores as threads. Larger documents get `min(MPI_MAX_RANKS, free_cores, pages/4)` MPI ranks, and
  leftover cores become OpenMP threads per rank. If Slurm is installed, larger jobs go to `sbatch`.
- **Wait-time prediction**: the queue is simulated over the concurrency slots using predicted
  runtimes, and the result is shown as *predicted wait* next to the measured wait.

### Workload predictor (`backend/app/scheduler/predictor.py`)

A RandomForest regressor learns job runtime from document size, pages, ranks, threads and queue
length. It uses no synthetic data: it is trained only on measured runtimes of completed queue jobs
and HPC Lab runs, which are reloaded from the database at start-up. Until 3 runs exist it predicts
with the measured seconds-per-page rate (or 2 s + 0.4 s/page per rank before anything has run).
Its MAE appears on the Jobs page, the dashboard and the HPC Lab.

### HPC Lab (`backend/app/hpc/lab.py`, page **HPC Lab**)

Uploaded documents prepare the agent's retrieval knowledge base; they do not fine-tune the
language model. The pipeline extracts, cleans, chunks and embeds the document into vectors.
Embedding is the expensive step. The Lab runs the same document through the same code twice:

1. **Normal**: one process with one thread (`pipeline.run_local`), pages handled one after another.
2. **HPC**: `mpirun -n <ranks>` of `mpi_worker`, each rank handling a block of pages with
   `<threads>` OpenMP/torch threads; rank 0 gathers the vectors.

The page shows time per stage for both runs, each rank's pages, chunks and time, the speed-up
(normal processing ÷ HPC processing), parallel efficiency (speed-up ÷ cores), and how many chunks
and vectors are identical. Only chunks crossing the page boundary between two ranks can differ.
Lab runs reserve their cores in the scheduler so queue jobs don't distort the timings, and each run
adds two real samples to the workload predictor.

### MPI worker (`backend/app/hpc/mpi_worker.py`)

Rank 0 counts pages and broadcasts the count. Each rank extracts, cleans, chunks and embeds its
own block of pages. Rank 0 then gathers the chunks and vectors and writes them to the FAISS shard
for that document. The Jobs page shows per-rank page ranges and timings.

### OpenMP

- `hpc_native/textclean.c` normalises extracted pages in parallel with `#pragma omp parallel for`.
  It is compiled with `gcc -fopenmp` on first use and loaded via `ctypes`.
- The embedding (PyTorch) and FAISS steps use OpenMP intra-op threads, sized by the scheduler's
  thread allocation.

### Slurm

`slurm/rag_job.sbatch.tmpl` is rendered per job (`--ntasks` = ranks, `--cpus-per-task` = threads)
and submitted with `sbatch --parsable`. Its status is polled with `sacct`. Set
`EXECUTION_BACKEND=slurm` on a cluster login node where the backend and `data/` are on shared storage.

### Benchmark

```bash
cd backend
curl -LO https://datasheets.raspberrypi.com/cm5/cm5-datasheet.pdf
python scripts/benchmark.py cm5-datasheet.pdf --ranks 1 2 4
```

The benchmark prints wall time and processing time (excluding model load) for serial and MPI
runs, with the speed-up. HPC Lab results on a 2-vCPU VM (normal = 1 process × 1 thread,
HPC = 2 MPI ranks × 1 thread) with real Raspberry Pi documents:

| Document | Pages | Chunks | Normal processing s | HPC processing s | Speed-up | Normal wall s | HPC wall s |
|---|---|---|---|---|---|---|---|
| cm4-datasheet.pdf | 30 | 100 | 8.51 | 5.17 | 1.65× | 8.51 | 10.25 |
| cm5-datasheet.pdf | 38 | 152 | 11.94 | 7.96 | 1.50× | 11.94 | 13.73 |
| raspberry-pi-pico-python-sdk.pdf | 48 | 159 | 12.61 | 8.33 | 1.51× | 12.62 | 13.01 |

All chunks and vectors were identical in both modes. HPC wall time also includes ~4–5 s to start
`mpirun` and load the embedding model in every rank, while the normal run reuses the model already
loaded in the server. That fixed cost is why wall time only wins on larger documents or with more
cores.

 The speed-up grows with document size and the number of physical cores.

## API overview

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/api/agents` | List / create agents |
| GET/PUT/DELETE | `/api/agents/{id}` | Read / update / delete an agent |
| GET/POST | `/api/agents/{id}/documents` | List / upload documents (multipart `files`) |
| DELETE | `/api/agents/{id}/documents/{doc_id}` | Remove a document and its vectors |
| POST | `/api/agents/{id}/chat` | `{message, session_id, channel: text\|voice}` → reply + sources |
| GET | `/api/agents/{id}/messages` | Conversation history |
| GET | `/api/jobs`, `/api/jobs/{id}` | HPC jobs |
| POST | `/api/jobs/{id}/retry` | Retry a failed job |
| GET | `/api/scheduler` | Cores, queue, backends, policy, predictor info |
| GET/POST | `/api/agents/{id}/schedules` | Outbound call schedules |
| POST | `/api/schedules/{id}/call-now`, `/api/schedules/{id}/cancel` | Trigger / cancel a call |
| GET | `/api/calls` | All schedules |
| POST | `/api/voice/outbound/{id}`, `/api/voice/inbound/{agent_id}`, `/api/voice/respond/{agent_id}`, `/api/voice/status/{id}` | Twilio webhooks |
| GET | `/api/dashboard` | Dashboard metrics |

## Tests

```bash
cd backend
pytest -q                       # local backend
TEST_BACKEND=mpi pytest -q      # exercise the MPI path
```

## Troubleshooting

- **`mpirun` crashes with "Floating point exception" in `libhwloc`** (common on some VMs):
  start the backend with `HWLOC_COMPONENTS=-x86 uvicorn app.main:app --port 8000`.
- **Voice button does nothing**: the Web Speech API needs Chrome or Edge, and either `localhost` or HTTPS.
- **Twilio returns 403 on webhooks**: `PUBLIC_BASE_URL` must exactly match the URL Twilio calls.
- **Agent replies "Here is what I found…"**: `GEMINI_API_KEY` is not set or the Gemini call
  failed. Check the backend logs.

## References

1. Lewis et al., *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks* (2020): https://arxiv.org/abs/2005.11401
2. *A Machine Learning Approach for an HPC Use Case: The Jobs Queuing Time Prediction* (2023): https://doi.org/10.1016/j.future.2023.01.020
3. *Optimizing HPC Scheduling: A Hierarchical Reinforcement Learning Approach* (2025): https://doi.org/10.1007/s11227-025-07396-3

Related products: Salesforce Agentforce, Retell AI, NVIDIA NeMo Retriever, Slurm.
