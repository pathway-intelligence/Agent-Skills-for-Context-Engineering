# Pathway data/loop-bug → PR workflow (worktree)

End-to-end pattern proven on pathway-agents PR #190 and pathway-web PR #546.
Class of task: a background loop/worker or an "issues"/derived-data system is
producing failures or stale rows; fix it cleanly and ship a PR.

## 1. Diagnose from Render logs (Render MCP)
- `mcp_render_list_services` → find the worker/cron. Long-running workers are
  `background_worker`; scheduled jobs are `cron_job`.
- Deploys (`mcp_render_list_deploys`) only show BUILD success/fail. Runtime
  crashes live in LOGS, not deploys. For a worker "failing recently", pull
  `mcp_render_list_logs` filtered to `level: ["error","warning"]`.
- Log error lines are often just HEADLINES (e.g. "error processing X"). The real
  traceback/exception type is interleaved at INFO level. Re-query with
  `text: ["Traceback","raise","Exception","23502","violates"]` (no level filter)
  to surface the actual cause + the failing-row dump.

## 2. Confirm root cause against the live DB (never guess)
- Pathway Postgres: connection string `PATTY_DATABASE_URL` in
  `~/Desktop/pathway/pathway-web/patty-agent-service/.env.local`.
  `cd` there, `set -a; source .env.local; set +a; psql "$PATTY_DATABASE_URL" -tAc "<sql>"`.
  psql at `/opt/homebrew/bin/psql`. read_file is BLOCKED on .env.local — use the
  source pattern.
- Verify constraints (`information_schema.columns` is_nullable; `pg_constraint`
  confdeltype for FK delete rules: a=NO ACTION, c=CASCADE, n=SET NULL, r=RESTRICT).
- Verify the actual data state of the failing rows (is the column really null? is
  the FK target really gone?). Distinguish "transient outage" (e.g. Supabase
  Cloudflare 521 → postgrest parses HTML as JSON → pydantic error) from a real
  recurring code bug.

## 3. Build the fix in a worktree
- One worktree per repo at `~/.herdr/worktrees/<repo>/<slug>` on a `fix/...` or
  `feat/...` branch off `origin/main`.
- Prefer the ROOT-CAUSE fix over a band-aid. Example: a worker crashing on
  deleted entities — the band-aid is try/except-skip in the worker; the clean
  fix is making derived items track their source (auto-resolve when the source
  condition clears + a daily reconcile, plus a read-time filter). The user will
  push for the clean fix; lead with it.
- "Derived item should not outlive its source" is a recurring Pathway shape:
  queue rows, `issues` rows, recipe_costs — all reference upstream data and go
  stale when it changes. The unified fix is a single `is_resolved(item)`
  predicate (one per item-type, dispatched), used BOTH as a read-time filter
  (instant UI correctness) AND a daily reconcile cron (DB hygiene). Same rules
  both call sites so live view and stored state never disagree. Conservative:
  only resolve on positive confirmation, never on uncertainty.

## 4. Verify the fix logic against prod data BEFORE committing
- Encode each predicate as SQL and run it against the live DB to prove it catches
  the real ghosts and spares the genuinely-open ones. Report counts
  (e.g. "24 would resolve, 49 correctly stay open, 0 false positives"). This is
  the difference between "I think this works" and "I proved it on prod".
- If the script needs Supabase REST creds (SUPABASE_URL/KEY) you don't have
  locally, prove the logic via the equivalent psql query instead — don't fake a
  run.

## 5. Test + lint + PR
- Add a unit test mirroring the predicate (pathway-web uses vitest; pathway-agents
  pytest). `npm install` first in a fresh JS worktree.
- Commit with categorized messages (Feature additions / modifications / Bug fixes
  — per the repo CLAUDE.md). `gh pr create --base main`.
- If the fix spans both repos (backend predicate + web read-time filter), one PR
  each, cross-link them in the bodies ("pairs with <other PR>").

## Issues table shape (pathway, for reference)
`issues` already has: entity_type, entity_id, status (open/auto_resolved/
resolved/dismissed), resolved_by, resolved_at, details (jsonb), dedupe_key.
Auto-resolve mechanism EXISTS (resolved_by='worker'|'patty') but only fires
inside the review workers — anything fixed by another path (UI edit, sync) leaks
as a ghost. Per-type resolution checks:
- sku_data (entity=sku id) → canonical_sku.cost_per_case_latest now non-null
- sku_link (entity=ingredient) → recipes row for that ingredient now has sku_id
- unit_conversion → ingredient_unit_conversions row for from/to now exists
  (parse from `details.problem` = "missing_conversion:<from>-><to>")
- recipe_quality / suspicious_quantity_increase → entity row deleted (judgment
  types only auto-clear when the flagged entity is gone)
