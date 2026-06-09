# Diagnosing failing Render workers/crons (Pathway stack)

A repeatable path for "find why loop/worker/cron X is failing" when the Render MCP is connected. Proven on the pathway-agents ingestion + recipe-cost workers.

## The loop

1. **Identify the service, don't guess the name.** `mcp_render_list_services`. Map the user's plain-language name ("recipe loop", "ingestion loop") to the actual service by its `startCommand`/`dockerCommand`, not its label. Workers (`type: background_worker`) fail at RUNTIME — deploy lists won't show it. Crons show last run via `lastSuccessfulRunAt`.

2. **Deploys ≠ runs.** `mcp_render_list_deploys` only shows build success. A "live" deploy with a failing job means the crash is at runtime — go to logs, not deploys.

3. **Pull error/warning logs first, then widen.** `mcp_render_list_logs` with `level: ["error","warning"]`. The headline (`logger.exception("...")`) is logged at ERROR but the actual traceback lines are often emitted at INFO and interleaved. To get the real exception type + the failing SQL row, re-query with `text: ["Traceback","raise","APIError","violates","null value", ...]` over the same window. That surfaces the postgrest `APIError {code,message,details}` and the wrapping `RuntimeError`.

4. **Confirm against the live DB — never diagnose from logs alone.** Connect: `cd ~/Desktop/pathway/pathway-web/patty-agent-service && set -a && source .env.local && set +a && psql "$PATTY_DATABASE_URL" -tAc "<sql>"`. Verify the constraint is real (`information_schema.columns` is_nullable; `pg_constraint.confdeltype` for FK delete rule — a=NO ACTION, c=CASCADE, n=SET NULL), count the blast radius (DLQ/failed/orphan rows), and check whether a referenced id actually exists. This catches wrong assumptions — e.g. an FK that's ALREADY cascade, so the real gap is elsewhere (the queue table, not recipe_costs).

5. **Grep the repo to the exact line.** `search_files` for the log string and the failing column/key. Trace mapper → data_access → DB. The line that builds the bad value (e.g. `... if _is_numeric(quantity) else None`) is the origin; the "safety net" that should have caught it but `continue`s past is the secondary bug.

## Postgres error codes seen in this stack

- `23502` — NOT NULL violation. A mapper wrote `None` into a NOT NULL column (e.g. `purchases_actual.case_purchase_quantity` from blank MarginEdge quantities on credits/fees).
- `23503` — FK violation. Worker upserted a row referencing a parent id deleted mid-flight (e.g. `recipe_costs.recipe_id` → `recipes.id`). Cascade only cleans existing rows on delete; it does NOT stop a fresh insert of a now-dangling ref.
- `57014` — statement timeout (slow query, e.g. loading POS items for a large business).
- HTTP/2 `ConnectionTerminated ... last_stream_id:19999` / `Connection reset by peer` — Supabase/postgrest recycling a long-lived HTTP/2 connection. Benign worker noise; the worker re-claims next tick. Often mis-logged at ERROR level — downgrade to debug so it doesn't bury real failures.
- Cloudflare `521 Web server is down` parsed as JSON → pydantic ValidationError — transient Supabase outage, NOT app code. One-off, not recurring.

## Pattern: stale/dead derived items

Queue tables (`queue_recipe_recompute`, `queue_inventory_recompute`), the `issues` table, and `review_jobs` all DERIVE from upstream data. When the upstream is deleted or fixed, these can go stale and the worker picks up a ghost. The `issues` table already models the lifecycle (`status` open/auto_resolved/resolved/dismissed, `entity_type`+`entity_id`, `resolved_by`, `resolved_at`) — the fix for stale issues is to auto-resolve from the live data predicate (issue is open iff the underlying field is still missing), enforced once per `issue_type`, not per-symptom patches.
