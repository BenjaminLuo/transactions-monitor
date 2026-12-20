# AuditFlow AI (Transactions Monitor)

An auditable banking payment exception agent for Canadian payment rails (`wire`, `cheque`, `interac`, `eft`, `pad`, `bill_payment`). A LangGraph agent screens transactions against versioned compliance policies, explains its reasoning with citations, enforces role-based approval gates, and learns scoped judgment adjustments from reviewers, backed by MongoDB Atlas Vector Search and a SHA-256 hash-chained audit log.

Built for the Agents in Context Toronto MongoDB Hackathon (Fall 2026, Track 1: Agents You Can Audit).

![AuditFlow AI System Architecture](docs/architecture.png)

## Reviewer Console

| Transaction Evaluation & Policy Checks | Hash-Chained Audit Trail |
| :---: | :---: |
| ![Transaction Evaluation](docs/media/01-txn-detail.png) | ![Audit Trail](docs/media/02-audit-trail.png) |

## What It Does

- **Deterministic hard checks + isolated LLM judgment:** Statutory rules (sanctions screening, duplicate detection, 24-hour structuring, FINTRAC Travel Rule fields, CAD 10,000 EFTR thresholds, cheque dates, hold periods, Interac limits) execute as deterministic Python functions. Only judgment criteria (such as customer profile consistency or payment purpose) go to the LLM via structured Pydantic outputs, and the final `pass` / `no_pass` recommendation is computed in Python.
- **Role- and limit-based policy gate:** Every approval, rejection, and check override passes through `check_gate` before writing to MongoDB. Role limits (for example, analyst CAD 50,000 cap vs. supervisor unlimited) are enforced server-side, and blocked attempts are recorded as `decision.denied` audit events.
- **Governed memory with Atlas Vector Search:** Reviewer overrides on judgment criteria generate scoped `adjustment` and `precedent` memories embedded with `voyage-4` (`autoEmbed`) and retrieved during later evaluations and Q&A. Hard-check overrides cannot create adjustment rules.
- **Tamper-evident audit log:** Every post-seed write runs through `write_with_audit` inside a multi-document ACID MongoDB transaction, computing `sha256(prev_hash + canonical_json(event))` and verifiable end-to-end via `GET /audit/verify`.
- **Untrusted input isolation:** Transaction memos and counterparties are excluded from vector queries and wrapped in `<untrusted_transaction_data>` tags to block prompt injection.

## Tech Stack

- **Frontend:** Next.js 16 (App Router, TypeScript), TanStack Query, Tailwind CSS
- **Backend & Agent:** Python 3.11+, FastAPI, LangGraph, LangChain, Pydantic, `uv`
- **Database & Retrieval:** MongoDB Atlas (ACID transactions, `$jsonSchema` validation, Atlas Vector Search with `voyage-4`)
- **Models & Observability:** Gemini 2.5 Flash (configurable), optional ElevenLabs STT, LangSmith, Logfire

## Getting Started

### Option 1: Offline Fixture Mode (No MongoDB or API Key Required)

Preview the full reviewer console, queue, overrides, and audit trail locally against in-memory fixtures:

```bash
git clone https://github.com/BenjaminLuo/transactions-monitor.git
cd transactions-monitor/frontend
npm install
NEXT_PUBLIC_API_SOURCE=fixture npm run dev
```

Open `http://localhost:3000`.

### Option 2: Full Stack (FastAPI + MongoDB Atlas + Next.js)

```bash
cp .env.example .env   # add MONGODB_CONNECTION_STRING, DB_NAME, and GOOGLE_API_KEY (or OPENAI_API_KEY)
```

Start the backend:

```bash
cd backend
uv sync
uv run python -m scripts.ping_db
uv run python -m scripts.setup_db
uv run python -m scripts.seed
uv run uvicorn app.server.main:app --reload --port 8010
```

Start the frontend:

```bash
cd frontend
npm install
npm run dev   # http://localhost:3000 (proxies /api/* to :8010)
```

### Tests (Offline)

```bash
make test   # runs 62 backend unit tests (mocked DB/LLM) + frontend fixture checks
make lint
```

<details>
<summary>HTTP API Overview & Architectural Invariants</summary>

All routes except `GET /health` expect an `X-Principal-Id` header (`ana`, `sam`, or `aud` in seeded data).

| Method & Path | Purpose |
| :--- | :--- |
| `GET /health` | Database connectivity and active `DB_NAME` check |
| `GET /principals` | List seeded principals for role switching |
| `GET /transactions` | Reviewer queue joined with customer and latest evaluation |
| `POST /transactions/simulate` | Ingest and evaluate rows from the consolidated CSV |
| `POST /transactions/{txn_id}/evaluate` | Evaluate or refresh a single transaction |
| `GET /evaluations/{eval_id}` | Fetch evaluation, transaction, customer, and decision details |
| `POST /evaluations/{eval_id}/checks/{criterion_id}/override` | Gate-checked human override (or revert) |
| `POST /evaluations/{eval_id}/ask` | Transaction-scoped reviewer Q&A |
| `POST /evaluations/{eval_id}/decide` | Gate-checked `approved` / `rejected` decision + memory learning |
| `POST /chat` | General policy and memory Q&A |
| `POST /speech/transcribe` | Optional ElevenLabs speech-to-text transcription |
| `GET /audit` & `GET /audit/verify` | Retrieve audit events and verify SHA-256 hash chain continuity |

For full schemas, contracts, and compliance design rationale, see [`docs/contracts.md`](docs/contracts.md), [`transaction-validation-design.md`](transaction-validation-design.md), and [`docs/submission.md`](docs/submission.md).

</details>

## Project Structure

```text
.
├── backend/         # FastAPI routes, LangGraph evaluate/review graphs, Atlas DB & 62 unit tests
├── frontend/        # Next.js 16 reviewer console and offline fixture engine
├── data/            # Consolidated CSV scenarios, FINTRAC & Canadian banking policy corpus
├── docs/            # Architecture diagram, UI screenshots, API contracts, design plans
├── scripts/         # FINTRAC policy crawler, update checker, and vector seeding tools
└── Makefile         # Convenience commands for setup, dev servers, lint, and tests
```
