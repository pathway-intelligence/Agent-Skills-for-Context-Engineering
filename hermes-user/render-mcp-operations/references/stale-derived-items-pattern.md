# Pattern: fixing "derived items that outlive their source"

A recurring CLASS of bug in data pipelines: an item is DERIVED from some source
condition (a work-queue entry for a recipe, an "issue" flagging missing data, a
review task), stored as a standalone row, and then never invalidated when the
source changes. The source gets fixed/deleted, but the derived row lingers →
stale "ghost" items, or a worker picks up a dead reference and crashes.

Symptoms seen in the Pathway stack:
- `queue_recipe_recompute` rows for recipes since deleted → cost worker hits a
  FK violation (23503) on upsert into `recipe_costs`.
- `issues` table rows in `status='open'` whose underlying data is already fixed
  (e.g. `sku_data` "missing cost" issues where `canonical_sku.cost_per_case_latest`
  is now populated; `sku_link` issues where the ingredient is now linked).
- Front-end "virtual issues" computed at read time that go stale because nothing
  re-checks them.

## The unifying rule (state it back to the user)

An item exists ONLY while its source condition still holds. The moment the
missing/broken data is provided, the item is resolved BY DEFINITION — no human
dismissal required. Do not patch each symptom; enforce this one rule at the place
that already models the lifecycle.

## The fix shape: one predicate, two call sites

