# Patricia — Project Context

When running a Python script, ALWAYS use a venv for safety reasons.

## What is Patricia

Patricia is the "Brain of the Business" for Pathway — a custom agent that handles administrative, operational, and strategic tasks. She possesses full company context, executes tasks autonomously across Recruiting, Sales, Marketing, and Operations, and continuously learns by recording outcomes.

## Architecture

This monorepo contains **two separate Vercel projects** deployed from the same GitHub repo:

### 1. Challenge App (public)
- **Vercel project:** "challenge"
- **Root directory:** `/` (repo root)
- **Domain:** savepatty.dev
- **What it does:** Public-facing text adventure recruiting challenge
- **Frontend:** `web/` — React, only challenge components
- **Backend:** `api/main.py` — FastAPI, only mounts the challenge router, docs disabled
- **No auth required** — public endpoints

### 2. CRM App (internal)
- **Vercel project:** "patricia"
- **Root directory:** `crm/`
- **Domain:** pathwaypatty.com (www.pathwaypatty.com)
- **What it does:** Internal recruiting CRM
- **Frontend:** `crm/web/` — React with sidebar (Candidates, Interviews)
- **Backend:** `crm/api/main.py` — FastAPI, mounts 6 CRM routers, docs enabled at `/docs`
- **Auth:** API key via `X-API-Key` header

### Shared Code

Both apps share the same Supabase database. The CRM backend reuses Python code from the repo root. At **Vercel build time**, `crm/package.json` copies:
- `api/dependencies.py` → `crm/api/dependencies.py`
- `api/routers/` → `crm/api/routers/`
- `services/` → `crm/services/`
- `models/` → `crm/models/`

These copies are gitignored inside `crm/`. The source of truth is the root-level code.

## Key Directories

```
patricia/
├── api/                    # Shared FastAPI code (routers, dependencies)
│   ├── main.py             # Challenge-only entrypoint
│   ├── dependencies.py     # Supabase client, API key verification
│   └── routers/            # All API routers (challenge + CRM)
├── models/                 # Pydantic models
├── services/               # Business logic services
├── web/                    # Challenge frontend (React)
├── crm/                    # CRM Vercel project
│   ├── vercel.json         # CRM deployment config
│   ├── package.json        # Build: copy shared code + build frontend
│   ├── requirements.txt    # Python dependencies
│   ├── api/
│   │   ├── main.py         # CRM-only entrypoint (6 routers, docs enabled)
│   │   └── __init__.py
│   └── web/                # CRM frontend (React)
├── vercel.json             # Challenge deployment config
├── package.json            # Challenge build script
└── requirements.txt        # Python dependencies
```

## Environment Variables

Both Vercel projects need:
- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`
- `ANTHROPIC_API_KEY`
- `ENVIRONMENT` (production)

CRM additionally needs:
- `PATRICIA_API_KEY` — backend API key
- `VITE_API_KEY` — frontend sends this as X-API-Key
- `VITE_BUSINESS_ID` — default business ID for CRM views

Challenge additionally needs:
- `ANTHROPIC_TEXT_GAME_API_KEY` — separate key for game AI

## Build & Verify

```bash
cd web && npm run build          # Challenge frontend
cd crm && npm run build          # CRM (copies shared code + builds frontend)
cd crm/web && npx tsc --noEmit   # CRM type check
```
