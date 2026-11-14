# Policy & Validation Agent (`backend/app/agent/`)

Modular LangGraph policy evaluation and human-in-the-loop review engine for Canadian banking transactions (`wire`, `cheque`, `interac`, `eft`, `pad`, `bill_payment`), backed by MongoDB Atlas and deterministic Python compliance rules.

## 1. Service & Subgraph Entrypoints

The FastAPI server (`app.server.main`) calls the agent package through `app.agent` (`service.py`):

```python
from app.agent import (
    run_chat,
    run_evaluate,
    run_policy_evaluate,
    run_review,
    run_simulate,
)
```

Direct LangGraph subgraphs can also be imported from `app.agent.graphs`:

```python
from app.agent.graphs import (
    evaluate_graph,        # Compiled StateGraph[EvalState]
    review_graph,          # Compiled StateGraph[ReviewState]
    build_evaluate_graph,  # Factory for custom composition
    build_review_graph,    # Factory for custom composition
    EvalState,
    ReviewState,
)
```

### Direct Graph Invocation

```python
# 1) Evaluate a pending transaction
eval_out = await evaluate_graph.ainvoke({
    "txn_id": "TXN-0001",
    "principal_id": "ana",
})
evaluation = eval_out["evaluation"]

# 2) Ask a question about the evaluation
ask_out = await review_graph.ainvoke({
    "eval_id": evaluation["eval_id"],
    "principal_id": "ana",
    "input": {"kind": "question", "question": "Why did C-04 fail?"},
})

# 3) Submit a human decision (enforces policy gate + learns adjustments)
decide_out = await review_graph.ainvoke({
    "eval_id": evaluation["eval_id"],
    "principal_id": "ana",
    "input": {
        "kind": "decision",
        "verdict": "approved",
        "comments": "Payroll customers spike at month-end, that is normal.",
    },
})
```

---

## 2. Module Map

| File | Responsibility |
| --- | --- |
| `schemas.py` | LLM structured output schemas (`RecommendOutput`, `AnswerOutput`, `LearnOutput`, `OverrideGuidance`) |
| `service.py` | High-level entrypoints (`run_evaluate`, `run_review`, `run_chat`, `run_simulate`, `run_policy_evaluate`) |
| `llm.py` | Temperature-0 chat model factory (`get_llm`, `get_chat_model`, `get_structured_llm`) supporting Gemini & OpenAI + LangSmith |
| `prompts.py` | Prompt builders isolating untrusted `memo` / `counterparty` fields and prioritizing active adjustments |
| `checks.py` | Deterministic `hard` compliance check handlers (`CHECKS` registry) & `run_preliminary_screening` |
| `memory.py` | Atlas Vector Search (`search_memory`), structured query builder (`build_structured_query`), and `active_adjustments` |
| `ingest.py` | Normalizes CSV/stream payloads into canonical `customers` & `transactions` documents (`normalize_csv_row`) |
| `simulator.py` | Consolidated CSV simulation engine (`simulate_transactions`) for normal and signal-focused queue ingestion |
| `graphs/evaluate.py` | `load -> run_checks -> retrieve_context -> recommend -> save_evaluation` |
| `graphs/review.py` | `load_review -> (apply_override \| answer_question \| policy_gate -> record_denied \| record_decision -> learn_from_feedback -> store_precedent)` |
| `graphs/_deps.py` | Shared ID, UTC timestamp, actor, and DB-lane audit/gate helpers (`write_with_audit`, `check_gate`) |

---

## 3. Environment & Running Locally

Configure `.env` at the repository root (never commit `.env`):
- `MONGODB_CONNECTION_STRING` (or `MONGODB_URI`) and `DB_NAME=txn_validation`
- `GOOGLE_API_KEY` or `OPENAI_API_KEY` (and optional `LLM_MODEL`, default `google_genai:gemini-2.5-flash`)
- Optional LangSmith tracing: `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`

Run the FastAPI server from `backend/`:

```bash
uv run uvicorn app.server.main:app --reload --port 8010
```

Run the isolated unit tests from `backend/`:

```bash
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false PYTHONPATH=. uv run python -m unittest discover -s app/agent/tests -v
```

---

## 4. Architectural Invariants

1. **Deterministic Hard Checks:** `hard` criteria are evaluated strictly in Python (`checks.py`), and the overall `recommendation` is computed in Python (`save_evaluation`).
2. **Untrusted Data Isolation:** `memo` and `counterparty` fields are excluded from vector queries (`build_structured_query`) and wrapped in `<untrusted_transaction_data>` tags in prompts.
3. **Memory Scope Guard:** Adjustment learning is restricted in code to `judgment` criteria—never `hard` rules.
4. **Grounded Citations:** `save_evaluation` and `answer_question` strip any memory or criterion IDs not present in the retrieved context.
5. **Audit Trail & Gate:** All database mutations execute via `write_with_audit`, and check overrides/decisions enforce `check_gate` before writing.