1. **One predicate** `is_<item>_resolved(db, item) -> bool`, dispatched per item
   type, that re-checks the ORIGINAL condition against current data. Determination
   of "ghost":
   - (a) the entity the item points at no longer exists, OR
   - (b) the specific condition recorded for that type no longer holds.
   The item must store enough to re-check — `entity_type` + `entity_id` + a
   `details` blob recording WHAT was flagged. CONSERVATIVE: return False (keep open)
   on unknown / unparseable / error / missing predicate. Never resolve on uncertainty.

   Example dispatch (Pathway `issues` table):
   - `sku_data`      → `canonical_sku.cost_per_case_latest IS NOT NULL` (or pack unit)
   - `sku_link`      → SCOPE TO THE PARENT (see "predicate must be parent-scoped"
     below): EVERY `recipes` row for that `ingredient_id` IN THE ISSUE'S parent
     dish (`parent_entity_id`) now has `sku_id`. NOT "any row anywhere has a sku".
   - `unit_conversion` → matching row in `ingredient_unit_conversions` (parse
     from/to out of `details.problem` = `"missing_conversion:pounds->each"`)
   - judgment types (`recipe_quality`, `suspicious_quantity_increase`) → entity row
     deleted (can't auto-judge "it's fine", but a gone entity makes it moot)

2. **Two call sites, same predicate** (so live view and stored state never drift):
   - **Read-time filter** — at the list endpoint, hide items the predicate says are
     resolved. Users never see a ghost, even seconds after a fix. This is what makes
     CORRECTNESS independent of any cron.
   - **Daily reconcile pass** — a scheduled job walks open items, runs the predicate,
     flips resolved ones to `auto_resolved` with `resolved_by='reconcile'`. This keeps
     the stored state + counts honest. It's HYGIENE, not correctness — so its cadence
     doesn't matter much (daily, alongside existing review crons, is plenty).

   Answer to "does this run daily at a time?": yes for the reconcile pass, but stress
   that the read-time filter handles correctness so you're not relying on the cron.

## Predicate must be parent-scoped — "any row matches" is a FALSE-POSITIVE trap

The most dangerous predicate bug is one that's too LOOSE: it resolves an item when
SOME related row is fixed, but the item is actually about a SPECIFIC context. An
issue almost always carries a `parent_entity_type`/`parent_entity_id` (the dish, the
session, the location) scoping WHERE the problem is. The predicate must check the fix
in THAT scope, not globally.

Worked example this session (the Cayenne bug — user caught it on the review page):
- `sku_link` issue: "Cayenne Pepper has no SKU in Avocado Crema" — parent dish =
  Avocado Crema.
- Loose predicate ("ANY recipes row for this ingredient_id has a sku_id") returned
  RESOLVED — because Cayenne appears in ~39 recipe rows across many dishes and a
  handful had a sku. But in Avocado Crema it was STILL unlinked. Worse, one of the
  "links" elsewhere was a junk match (Cayenne → an olive-oil SKU). Closing it would
  have hidden a real, unfixed costing problem.
- Strict predicate (EVERY row for that ingredient IN THE PARENT DISH has a sku_id,
  OR the ingredient is gone from recipes entirely): correctly stays open.

### How to catch this BEFORE shipping: compare loose-vs-strict counts on the live DB

Run both predicates as SQL and diff the would-resolve counts. A large gap = your
loose predicate is generating false positives.

```sql
-- LOOSE (any row linked):  returned 47
SELECT count(*) FROM issues i WHERE i.issue_type='sku_link' AND i.status='open'
 AND (NOT EXISTS(SELECT 1 FROM recipes r WHERE r.ingredient_id::text=i.entity_id)
   OR EXISTS(SELECT 1 FROM recipes r WHERE r.ingredient_id::text=i.entity_id AND r.sku_id IS NOT NULL));

-- STRICT (every row in the issue's parent dish linked):  returned 19
SELECT count(*) FROM issues i WHERE i.issue_type='sku_link' AND i.status='open'
 AND (NOT EXISTS(SELECT 1 FROM recipes r WHERE r.ingredient_id::text=i.entity_id)
   OR (i.parent_entity_type='dish' AND i.parent_entity_id IS NOT NULL
       AND EXISTS(SELECT 1 FROM recipes r WHERE r.ingredient_id::text=i.entity_id AND r.dish_id::text=i.parent_entity_id)
       AND NOT EXISTS(SELECT 1 FROM recipes r WHERE r.ingredient_id::text=i.entity_id AND r.dish_id::text=i.parent_entity_id AND r.sku_id IS NULL)));
```

47 vs 19 → 28 false positives the loose rule would have wrongly auto-closed. When a
predicate aggregates over multiple rows, decide ALL vs ANY deliberately: "issue is
resolved" almost always means "every row in scope is fixed" (ALL), scoped to the
item's parent — not "at least one row somewhere is fixed" (ANY). The human-review
HTML page is what surfaced this — always have the user vet a sample before trusting a
bulk auto-close, especially for judgment-adjacent types.

Keep the Python predicate and any JS read-time mirror IN SYNC when you tighten the
rule — they must encode the identical ALL-in-parent-scope logic, and update both
their unit-test context fixtures (the loose version used a flat `ingredientLinked`
set; the scoped version needs an `ingredientInRecipes` existence set + a
`dishIngredientLinked` "ingredientId::dishId" set).

GOTCHA when you rename a predicate's ctx fields: the shared test-helper that builds
the ctx (e.g. a `baseCtx()` factory) must be updated TOO, or every test using it
fails with `Cannot read properties of undefined (reading 'add')` because the new
field is missing from the fixture. This bit this session — 4 tests broke on the
stale `baseCtx()` after the sku_link rename, not on the logic. Update the factory
first, then the per-test assertions.

## Verify before you commit

The predicate is testable against the live DB without running the service. Encode
each predicate as SQL and count would-resolve vs stay-open, and confirm ZERO false
positives, BEFORE committing. Example (proved this works):

```sql
-- sku_data: open issues whose sku now HAS cost (would auto-resolve)
SELECT count(*) FROM issues i JOIN canonical_sku s ON s.id::text = i.entity_id
WHERE i.issue_type='sku_data' AND i.status='open'
  AND (s.cost_per_case_latest IS NOT NULL OR s.cost_per_pack_unit_latest IS NOT NULL);
-- and the inverse (still genuinely missing → must STAY open):
SELECT count(*) FROM issues i JOIN canonical_sku s ON s.id::text = i.entity_id
WHERE i.issue_type='sku_data' AND i.status='open'
  AND s.cost_per_case_latest IS NULL AND s.cost_per_pack_unit_latest IS NULL;
```

## Read-time filter: wire the WHOLE call path, not just the predicate

Verifying the predicate against the live DB (above) is necessary but NOT
sufficient — it tests the rule in isolation, not the endpoint that calls it.
Two real bugs shipped this way and got caught by AI reviewers (Codex/Devin) on
the PR, not by the passing unit tests:

1. **The predicate read a field the production query never SELECTed.** The
   read-time predicate parsed `details.problem` for `unit_conversion`, but the
   list endpoint's `.select(...)` column list did NOT include `details`. So
   `issue.details` was always `undefined` → that whole branch was DEAD CODE in
   prod. The unit tests passed because they constructed issue objects WITH
   `details` inline — false confidence. LESSON: a predicate's unit tests must
   feed it ONLY the fields the real call path actually produces. Before relying
   on a field, confirm the production query selects it. Grep the actual
   `.select(...)` / SQL column list, don't assume the row is fully hydrated.

2. **Filter applied AFTER pagination.** The endpoint did `.range(from,to)` at the
   DB, THEN filtered resolved items in memory → it only filtered the current
   page. `total` was wrong, and pages came back short/empty while visible items
   sat on later pages. LESSON: when a read-time filter removes rows, it must run
   BEFORE pagination. Fetch the full matching set (capped, e.g. LIMIT 2000),
   filter, then slice the page in memory; `total` = filtered length, not the DB
   `count`. DB-level `range`+`count` is invalid once you post-filter.

General rule: when AI reviewers flag a finding, treat it as probably-right and
re-derive it yourself rather than defending — two of the findings here were real
P1 bugs, not nitpicks. Also strip internal-only fields (like `details`) from the
API response after using them for filtering.

## Dry-running the reconcile when the worktree has no Python deps

To preview how many items a reconcile pass would close WITHOUT installing
anything: don't fight Homebrew Python (PEP 668 blocks global pip, and a throwaway
venv may get denied). Instead run the predicate logic directly as SQL against the
target DB — it's the same rule the script encodes. Workflow proven this session:

