# AuditFlow AI — Policy-Governed Banking Payment Exception Agent

> **Agents in Context Toronto: A MongoDB Hackathon** (November 14, 2026)  
> **Track 1 — Agents You Can Audit:** *Build an agent using MongoDB Atlas as the identity, policy, memory, and audit layer, where every action is tied to an identity, checked against policy before it runs, and recorded so a reviewer can reconstruct it afterward.*

**AuditFlow AI** is an auditable transaction validation and payment exception review system for Canadian banking workflows (`wire`, `cheque`, `interac`, `eft`, `pad`, and `bill_payment`). A LangGraph agent pre-screens incoming transactions against versioned policies, explains its reasoning with citations in Q&A, respects role- and amount-based policy gates, and learns scoped judgment adjustments from human reviewers—while **MongoDB Atlas** enforces identity attribution, policy storage, vector-indexed memory, and a cryptographic hash-chained audit trail.

![AuditFlow AI System Architecture](docs/architecture.png)

---

## Core Capabilities

- **Deterministic Hard Checks + LLM Judgment Separation (`backend/app/agent/checks.py`, `graphs/evaluate.py`):**
  - Statutory and rule-based controls—Canadian sanctions screening (`sanctions_screen`), account standing (`account_ok`), duplicate clearing detection (`duplicate`), 24-hour structuring (`structuring_24h`), FINTRAC Travel Rule fields (`travel_rule_fields`), CAD 10,000 EFTR reporting flag (`eft_report_threshold`), cheque date validity (`cheque_date_valid`), statutory hold period (`hold_period_applied`), ministerial directives (`ministerial_directives_screen`), Interac limits & velocity, currency eligibility, amount mismatch, and compliance flags—run strictly as deterministic Python handlers in `CHECKS`.
  - Only `judgment` criteria (such as `C-04` customer profile consistency or `W-03` payment purpose) are evaluated by the LLM via structured outputs (`RecommendOutput`), and the final recommendation (`pass` / `no_pass`) is computed in Python.
- **Human-in-the-Loop Policy Gate (`backend/app/db/gate.py`):**
  - Every reviewer decision (`approved` / `rejected`) and check override (`override_check`) must pass `check_gate` before any database mutation is committed.
  - Enforces role authorization (`analyst`, `supervisor`, `auditor`) and per-role approval limits (e.g., Ana `analyst` CAD 50,000 limit vs. Sam `supervisor` unlimited), and logs blocked attempts as `decision.denied` audit events.
- **Governed Memory & Continuous Learning (`backend/app/agent/memory.py`, `graphs/review.py`):**
  - Reviewer overrides on `judgment` criteria and decision comments generate scoped `adjustment` memories alongside templated `precedent` memories, each attributed to the authoring reviewer (`author_id`, `source_txn_id`, `source_decision_id`).
  - Hard-check overrides cannot create `adjustment` rules—only `judgment` criteria can be adjusted.
  - Uses MongoDB Atlas Vector Search (`memory_text_idx`) with automated `voyage-4` embeddings (`autoEmbed`) and pre-filters (`txn_type`, `kind`, `active`, `scope.criterion_id`) for precedent retrieval during evaluation and Q&A.
- **Tamper-Evident SHA-256 Hash-Chained Audit Log (`backend/app/db/audit.py`):**
  - Every state mutation after seeding executes through `write_with_audit` inside a multi-document ACID MongoDB transaction serialized on `chain_head`, computing `sha256(prev_hash + canonical_json(event))`.
  - Protected by a strict `$jsonSchema` validator on `audit_log` and verifiable end-to-end via `GET /audit/verify` (`verify_chain()`).
- **CSV Simulation & Voice-Enabled Reviewer Workspace (`backend/app/agent/simulator.py`, `frontend/`):**
  - Streams and normalizes transactions from [`data/AuditFlow_All_Transactions_Consolidated.csv`](data/AuditFlow_All_Transactions_Consolidated.csv) (`POST /transactions/simulate`), stripping ground-truth test columns before evaluation.
  - Next.js 16 reviewer console supporting queue filtering, check reference drawers, inline overrides/reverts with mandatory reasons, transaction-scoped Q&A, general policy chat, optional ElevenLabs speech-to-text (`POST /speech/transcribe`), and live audit chain verification.

---

## Architectural Invariants

