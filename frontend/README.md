# AuditFlow AI Frontend

Next.js 16 (App Router) reviewer workspace for **AuditFlow AI**, styled with Tailwind CSS 4 semantic design tokens and powered by TanStack Query.

## Features

- **Identity Switcher:** Sign in as seeded principals (`ana` Analyst with CAD 50,000 limit, `sam` Supervisor with unlimited authority, or `aud` read-only Auditor) via `X-Principal-Id`.
- **Reviewer Queue & Evaluation Inspector (`app/page.tsx`, `components/review-dialogs.tsx`):** Inspect transaction details, deterministic vs. judgment check results, citation/reference drawers, inline overrides/reverts with mandatory reasons, and policy-gated Approve / Reject actions.
- **Simulation Controls:** Stream consolidated banking transactions (`Simulate CSV`) or policy violations (`Force signal`) into the queue.
- **Reviewer Chat & Voice Input (`components/chat-panel.tsx`):** Ask transaction-scoped or general policy questions, trigger chat-based overrides (requiring explicit reasons), and optionally record audio transcribed via `/api/speech/transcribe`.
- **Audit Chain Timeline (`components/audit-panel.tsx`):** Inspect chronological `audit_log` events and run live SHA-256 hash-chain verification (`GET /audit/verify`).

## Running Locally

```bash
npm install
npm run dev   # http://localhost:3000 (rewrites /api/* -> http://localhost:8010/*)
```

To run completely offline against the built-in in-memory fixture engine (`lib/fixtures.ts`) without a running backend:

```bash
NEXT_PUBLIC_API_SOURCE=fixture npm run dev
```

Set `API_URL` before starting Next.js to proxy `/api/*` to a non-default backend origin.

## Styling & Next.js Conventions

- Design tokens live in [`app/globals.css`](app/globals.css) and UI primitives live in [`components/ui/`](components/ui/).
- See [`AGENTS.md`](AGENTS.md) for Next.js 16 guidance.

## Verification

```bash
npm run lint
npx tsc --noEmit
node scripts/verify-fixture-overrides.mjs
```
