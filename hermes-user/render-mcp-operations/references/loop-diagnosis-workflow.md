# Loop Diagnosis Workflow — Render cron / worker failures

A repeatable recipe for "why has this Render loop been failing recently," with the
worked example from the Pathway ingestion-worker case.

## Step-by-step

1. `mcp_render_list_services` → find candidates. Match on the docker/start command,
   not the display name. Worker types: `web_service`, `cron_job`, `background_worker`.
   Long-running loops are usually `background_worker` (no schedule) or `cron_job`.

2. Confirm with the user WHICH services. Ambiguous descriptions ("the recipe loop",
   "the two loops") map to multiple services — list your best-match candidates with
   their IDs/commands and let the user pick before spending log-pull turns.

3. `mcp_render_list_deploys(serviceId, limit)` → confirm the code BUILT. Latest deploy
   `status:"live"` from the deployed commit = build is fine. If builds are fine but the
   service still fails, the bug is at RUNTIME → go to logs.

4. `mcp_render_list_logs(resource:[id], level:["error","warning"], startTime)` →
   get failure HEADLINES. This tells you WHAT and roughly WHERE, but the
   `logger.exception` traceback body is emitted at INFO, so it's filtered out here.

5. Re-query for the traceback body:
   `mcp_render_list_logs(resource:[id], text:["Traceback","raise","APIError","RuntimeError","null value","violates","KeyError","TypeError"], startTime, endTime)`
   → now you see the real exception chain and (for DB errors) the full failing row.

6. Grep the repo for the function named in the traceback (`search_files`) → exact
   source line. Confirm DB constraints against the live database. Confirm the local
   checkout matches the deployed commit (`git rev-parse HEAD` vs the live deploy SHA).

7. Quantify blast radius (e.g. `SELECT status,job_type,count(*) FROM jobs WHERE
   updated_at > now()-interval '7 days' AND status IN ('dlq','failed') GROUP BY ...`).

## Worked example (Pathway, June 2026)

Task: "two loops that check for recipe issues are failing." User clarified the loops:
- SKU validation worker (`sku-detail-review-worker`, Dockerfile.workers)
- Ingestion workers: `pathway-ingestion-jobs-workers` (`python -m api.worker.main`)
  and `pathway-order-jobs-worker` (`python -m api.worker.main_orders`)

Findings, separated by signal strength:
- SKU worker: HEALTHY apart from ONE transient — Supabase returned a Cloudflare
  "521 Web server is down" HTML page, postgrest tried to JSON-parse it →
  `pydantic ValidationError`. Not code; not recurring; ignore.
- Ingestion worker DOMINANT recurring bug (headline was only a generic
  `error processing marginedge order` / `error_code=processing_error`; the `text:`
  re-query revealed the real chain):
  ```
  postgrest.exceptions.APIError: null value in column "case_purchase_quantity"
    of relation "purchases_actual" violates not-null constraint (code 23502)
  → RuntimeError: upsert_purchases_by_job_id failed for job_id=...
  ```
  Source: `data-pipelines/purchases/marginedge/map_orders_to_supabase.py:460`
  ```python
  "case_purchase_quantity": _safe_float(quantity) if _is_numeric(quantity) else None,
  ```
  When a MarginEdge line item has a blank/non-numeric `quantity` (vendor credits,
  unit-less charges like "HPU Meters"), the mapper writes NULL. The
  `insert_purchases` backstop in `data_access.py` only patches pack-unit SKUs and
  explicitly `continue`s on `None`, so the NULL reaches the DB → 23502 → retried
  5× → dead-letter queue, forever. Confirmed live: `purchases_actual.case_purchase_quantity`
  `is_nullable = NO`. Blast radius: 16 process_invoice + 8 marginedge in DLQ over 7d.
- Order worker SECONDARY (not the same bug): recurring `error_code=unmatched_items`
  "No POS match for: 'Sandwich Boxes'..." (a data/matching gap), plus occasional
  Postgres statement timeout (57014). NOTE: the "No POS match for" string was NOT in
  the repo on `main` → the deployed order worker runs a DIFFERENT branch than the
  checkout. Always flag deployed-vs-checkout drift.