1. Symlink the staging env into the worktree so creds are present:
   `ln -sf /path/to/menu-manager-sdk/.env.staging <worktree>/menu-manager-sdk/.env.staging`
2. Source it and find the psql-usable URL (staging often exposes `SUPABASE_DB_URL`,
   distinct from prod's project ref — sanity-check the host so you're not hitting prod):
   `set -a; source .env.staging; set +a` then `psql "$SUPABASE_DB_URL" -tAc "..."`.
3. Run the per-type would-close counts as a single `UNION ALL` (sku_data / sku_link /
   recipe_quality / suspicious_quantity_increase each as a `NOT EXISTS(entity) OR
   EXISTS(condition-now-met)` count). `unit_conversion` needs per-row `details.problem`
   parsing, so note it's excluded from the SQL preview (the Python script covers it).
   Report total closed + per-type breakdown as a tight TL;DR.

## Pitfall: an outer exception handler is DEAD if an inner catch swallows the error

When adding a targeted handler (e.g. "skip the dish on FK 23503") in an OUTER loop,
verify the exception actually PROPAGATES to it. This session's first attempt was dead
code: the per-row upsert inside `process_dish` had its own `except Exception` that
logged and continued WITHOUT re-raising, so the FK violation never reached the outer
worker-loop handler — the dish was marked succeeded with a missing child cost that
then propagated to parents. Two AI reviewers caught it. FIX: re-raise the targeted
error class from the INNER catch (`if "23503" in str(e) or "violates foreign key" in
str(e): raise`) so the outer skip-and-continue actually fires; keep logging+continue
for the non-targeted errors. General rule: a broad inner `except Exception` upstream of
your handler silently neuters it — trace the full propagation path before assuming a
new outer try/except does anything.

## Judgment-type "entity gone → close" is SAFE — don't over-engineer a re-check

For judgment types (`recipe_quality`, `suspicious_quantity_increase`) the predicate
closes on "entity row deleted." A tempting worry: a recipe row id can vanish for TWO
reasons — (a) the dish was truly deleted, or (b) the recipe was edited/RE-UPLOADED
(the importer deletes old rows and inserts new ones with new ids). In case (b) the
recipe still exists under a new id, so closing on the old id "loses" the issue. This
session I started tightening the predicate to re-check the flagged concern in the
new rows when the parent dish still exists — then the user pointed out it's
UNNECESSARY, and they were right. Why the simple "entity gone → close" is correct:

- A re-upload RE-TRIGGERS the review loop. `run_daily_dish_review.py` selects the
  top-N dishes by sales, then EXCLUDES any dish with an open issue seen in the last
  `OPEN_ISSUE_SKIP_DAYS` (=7). So a dish with a lingering open issue is BLOCKED from
  re-review; closing the stale issue is precisely what UNBLOCKS it. Next run, if the
  problem is still present in the new rows, a FRESH issue is created (pointing at the
  new row id). If the problem is gone, none is.
- So the flow is self-correcting: deleted → stays closed; re-uploaded-and-still-broken
  → re-flagged automatically. Closing on "old row id gone" is right BECAUSE the
  re-review re-derives the issue. Don't add a parent-scoped re-check for judgment
  types — that's the kind of speculative complexity to avoid.
- The ONE honest caveat to state: re-flagging only happens if the dish is in the
  reviewed set (top-N by sales). A low-selling re-uploaded dish that stays broken may
  not get re-reviewed promptly. For the money-makers (top dishes — what matters for
  food cost) the loop is airtight. Note this caveat; don't let it push you into
  over-engineering the common case.

General lesson: before scoping a judgment-type predicate tighter, check whether the
UPSTREAM emitter re-creates the item on the next cycle. If it does, the simple
existence check is correct and a re-check is redundant work. The contrast with
`sku_link` (which genuinely NEEDS parent-scoping, above) is the point: parent-scope
the predicate when a loose check FALSELY resolves; keep it simple when the emitter
will re-flag a still-broken item on its own.

## Repo split caveat

The CREATE-side (review workers that emit issues) and the read-time filter can live
in DIFFERENT repos (here: pathway-agents emits, pathway-web serves `/issues`). The
backend predicate + reconcile go in the emitter repo; the read-time filter is a
follow-up PR in the web repo that imports the same predicate. Say so plainly — don't
pretend one PR covered both repos.