1. **All writes go through `write_with_audit`:** No direct `insert_one` / `update_one` calls in FastAPI routes or LangGraph nodes after seeding.
2. **`audit_log` is append-only:** Application code never updates or deletes audit records.
3. **Hard checks are deterministic Python:** The LLM never decides a `hard` criterion and never computes the overall recommendation.
4. **Memory cannot alter hard checks:** Learned `adjustment` documents may only target `judgment` criteria.
5. **The LLM has no database tools:** Nodes validate Pydantic structured outputs (`RecommendOutput`, `AnswerOutput`, `OverrideGuidance`, `LearnOutput`) before writing.
6. **Policy gate runs before decisions/overrides:** Denials are recorded as `decision.denied` audit events without mutating evaluation or transaction state.
7. **Every audit event carries attribution:** Human events identify the reviewer; agent events carry `on_behalf_of`.
8. **Untrusted data isolation:** Transaction `memo` and `counterparty` fields are excluded from vector queries and wrapped in `<untrusted_transaction_data>` tags in prompts.

---

## Repository Structure

```text
.
├── AGENTS.md                        # Engineering rules, invariants, lane ownership, and commands
├── Makefile                         # Convenience targets for backend, frontend, setup, seed, tests
├── README.md                        # Project overview and setup guide
├── SUBMISSION.md                    # Hackathon demo script and submission summary
├── transaction-validation-design.md # Regulatory background, checklists, and workflow design
├── .env.example                     # Environment variable template
├── backend/
│   ├── pyproject.toml               # uv / Python 3.11+ dependencies & pytest config
│   ├── langgraph.json               # LangGraph Studio entrypoints
│   ├── app/
│   │   ├── config.py                # Root .env settings loader
│   │   ├── db/                      # MongoDB Atlas layer (client, audit, gate, cached policies)
│   │   ├── agent/                   # LangGraph Evaluate/Review subgraphs, checks, memory, simulator
│   │   │   ├── graphs/              # evaluate.py, review.py, _deps.py
│   │   │   └── tests/               # 42 isolated unit tests (evaluation, review, audit, simulator)
│   │   └── server/                  # FastAPI routes, Pydantic schemas, references, observability
│   ├── scripts/                     # ping_db.py, setup_db.py, seed.py, ingest_csv.py
│   └── tests/                       # 20 policy & regulatory context unit tests
├── frontend/
│   ├── app/                         # Next.js 16 App Router pages, layout, semantic design tokens
│   ├── components/                  # Reviewer UI (audit-panel, chat-panel, review-dialogs, ui/)
│   ├── lib/                         # API client, TypeScript contracts, offline fixture engine
│   └── scripts/                     # verify-fixture-overrides.mjs offline verification suite
├── data/
│   ├── AuditFlow_All_Transactions_Consolidated.csv
│   ├── canadian_banking_regulations/ # Extracted Payments Canada, Bank Act, Interac, OSFI E-23 docs
│   ├── fintrac_policies/            # FINTRAC PCMLTFA policy markdown corpus & registry
│   ├── hackathon_policies.json      # Consolidated policy checklist definitions
│   ├── hackathon_policy.schema.json # JSON Schema for policy checklists
│   └── master_canadian_policy_catalog.json
├── docs/
│   ├── architecture.png             # System architecture diagram
│   ├── contracts.md                 # Source-of-truth schemas, enums, and HTTP/Python contracts
│   ├── submission.md                # Structured hackathon submission write-up
│   ├── fintrac_policy_update_checker.md
│   └── plan-*.md / agent-handoff.md # Lane specifications and integration notes
└── scripts/                         # FINTRAC policy crawler, update checker, & vector seeding tools
```

---

## Quick Start

### 1. Environment Setup

Copy `.env.example` to `.env` at the repository root and configure your MongoDB Atlas and model provider credentials:

```bash
cp .env.example .env
```

Required / supported variables:
- `MONGODB_CONNECTION_STRING` (or `MONGODB_URI`): MongoDB Atlas connection string (replica set required for multi-document ACID transactions).
- `DB_NAME`: Target database name (`txn_validation`).
- `GOOGLE_API_KEY` (or `OPENAI_API_KEY`): LLM API key matching `LLM_MODEL` (defaults to `google_genai:gemini-2.5-flash`).
- `QUEUE_LIMIT`: Maximum open transactions surfaced in the review queue (default `8`).
- Optional: `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LOGFIRE_WRITE_TOKEN`, `ELEVENLABS_API_KEY`, `ELEVENLABS_STT_MODEL_ID`.

### 2. Backend (`backend/`)