Lesson reinforced: one worker's logs braid together a transient, a data gap, and the
real code bug. Pull the traceback body, find the source line, confirm the constraint
on the live DB, quantify from the jobs table — then report the dominant cause and the
product decision it forces, separately from the noise.

## Worked example 2 — recipe-cost worker, FK violation (23503)

Task (same session, later): "check the recipe loop." Service `cost-background-worker`
(`python food-cost/compute_recipe_costs.py --mode worker`), a long-running queue worker.

Two signals, very different severity:
- NOISE: recurring `[worker] Claim error: <ConnectionTerminated error_code:0,
  last_stream_id:19999>` (and occasional `Connection reset by peer`). This is HTTP/2
  recycling a long-lived postgrest connection after ~19999 streams; `_claim_batch`
  catches it, sleeps, re-claims. Harmless — but it's logged at ERROR, so it masks the
  real failure. Fix = downgrade these transient/connection errors to INFO/DEBUG.
- REAL (intermittent) bug — foreign-key violation, a DIFFERENT class than the 23502
  not-null case above:
  ```
  ERROR: insert or update on table "recipe_costs" violates foreign key constraint
    "recipe_costs_recipe_id_fkey"
    Key (recipe_id)=(8b851302-...) is not present in table "recipes". (code 23503)
  ```
  The worker upserts (`compute_recipe_costs.py:1073`, `on_conflict="recipe_id,restaurant_id"`)
  with `recipe_id = row_id`. Between the recipe being queued and the cost being written,
  that recipe row gets DELETED from `recipes` (menu edit / re-upload / rollback) → the FK
  rejects the stale reference. A queue-vs-write RACE / stale-reference, not bad input data.

Diagnosis moves specific to FK bugs:
- Resolve the ACTUAL FK target before querying — the column name is rarely what you'd
  guess. Here `recipe_costs.recipe_id` → `recipes.id` (NOT `recipes.recipe_id`, which
  doesn't exist). Read it from the catalog:
  ```sql
  SELECT kcu.column_name AS fk_col, ccu.table_name AS ref_table, ccu.column_name AS ref_col
  FROM information_schema.table_constraints tc
  JOIN information_schema.key_column_usage kcu ON tc.constraint_name=kcu.constraint_name
  JOIN information_schema.constraint_column_usage ccu ON tc.constraint_name=ccu.constraint_name
  WHERE tc.constraint_name='recipe_costs_recipe_id_fkey';
  ```
- Check whether the offending key is genuinely gone and count orphans with a LEFT JOIN
  (0 orphans = the constraint did its job, no corruption — so the FK error is annoying
  but self-protecting, NOT a data emergency):
  ```sql
  SELECT EXISTS(SELECT 1 FROM recipes WHERE id='8b851302-...');           -- is it really missing?
  SELECT count(*) FROM recipe_costs rc LEFT JOIN recipes r ON r.id=rc.recipe_id WHERE r.id IS NULL;
  ```
- Check RECENCY: the 23503 last appeared days before the current logs (only the claim
  noise was recent). Report it as an intermittent race that WILL recur on recipe deletion,
  not an active fire.

Fixes for the FK class: (A) guard existence before upsert / filter the claimed batch
against live `recipes.id`; (B) catch code 23503 specifically and skip+log that row;
(C) isolate per-dish so one vanished recipe can't fail the whole batch via
`_mark_batch_failed`; (D) `ON DELETE CASCADE` on the FK so recipe deletion cleans up
recipe_costs. Recommend A+C.

Takeaway: 23502 (not-null) and 23503 (foreign-key) are different bug CLASSES needing
different fixes. 23502 = bad/absent input value reaching a NOT NULL column (fix the
mapper / schema semantics). 23503 = a referenced row vanished (fix the race / guard
existence / cascade). Don't pattern-match every Postgres insert failure to the last one
you saw — read the code, then confirm against the live DB.
