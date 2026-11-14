.PHONY: backend frontend setup-db seed test lint

backend:
	cd backend && uv run uvicorn app.server.main:app --reload --port 8010

frontend:
	cd frontend && npm run dev

setup-db:
	cd backend && uv run python -m scripts.setup_db

seed:
	cd backend && uv run python -m scripts.seed

test:
	cd backend && LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false PYTHONPATH=. uv run python -m unittest discover -s app/agent/tests -v
	cd backend && LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false PYTHONPATH=. uv run python -m unittest discover -s tests -v
	cd frontend && node scripts/verify-fixture-overrides.mjs

lint:
	cd frontend && npm run lint && npx tsc --noEmit
