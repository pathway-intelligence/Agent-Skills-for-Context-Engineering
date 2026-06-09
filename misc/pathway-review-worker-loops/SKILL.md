---
name: pathway-review-worker-loops
description: Build, extend, or debug deterministic polled loops in the pathway-agents repo that enqueue review_jobs for the shared sku-detail-review-worker (e.g. SKU data quality, SKU duplicate detection). Use when adding a new poller/cron loop under data-pipelines/review-workers/, analyzing canonical_sku data quality, or wiring a Render cron for a review loop.
---

# Pathway review-worker polled loops

## Architecture (do not reinvent)

```
Render cron poller(s)       deterministic scan / enqueue ONLY (no LLM keys)
        |
        v
review_jobs (Supabase)      shared queue; unique dedupe_key index
        |
        v
sku-detail-review-worker    LLM triage+fix, confidence tiers, write-back
```

Canonical reference: `docs/render-polled-loop-blueprint.md` in pathway-agents — read it before adding any loop. Live exemplar: `data-pipelines/review-workers/pollers/sku_data_quality.py` + `run_sku_data_quality_poller.py` + its tests.

## Key locations (pathway-agents repo)

- Pollers: `data-pipelines/review-workers/pollers/`
- Worker: `data-pipelines/review-workers/workers/sku_details.py` (2-step: triage LLM call, then fix with invoice-evidence tool)
- Write-back/confidence: `data-pipelines/review-workers/runner.py` — >=85 auto-apply to canonical_sku, 50–84 draft, <50 flag → `audit_drafts`; all writes go through an action ledger
- Render services: `data-pipelines/render.yaml`; crons use `Dockerfile.workers`, plan starter, UTC schedule staggered 15–30 min from siblings
- Worktrees live under `~/.herdr/worktrees/pathway-agents/<branch>/`

## Hard rules from the blueprint

1. Entrypoint must support `--once`, `--dry-run`, `--all-businesses` / `--business-id` / `--restaurant-id` (reuse `run_poller.py` target resolution).
2. ALWAYS paginate Supabase reads explicitly with `.range(start, start+999)` loops — PostgREST silently caps at 1000 rows. The original change poller had this bug and never scanned large catalogs.
3. Job shape and dedupe_key must match siblings exactly: `business:{biz}:restaurant:{rest}:sku:{id}` — two pollers finding the same broken SKU must collide on the unique index, not double-enqueue. Insert errors containing "duplicate"/"unique" are expected and ignored.
4. Gate re-firing: skip an entity whose latest completed job `created_at >= entity.updated_at`.
5. Poller crons get only SUPABASE_URL/SUPABASE_KEY. No ANTHROPIC_API_KEY on crons — the worker does LLM work.

## Staging recon credentials

Read-only staging service-role creds: `menu-manager-sdk/.env.stagingread` (SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY) inside the worktree. Source with `set -a; source <path>; set +a`, then hit PostgREST directly with `apikey` + `Authorization: Bearer` headers and a `Range: 0-999` pagination loop. Dump to /tmp JSON, analyze with execute_code — far faster than per-row MCP calls.

## canonical_sku domain facts

- ~20k rows staging, ~24 businesses; key cols: sku_name, distributor_id, distributor_sku_name, original_sku_id_from_distributor, pack_size/pack_unit/packs_per_case, cost_per_case_latest, is_active, created_by_job_id.
- Merging/deleting a SKU is entangled: `purchases_actual.sku_id`, `restaurant_distributors_sku.canonical_sku_id` (ingredient links for recipe costing), and `inventory_snapshots.canonical_sku_id` all reference it. A dedupe loop must plan re-pointing, never bare deletes.
- Same name ≠ same product: e.g. "TEQUILA - LUNAZUL BLANCO" legitimately exists as 750ml, 1L, and 1.75L rows. Conflicting pack config under an identical name means two real products — never auto-merge on name alone.
- Same restaurant + same name across DIFFERENT distributors is usually legitimate dual-sourcing, not duplication.
- Strongest dupe signal: same restaurant + distributor + `original_sku_id_from_distributor` (the vendor's own item number) with differing names.

Detailed duplicate-taxonomy findings + recon queries: see `references/sku-duplicate-analysis.md`.

## Add-a-loop checklist (condensed from blueprint)

1. New module in `pollers/`, entrypoint with the standard flags, unit tests (rules, job shape, dedupe, dry-run, >1000-row pagination).
2. One `type: cron` block in `data-pipelines/render.yaml` copying the sku-data-quality-poller block.
3. Dry-run against staging before enabling writes; verify queue rows have no duplicates after deploy.
