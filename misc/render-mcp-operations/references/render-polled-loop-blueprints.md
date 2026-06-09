# Render Blueprint Pattern for Polled Loops

Use this when adding Pathway-style deterministic polling loops to Render.

## Core topology

Prefer one shared queue + shared fixer worker over a fresh stack per loop:

```text
Render cron/worker poller(s)  ->  review_jobs  ->  shared review-worker
```

Pollers should do deterministic detection/enqueue only. Expensive or LLM work belongs in the shared worker unless the loop truly owns a separate queue/runtime.

## Render service shape

For bounded full-catalog sweeps, add a `type: cron` service to the existing data-pipelines Blueprint:

```yaml
  - type: cron
    name: <loop-name>
    env: docker
    plan: starter
    schedule: "0 11 * * *"  # UTC; stagger from sibling loops
    autoDeploy: true
    dockerfilePath: data-pipelines/Dockerfile.workers
    dockerCommand: python3 <path/to/entrypoint.py> --all-businesses --once
    envVars:
      - key: SUPABASE_URL
        sync: false
      - key: SUPABASE_KEY
        sync: false
```

Only add API/model secrets to the cron if the poller itself calls that API. For SKU-style loops, do not give the cron `ANTHROPIC_API_KEY`; the shared review worker already owns the LLM path.

## Entrypoint contract

A deployable polled loop should support:

```bash
python3 <entrypoint.py> --all-businesses --once
python3 <entrypoint.py> --business-id <uuid> --all-restaurants --once
python3 <entrypoint.py> --business-id <uuid> --restaurant-id <uuid> --dry-run
```

Rules:
- `--once` is required for Render cron; the process must finish.
- `--dry-run` must perform real reads and log candidate work without writes.
- Reuse existing target-resolution helpers when available so business/restaurant scoping stays consistent.
- Page Supabase/PostgREST reads explicitly; do not trust the default 1000-row cap.
- Enqueue stable `review_jobs` rows rather than fixing directly unless the fix is trivial and deterministic.

## Queue contract

Shared-worker loops should enqueue rows shaped like existing review jobs:

```python
{
    "business_id": business_id,
    "restaurant_id": restaurant_id,
    "job_type": "<job_type>",
    "entity_type": "<entity_type>",
    "entity_id": entity_id,
    "entity_name": entity_name,
    "status": "pending",
    "priority": 100,
    "dedupe_key": f"business:{business_id}:restaurant:{restaurant_id}:<entity_type>:{entity_id}",
    "payload": {},
}
```

Use the same dedupe key as any sibling poller that can create equivalent work. Two pollers finding the same entity should cooperate, not duplicate queue rows.

## Add-a-loop checklist

1. Add the poller module in a clearly scoped folder (for Pathway review loops, usually `data-pipelines/review-workers/pollers/`).
2. Add a bounded entrypoint with `--once`, `--dry-run`, and target scoping.
3. Add tests for detection rules, job shape, dedupe, dry-run, and pagination.
4. Add one `type: cron` block to the existing Render Blueprint.
5. Run unit tests.
6. Run a dry-run against a real environment before enabling writes.
7. After deploy, verify Render run logs and confirm queue rows are created without duplicates.

## Scheduling rules

- Use UTC cron expressions.
- Stagger loops by at least 15-30 minutes to avoid Supabase stampedes.
- Daily is the default for full-catalog catch-up sweeps.
- Use a long-running worker, not cron, for processes expected to run forever or poll every few seconds.
- Keep deterministic scanner crons on `starter` unless observed runtime/logs justify more.
