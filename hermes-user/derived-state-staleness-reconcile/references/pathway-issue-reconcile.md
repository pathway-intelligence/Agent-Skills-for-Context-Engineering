# Pathway issue-reconcile implementation

Concrete instance of `derived-state-staleness-reconcile` for the Pathway
`issues` system. Repos: pathway-agents (backend reconcile) + pathway-web
(read-time filter). DB: Supabase/Postgres, prod connection via
`PATTY_DATABASE_URL` in pathway-web/patty-agent-service/.env.local.

## The `issues` table (the derived items)
Key columns: `id, business_id, restaurant_id, issue_type, entity_type,
entity_id, entity_name, title, summary, severity, status, details (jsonb),
parent_entity_type, parent_entity_id, resolved_by, resolved_at, last_seen_at`.
Statuses seen: `open`, `auto_resolved`, `resolved`, `dismissed`. There is
ALREADY an `auto_resolved` status + `resolved_by` mechanism — the review workers
set it inline (resolved_by='worker' or 'patty') when THEY fix something. The leak:
data fixed by any OTHER path (web UI edit, a sync) leaves the issue `open` forever.

issue_type → entity_type pairings:
- `sku_data` → sku (entity_id = canonical_sku.id, integer-as-text)
- `sku_link` → ingredient (entity_id = ingredient_id; parent_entity_id = dish_id)
- `unit_conversion` → ingredient/sku
- `recipe_quality` → dish (entity_id = recipes.id; parent_entity_id = dish_id)
- `suspicious_quantity_increase` → inventory_snapshot
- `inventory_count`, `inventory_identity` → inventory_snapshot (no predicate yet)

Note: `suspicious_quantity_increase` exists in the DB but is NOT in pathway-web's
`ISSUE_TYPES` (src/lib/issues.js) — see nextjs-app-conventions stale-allow-list gotcha.

## Per-issue_type predicates (the resolution rules)
- **sku_data** ("Missing current cost/case data"): resolved when
  `canonical_sku.cost_per_case_latest IS NOT NULL OR cost_per_pack_unit_latest
  IS NOT NULL`, OR the sku row no longer exists.
- **sku_link** ("ingredient has no SKU linked, $0.00 cost"): SCOPED to the
  issue's parent dish. Resolved only when EVERY `recipes` row for that
  `ingredient_id` AND `dish_id = parent_entity_id` has a non-null `sku_id`, OR the
  ingredient no longer appears in that dish. The bug we shipped first: "any
  recipes row for the ingredient has a sku" — too loose, 28/47 false positives,
  including Cayenne Pepper linked to an olive-oil SKU in a different dish.
- **unit_conversion** ("missing_conversion:<from>-><to>"): parse from/to out of
  `details.problem`, resolved when a matching `ingredient_unit_conversions` row
  exists with a non-null `conversion_factor`. REQUIRES selecting the `details`
  column — a query that omits it makes this branch dead code (it shipped that way
  in pathway-web first; unit tests passed because they injected details directly).
- **recipe_quality** (judgment, e.g. "uses expensive bottled water"): keyed on
  `recipes.id`. "row gone" resolves it — BUT distinguish delete from re-upload:
  recipes get re-uploaded (old rows deleted, new ids inserted under the same
  `dish_id`). Row gone + dish gone = real delete. Row gone + dish still exists =
  re-upload → must re-check the flagged concern against the new rows, not blind close.
- **suspicious_quantity_increase** (judgment): snapshot row gone → moot.

## File layout
pathway-agents (PR adds):
- `menu-manager-sdk/services/issue_resolver.py` — `is_issue_resolved(sb, issue)`
  dispatch on issue_type; conservative (None/unknown/error → False = still open).
- `menu-manager-sdk/scripts/reconcile_issues.py` — daily pass, `--dry-run` +
  `--limit`; flips resolved open issues to auto_resolved, resolved_by='reconcile'.
  Run on Render as a daily cron alongside the other review crons.
- `data-pipelines/food-cost/compute_recipe_costs.py` — the recipe-cost WORKER.
  The mid-flight FK fix: the inner `recipe_costs` upsert `except` must re-raise
  Postgres `23503` / "violates foreign key" so the worker loop skips that dish
  cleanly instead of marking it succeeded with a missing child cost. The
  `recipe_costs_recipe_id_fkey` FK is ALREADY `ON DELETE CASCADE`
  (`pg_constraint.confdeltype='c'`), so the gap is the mid-flight insert race +
  the stale `queue_recipe_recompute` rows (that queue has NO FK to recipes).

