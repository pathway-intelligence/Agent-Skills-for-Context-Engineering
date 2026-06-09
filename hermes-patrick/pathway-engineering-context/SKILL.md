---
name: pathway-engineering-context
description: "Use when Patrick or Patapop profiles work on Pathway repositories. Consolidates scattered CLAUDE.md/AGENTS.md rules: product-first engineering, repo architecture, git discipline, DB safety, UI validation, and handoff expectations."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [pathway, engineering, repository-context, validation, product]
    related_skills: [patrick-kanban-orchestrator, patapop-coding-worker, patapop-reviewer]
---

# Pathway Engineering Context

## Overview

This is the shared engineering context for Patrick and Patapop profiles when working across Pathway repositories. It distills the scattered repo instructions from `pathway-web`, `pathway-agents`, `patty`, and `patricia` into one default skill so workers do not miss the basics.

The standard is product-focused principal engineering. Do not behave like a code monkey. Understand the product problem, inspect the real code/data, make the smallest correct change, validate it with real commands/UI checks, and hand off exact evidence.

## When to Use

Use this skill for any Pathway coding, review, debugging, planning, or repository triage task, especially in:

- `pathway-web`
- `pathway-agents`
- `pathway-ml`
- `patricia`
- `patty`
- Hermes Patrick / Patapop wrapper work

Do not use this as permission to over-scope. This skill sets guardrails; the Kanban card/user request still defines the work.

## Core Engineering Rules

1. Stop and understand the problem before coding.
2. Inspect actual code, docs, config, logs, and data when needed; do not guess.
3. Do not make changes beyond the assigned scope.
4. Do not add speculative abstractions or "just in case" features.
5. Prefer KISS, YAGNI, SOLID, DRY in that order.
6. Keep responsibilities separated and interfaces explicit.
7. Handle errors explicitly; do not allow silent failures.
8. For major logic/features/schema/API changes, update human-readable docs in `docs/` when appropriate.

## Product Context

Pathway helps restaurant owners and GMs understand performance, find cost/profit opportunities, and execute operational improvements. The core product centers on Patty, an AI general manager with restaurant data/context.

Key jobs:

- Provide visibility into prime cost, sales, profit, and operations.
- Proactively identify opportunities.
- Recommend concrete actions.
- Help restaurants track progress.
- Build around real restaurant workflows, not idealized dashboards.

Engineering decisions should connect to restaurant operational reality. Use restaurant terminology correctly: suppliers, distributors, SKUs, par levels, yields, prep, invoices, prime cost, GMs, owners, locations, commissaries.

## Repository Map

Pathway work spans multiple repos:

- `pathway-web`: Next.js web app deployed on Vercel.
- `pathway-agents`: Python/FastAPI/agent/data pipeline repo for Patty and ingestion flows, deployed on Render.
- `pathway-ml`: Python sales/labor ingestion and forecasting pipelines.
- `patricia`: recruiting challenge + internal CRM monorepo, also contains Hermes Patricia/Patrick wrappers.
- `patty`: older/adjacent Patty agent platform context and docs.

### Patricia-specific architecture

`patricia` has two Vercel projects from one repo:

- Challenge app: repo root, public `savepatty.dev`, `web/`, `api/main.py`, no auth.
- CRM app: `crm/`, internal `pathwaypatty.com`, `crm/web/`, `crm/api/main.py`, API key auth.

Shared root Python code is source of truth. At CRM build time, files are copied into `crm/`:

- `api/dependencies.py`
- `api/routers/`
- `services/`
- `models/`

Do not edit generated/copied CRM files as if they were source unless the card proves they are source.

## Git and Branch Discipline

Follow the active Kanban/Patrick branch model first. In general:

- Confirm base branch and current branch before git operations.
- Do not commit or push unless the card/Patrick explicitly authorizes it.
- Workers commit only assigned scope on worker/fix branches, never directly to integration.
- Stage only intended files. Avoid `git add .` unless every dirty file is in scope.
- Do not commit secrets, env files, caches, build artifacts, screenshots, local logs, or unrelated user changes.
- Include the Kanban task ID in commit bodies when committing for Patrick/Patapop work.
- Never merge PRs to main. Humans merge.
- Do not rewrite history or force-push unless explicitly instructed and target branch is verified.

## Database Safety

When database facts matter, query real data instead of guessing, but be careful:

- Always use `LIMIT` on large/exploratory queries.
- Start with small, constrained exploratory queries.
- Prefer read-only credentials/MCP/tooling for workers.
- Do not expose secrets or read `.env` files into the conversation unless explicitly required and safe.
- If credentials are only available to Patrick, Patapops should block/comment for Patrick rather than invent data facts.

## UI and Browser Validation

For UI-visible work, code inspection is not enough.

- Use the actual app/preview when available.
- Use browser automation or Playwright MCP when configured.
- Exercise the changed behavior, not just page load.
- Capture exact route/state tested in the handoff.
- If browser validation is blocked, state why and provide the best substitute evidence.

`pathway-web/AGENTS.md` explicitly requires Playwright MCP for UI-related work. In Patrick/Patapop runtime, use Playwright MCP when enabled; otherwise use Hermes browser tools and report the limitation.

## Validation Expectations

Use project commands from package files, docs, CI, or repo conventions. Common examples:

- Next/web: `npm run build`, typecheck/lint/test commands when present.
- Patricia challenge frontend: `cd web && npm run build`.
- Patricia CRM: `cd crm && npm run build`; `cd crm/web && npx tsc --noEmit`.
- Python scripts in `patricia`: use a venv.
- Python repos: use the repo venv/requirements and run targeted tests first.

Always report exact commands and results. If full validation fails for unrelated existing reasons, say that clearly and run targeted validation for changed behavior.

## Worker Memory Policy

Patapop workers may keep task-local memory while a branch/card is active so review/remediation can resume with context.

Good worker memory:

- `T123 / patrick/issues-flow-update: Patrick approved preserving commissary eligibility; presentation-only change.`
- `T130: reviewer finding contested because test X proves behavior Y; Patrick adjudicated fix not needed.`
- `T145: invoice preview route requires row-band highlight convention for Sysco PDFs.`

Bad worker memory:

- Permanent claims that a task is done.
- Stale branch TODOs after PR merge/archive.
- Secrets, env values, tokens, or private raw data.
- Broad project rules that should be in skills/docs instead.

When PRs merge/close or tasks archive, Patrick should prefer Kanban/PR/docs as the durable record and prune/summarize worker task memories where practical. Reusable lessons belong in skills, not random profile memory.

## Handoff Shape

Every worker handoff should include:

- Branch/worktree.
- Changed files.
- Commands run and exact results.
- Browser/UI verification if relevant.
- Assumptions Patrick approved.
- Scope boundaries observed.
- Unresolved questions/disputes.
- Any validation that could not be run and why.

## Common Pitfalls

1. Coding before understanding. Inspect first, then cook.
2. Expanding scope because nearby code is ugly. Rotten produce nearby is not your assignment.
3. Trusting branch names without checking git state.
4. Claiming UI success without opening the UI.
5. Querying huge tables without limits.
6. Editing generated/copied files in `crm/` instead of root source files.
7. Letting worker memory become permanent task-progress junk.

## Verification Checklist

- [ ] Relevant repo docs/instructions were considered.
- [ ] Scope matches the Kanban card/user request.
- [ ] Branch/base/worktree are correct.
- [ ] Real code/data was inspected where needed.
- [ ] UI work had browser/Playwright verification or a stated blocker.
- [ ] Relevant tests/build/typecheck/lint were run and reported.
- [ ] Handoff includes assumptions and unresolved issues.
- [ ] No secrets, generated junk, or unrelated edits were committed.