```bash
cd backend
uv sync
uv run python -m scripts.ping_db     # Verify Atlas connectivity
uv run python -m scripts.setup_db    # Create collections, indexes, audit_log validator & vector index
uv run python -m scripts.seed        # Reset & load demo principals, customers, txns, policies, memory
uv run uvicorn app.server.main:app --reload --port 8010
```

### 3. Frontend (`frontend/`)

```bash
cd frontend
npm install
npm run dev   # http://localhost:3000 (proxies /api/* -> http://localhost:8010/*)
```

#### Running in Offline Fixture Mode (No Backend / LLM Key Required)

You can exercise the full reviewer workflow locally against in-memory fixtures without MongoDB or an LLM API key:

```bash
cd frontend
NEXT_PUBLIC_API_SOURCE=fixture npm run dev
```

---

## Offline Verification & Tests

All backend unit tests and frontend static/fixture checks mock external LLM and database calls and run completely offline:

```bash
# Backend agent & integration unit tests (42 + 20 = 62 tests)
cd backend
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false PYTHONPATH=. uv run python -m unittest discover -s app/agent/tests -v
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false PYTHONPATH=. uv run python -m unittest discover -s tests -v

# Frontend lint, typecheck, and end-to-end fixture override verification
cd ../frontend
npm run lint
npx tsc --noEmit
node scripts/verify-fixture-overrides.mjs
```

Or run `make test` and `make lint` from the repository root.

---

## HTTP API Overview

All routes except `GET /health` expect an `X-Principal-Id` header (`ana`, `sam`, or `aud` in seeded data).

| Method & Path | Purpose |
| --- | --- |
| `GET /health` | Database connectivity and active `DB_NAME` check |
| `GET /principals` | List seeded principals for role switching |
| `GET /transactions` | Aggregated reviewer queue joined with customer and latest evaluation |
| `POST /transactions/evaluate-pending` | Pre-evaluate open queue transactions (with optional `refresh`) |
| `POST /transactions/simulate` | Ingest & evaluate rows from `AuditFlow_All_Transactions_Consolidated.csv` |
| `POST /transactions/{txn_id}/evaluate` | Evaluate (or refresh) a single transaction |
| `GET /evaluations/{eval_id}` | Fetch evaluation, transaction, customer, and decision details |
| `GET /evaluations/{eval_id}/checks/{criterion_id}/references` | Inspect policy rules, facts, adjustments, and precedents for a check |
| `POST /evaluations/{eval_id}/checks/{criterion_id}/override` | Gate-checked human override (or revert when `result` is `null`) |
| `POST /evaluations/{eval_id}/ask` | Transaction-scoped reviewer Q&A (plus reason-required chat overrides) |
| `POST /evaluations/{eval_id}/decide` | Gate-checked `approved` / `rejected` decision + memory learning |
| `POST /chat` | General policy & memory Q&A across active payment types |
| `POST /policies/evaluate` | Stateless deterministic policy evaluation against active MongoDB policies |
| `POST /speech/transcribe` | Optional ElevenLabs speech-to-text transcription for voice questions |
| `GET /audit` | Retrieve hash-chained `audit_log` events (optionally filtered by `txn_id`) |
| `GET /audit/verify` | Verify SHA-256 hash chain continuity across all `audit_log` events |

---

## Documentation Map

| File | Description |
| --- | --- |
| [`AGENTS.md`](AGENTS.md) | Architectural invariants, lane ownership, and developer conventions |
| [`docs/contracts.md`](docs/contracts.md) | Source-of-truth collection schemas, enums, HTTP contracts, and LLM outputs |
| [`transaction-validation-design.md`](transaction-validation-design.md) | End-to-end workflow design, checklists, and Canadian compliance rationale |
| [`SUBMISSION.md`](SUBMISSION.md) | 60-second demo script, shot list, and hackathon submission notes |
| [`docs/submission.md`](docs/submission.md) | Detailed MongoDB Atlas & LangChain architecture write-up |
| [`docs/fintrac_policy_update_checker.md`](docs/fintrac_policy_update_checker.md) | FINTRAC policy monitoring & Atlas Vector DB ingestion scripts |
| [`docs/plan-db.md`](docs/plan-db.md), [`docs/plan-agent.md`](docs/plan-agent.md), [`docs/plan-ui.md`](docs/plan-ui.md), [`docs/plan-scenarios.md`](docs/plan-scenarios.md) | Lane-specific design plans and demo test scenarios |