pathway-web (PR adds):
- `my-app/src/lib/issue-freshness.js` — `isIssueResolved(issue, ctx)` mirroring
  the Python predicate. ctx carries: skuMap, ingredientInRecipes (Set),
  dishIngredientLinked (Set of "ingredientId::dishId" where ALL rows linked),
  dishExists, snapshotExists, unitConversionResolved.
- `my-app/src/app/api/issues/route.js` — `buildFreshnessContext()` + filter.
  CRITICAL: filter must run BEFORE pagination (fetch full matching set capped,
  filter, then slice the page in memory) — filtering after `.range()` only filters
  the current page and corrupts `total`/`total_pages`. Add `details` to the SELECT.
- tests: `my-app/src/lib/__tests__/issue-freshness.test.js` (vitest).

## Read-only verification queries (run against prod, never write)
```
cd /Users/akash/Desktop/pathway/pathway-web/patty-agent-service
set -a; source .env.local; set +a
PSQL=/opt/homebrew/bin/psql
# would-close counts (strict, dish-scoped sku_link)
$PSQL "$PATTY_DATABASE_URL" -tAc "
SELECT 'sku_data', count(*) FROM issues i WHERE i.issue_type='sku_data' AND i.status='open'
  AND (NOT EXISTS(SELECT 1 FROM canonical_sku s WHERE s.id::text=i.entity_id)
   OR EXISTS(SELECT 1 FROM canonical_sku s WHERE s.id::text=i.entity_id AND (s.cost_per_case_latest IS NOT NULL OR s.cost_per_pack_unit_latest IS NOT NULL)))
UNION ALL SELECT 'sku_link', count(*) FROM issues i WHERE i.issue_type='sku_link' AND i.status='open'
  AND (NOT EXISTS(SELECT 1 FROM recipes r WHERE r.ingredient_id::text=i.entity_id)
   OR (i.parent_entity_type='dish' AND i.parent_entity_id IS NOT NULL
       AND EXISTS(SELECT 1 FROM recipes r WHERE r.ingredient_id::text=i.entity_id AND r.dish_id::text=i.parent_entity_id)
       AND NOT EXISTS(SELECT 1 FROM recipes r WHERE r.ingredient_id::text=i.entity_id AND r.dish_id::text=i.parent_entity_id AND r.sku_id IS NULL)))
UNION ALL SELECT 'recipe_quality', count(*) FROM issues i WHERE i.issue_type='recipe_quality' AND i.status='open'
  AND NOT EXISTS(SELECT 1 FROM recipes r WHERE r.id::text=i.entity_id);"
```
Type-cast gotcha: `dishes.dish_id` and `recipes.id` are uuid; issues.entity_id /
parent_entity_id are text. Compare with `::text` casts, e.g. `d.dish_id::text=i.parent_entity_id`.

## HTML review page (human verification before trusting bulk close)
Generated with `execute_code` (python) from a read-only JSON dump:
`json_agg(json_build_object(...))` per issue including current source data +
`purchases_actual` invoice lines (join `pa.sku_id_new::text = i.entity_id`,
ORDER BY invoice_date DESC LIMIT 5) for sku_data, and the linked-SKU-in-dish names
for sku_link. Render dark-theme cards: severity badge, type, entity, title,
"flagged:" (details.issue/problem), green "Would close because:" with the proof,
invoice table, and Legit/Wrong/Unsure buttons with a JS tally. Save to
~/Desktop/pathway/reviews/ and `open` it. Verdicts local-only, nothing persisted.

## Staging vs prod
Staging env: pathway-agents/menu-manager-sdk/.env.staging carries `SUPABASE_DB_URL`
(project fojily...) + `SUPABASE_URL`/`SUPABASE_SERVICE_ROLE_KEY`. Prod is
PATTY_DATABASE_URL (project iuprd...). When the user wants issues from prod but
invoices from prod too, run the predicate on prod (same DB = clean linking).
Homebrew python blocks global pip (PEP 668); run predicate logic via psql instead
of installing supabase/dotenv, or make a venv only if the user approves.
