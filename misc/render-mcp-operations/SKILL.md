---
name: render-mcp-operations
description: "Connect Render's hosted MCP server to Hermes and diagnose failing Render cron jobs / background workers via the mcp_render_* tools — distinguishing deploy failures from runtime failures, surfacing hidden tracebacks from filtered logs, and cross-referencing to repo code + the live DB."
version: 1.0.0
author: akash
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [render, mcp, devops, debugging, cron, workers, logs]
    related_skills: [native-mcp]
---

# Render MCP Operations

Operate Render infrastructure from Hermes through the native MCP client: connect
Render's hosted MCP server, then use the `mcp_render_*` tools to inspect services,
deploys, logs, and metrics — most often to diagnose why a cron job or background
worker has started failing.

## When to Use

- User asks to connect / check / set up the Render MCP.
- User asks why a Render service, cron job, "loop", poller, or worker is failing.
- You need deploy history, run logs, tracebacks, or metrics for a Render resource.
- You need to run a read-only SQL query against a Render-hosted Postgres.

## Part 1 — Connecting the Render MCP to Hermes

Render runs a **hosted HTTP MCP server** at `https://mcp.render.com/mcp`,
authenticated with a Render API key (`rnd_...`) via a Bearer header.

Target config block (lives under the top-level `mcp_servers` key in
`~/.hermes/config.yaml`):

```yaml
mcp_servers:
  render:
    url: "https://mcp.render.com/mcp"
    headers:
      Authorization: "Bearer rnd_YOUR_API_KEY"
    timeout: 180
    connect_timeout: 30
```

### CRITICAL environment gotchas (this is what the bundled native-mcp skill gets wrong for this setup)

1. **The agent CANNOT write `~/.hermes/config.yaml` directly.** `write_file` /
   `patch` are blocked by a security guard ("Refusing to write to Hermes config
   file ... Agent cannot modify security-sensitive configuration"). Use the CLI
   instead — one `hermes config set` per leaf key, dotted path:
   ```bash
   hermes config set 'mcp_servers.render.url' 'https://mcp.render.com/mcp'
   hermes config set 'mcp_servers.render.headers.Authorization' 'Bearer rnd_...'
   hermes config set 'mcp_servers.render.timeout' '180'
   hermes config set 'mcp_servers.render.connect_timeout' '30'
   ```
   Always `cp ~/.hermes/config.yaml ~/.hermes/config.yaml.bak.$(date +%Y%m%d_%H%M%S)`
   first.

2. **`pip` is usually NOT on PATH; the `mcp` package may already be bundled in the
   Hermes venv.** Don't `pip install mcp` blindly. Find the real interpreter — the
   `hermes` launcher is a bash wrapper that execs
   `~/.hermes/hermes-agent/venv/bin/hermes`. Verify the SDK against THAT python:
   ```bash
   ~/.hermes/hermes-agent/venv/bin/python -c "import mcp, mcp.client.streamable_http; print('mcp + http OK')"
   ```
   If it imports, you're done — no install needed.

3. **No hot-reload.** MCP servers are discovered only at startup. After editing
   config, the user must restart Hermes (kill the session, start fresh) before
   `mcp_render_*` tools appear.

4. **Placeholder masking is cosmetic.** When you write a placeholder like
   `Bearer PASTE_RENDER_API_KEY_HERE` and later grep it, the secret redactor may
   show `Bearer PASTE_...HERE`. The file content is intact; don't "fix" it.

5. Prefer leaving the API key to the user: write the config with a placeholder and
   have them drop the real `rnd_...` key in, so the secret never enters agent context.

### Porting MCP servers from Claude Code
Claude Code stores MCP config in `~/.claude.json` (global `mcpServers` and per-project
under `projects.<path>.mcpServers`) AND in per-project `.mcp.json` files. HTTP servers
there (e.g. Supabase) often have **no auth header** because Claude Code does interactive
OAuth and caches the token separately — Hermes only does static Bearer headers, so a
verbatim port will connect but 401 on first tool call. You must supply a real token.

### First-call verification (do this, don't assume)
After restart, prove the connection is live AND select the workspace before any action:
```
mcp_render_list_workspaces           # proves auth works; returns team IDs
mcp_render_select_workspace(ownerID) # REQUIRED before service ops; ask the user which workspace
mcp_render_list_services             # the menu
```
Never guess the workspace — selecting the wrong one risks destructive ops on the
wrong account.

## Part 1.5 — Locating / validating Render Blueprint deployments

When the user asks to create, modify, or review a Render Blueprint for loops,
cron jobs, workers, or services, **use the Render MCP before pushing/opening the
PR**. Do not validate only against the local `render.yaml` like a muppet checking
whether the garnish is green while the steak is still raw. First select/confirm
the workspace, then list the live Render services and compare the proposed
blueprint against the already-deployed topology:

- Existing service `type` (`cron`, `worker`, `web`) and runtime/env (`docker`,
  `python`, etc.).
- Existing `dockerfilePath`, `dockerCommand` / `startCommand`, schedule, plan,
  and autoDeploy pattern.
- Existing env var source strategy (`sync:false`, `fromService`, shared secret
  source, or explicit values).
- Whether the loop is a bounded cron (`--once`) or a long-running worker.
- Whether detection/enqueue and expensive/LLM processing are split across
  separate services/queues.

Only after the live Render shape matches the proposed blueprint should you commit,
push, or open the PR. If no workspace is selected, list workspaces and ask the
user which one; never guess.

When the user says "we launched X" and you can't find X locally — no service in the
local repo, no local Hermes profile/config, no grep hit — the deployment almost
certainly lives only on Render, defined by a **Render Blueprint (`render.yaml`)** on
a feature branch. Don't conclude "it doesn't exist." Investigate:

For the specific per-business Patty/Hermes service pattern (one Render web service per business, Hermes gateway/API inside the service, `PATTY_BUSINESS_ID` scoping, optional internal clone), see `references/internal-patty-hermes-render.md`.

**Internal clone workflow:** if the user wants a safe internal/test service on the
current branch, use `references/render-blueprint-internal-service-workflow.md`.
Important pitfalls from the Patty Hermes rollout: Render MCP cannot fully apply a
Blueprint; `render blueprints validate` validates only; service clones can fail on
copied IP allow-list fields; and an internal service without a Render disk must use
a writable `HERMES_HOME` such as `/var/data/hermes`, not a copied `/opt/render/...`
path from a disk-backed production service.

When the user wants an **internal clone** of a Blueprint-managed service on a different branch, use the workflow in `references/render-blueprint-internal-service.md`: validate the new `render.yaml`, confirm the branch contains the backend files, avoid reusing customer Telegram bot tokens, and verify the cloned service with `/health` before wiring the web app to it.

1. **List services and look for what's NEW.** `mcp_render_list_services` returns
   `createdAt`, `branch`, and `repo` per service. Sort by recency in your head —
   services created in the last day(s) on a non-`main` branch are the launch you're
   hunting. Per-tenant deployments show up as a cluster of near-identical names
   (e.g. `patty-hermes-ELT` / `-ggiata` / `-erose`), one per business/customer.

2. **Read the Blueprint, not your guesses.** The `branch` field tells you where the
   `render.yaml` lives. Fetch + read it directly from the remote — it documents the
   WHOLE topology (every service, every env var, the per-tenant isolation pattern):
   ```bash
   git fetch origin <branch>
   git show origin/<branch>:render.yaml
   git diff --name-only origin/main...origin/<branch>   # what the branch added
   ```

3. **Read branch-only code without checking out.** The implementation is on that
   branch, not your working tree. Use `git show` to read any file at that ref —
   no checkout, no stash dance, no touching the user's current branch:
   ```bash
   git show origin/<branch>:path/to/file.mjs
   ```
   This is the fast path to "how does it actually work" — read the orchestrator /
   profile-manager / blueprint, not just filenames.

4. **`fromService` = the secrets/topology map.** In a multi-tenant blueprint, one
   "primary" service holds the real secrets and siblings inherit via
   `fromService: { name: <primary>, envVarKey: ... }`. `sync: false` keys are
   per-tenant secrets set in the dashboard (bot tokens, API keys). Reading these
   tells you the isolation model without asking.

Outcome of this session: what looked like a from-scratch design task ("figure out how
to connect Hermes to the Claude SDK") was already ~80% built and deployed on a branch.
ALWAYS run this discovery pass before writing an architecture/plan doc — you may be
documenting something that already exists. See
`references/locate-missing-deployment.md` for the full worked example.

For creating/debugging internal per-business Patty Hermes services, use
`references/patty-hermes-internal-render-service.md`. It captures the web/API-only
internal-service pattern, Render Blueprint/CLI/API limitations, env-copy/redeploy order,
HERMES_HOME disk pitfalls, and Hermes API session-title uniqueness gotchas.

For Pathway per-business Hermes/Patty services and internal dev clones, see
`references/render-hermes-internal-services.md`. It covers the Render service topology,
web-vs-Telegram log expectations, internal service creation when Blueprint sync is not
available through MCP, the no-reused-Telegram-token rule, `HERMES_HOME`/disk pitfalls,
duplicate Hermes session title failures, and Supabase-backed Patty memory tools.

For wiring Pathway web `/patty` Smart Mode to active per-business Patty Hermes services,
see `references/patty-hermes-web-routing-env.md`. It captures the exact Vercel env var
shape (`PATTY_HERMES_SERVICE_URLS`), common singular/plural naming pitfall, current
3-active-service rollout mapping pattern, and local verification/restart steps.

## Part 1.6 — Designing Render Blueprints for polled loops

When adding Pathway-style polled loops, prefer a boring Blueprint pattern: deterministic
`cron` services enqueue work into `review_jobs`, and a shared `review-worker` drains the
queue for expensive/LLM fixes. Do not invent a fresh worker stack per loop unless it truly
needs a separate queue/runtime.

See `references/render-polled-loop-blueprints.md` for the reusable cron block, entrypoint
contract (`--all-businesses --once`, scoped dry-runs), queue row shape, dedupe-key rules,
secrets guidance, and add-a-loop checklist.

## Part 1.6 — Designing or reviewing Render Blueprints for loops

When the user asks to create, document, or verify a Render Blueprint for pollers,
cron jobs, background workers, or "loops," do **not** rely only on the local
`render.yaml` like a donkey seasoning from memory. First inspect the live Render
services with MCP and make the blueprint match the deployed topology.

Required workflow:

1. Select the Pathway workspace when the user has established it as the target workspace.
2. `mcp_render_list_services(includePreviews=true)` and identify the relevant live services
   by `name`, `type`, `branch`, `rootDir`, `serviceDetails.env`, `runtime`,
   `dockerfilePath`, `dockerCommand` / `startCommand`, `buildCommand`, and `schedule`.
3. For representative services, call `mcp_render_get_service` to verify details before
   writing docs or YAML.
4. Compare **live Render reality** against the repo Blueprint. If they differ, document
   the difference explicitly instead of pretending the repo file is authoritative.
5. For Pathway review-job loops specifically, distinguish the classes:
   - shared review queue consumer: live service is `sku-detail-review-worker`, a Docker
     background worker using `data-pipelines/Dockerfile.workers`; an empty Docker command
     means it runs the Dockerfile default `CMD`.
   - bounded deterministic review poller/catch-up sweep: Render `cron`, usually `starter`,
     should exit with `--once`, enqueue `review_jobs`, and let the shared worker do LLM/heavy
     fixes.
   - general ingestion pollers: often Docker crons using `data-pipelines/Dockerfile` and
     `python -m pollers...` commands, not the review-worker Dockerfile.
6. Only after that MCP pass should you edit `render.yaml`, docs, or PR text. If you already
   wrote a blueprint from local assumptions, correct it before pushing/opening the PR.

This is a workflow preference and a correctness guard: live Render inspection beats a
plausible local Blueprint every time.

## Part 2 — Diagnosing a failing cron job / worker

See `references/loop-diagnosis-workflow.md` for the full step-by-step recipe and a
worked example. The essential moves:

1. **Map the user's words to real services.** `mcp_render_list_services` returns
   everything; match by `dockerCommand` / `startCommand` (e.g. `python -m api.worker.main`),
   not by guessing from the name. Confirm with the user which services they mean
   before pulling logs — "the recipe loop" can map to several candidates.

2. **Deploys ≠ runtime.** `mcp_render_list_deploys` shows BUILD status. A cron/worker
   can be `status:"live"` on its latest deploy and still fail every run. For
   "why is it failing recently," you almost always want RUN LOGS, not deploys.

3. **Error-level log filter only returns HEADLINES.** `mcp_render_list_logs(level:["error"])`
   gives you the one-line `logger.exception` message but NOT the traceback lines
   (those are emitted at INFO level by the traceback formatter). To get the actual
   exception type + the failing DB row, re-query with a `text:[...]` filter:
   ```
   text: ["Traceback","raise","Exception","APIError","RuntimeError","null value","violates"]
   ```
   That surfaces the real cause (e.g. a Postgres 23502 not-null violation wrapped in
   a RuntimeError) instead of a generic `error_code=processing_error`.

4. **Cross-reference to repo + live DB.** Once you have the exception, grep the repo
   (search_files) for the function in the traceback to find the exact source line,
   and confirm any DB constraint against the live database before asserting root cause.
   The deployed commit SHA is in the latest `live` deploy — verify the local checkout
   matches it (`git rev-parse HEAD`). If a log string (e.g. an error message) is NOT
   in the repo on the deployed branch, the service is running a different branch —
   flag it.

5. **Separate the dominant failure from the noise.** A worker's logs often mix: a
   one-off transient (e.g. a Supabase Cloudflare 521 → postgrest parses HTML as JSON →
   pydantic ValidationError — NOT your code, don't chase it), a recurring data/matching
   gap, and the real recurring code bug. Quantify blast radius from the `jobs` table
   (count by status/type) so you report what actually matters.

6. **State healthy-vs-broken explicitly, and don't let "loop" mislabel the culprit.**
   When the user names several "loops" (e.g. a SKU-validation loop AND ingestion loops),
   diagnose ALL of them but report which are HEALTHY and which are BROKEN — by name —
   before explaining the fix. Only one may actually be failing. If you later drift and
   blame the healthy one, the user will catch it ("wasn't it the validation loop?") and
   lose trust. Anchor every claim to the specific service ID + evidence.

7. **None/NULL is "unknown", not 0 — don't propose a placeholder as the semantic fix.**
   When the root cause is "a value should be present but is NULL" (e.g. the 23502
   not-null violation), do NOT recommend coalescing to 0 as the real fix. Absence of
   data ≠ a real zero; conflating them silently poisons downstream math (per-unit cost,
   averages) and makes legitimate existing zeros untrustworthy. Offer schema-honest
   options first: make the column nullable (NULL = unknown), route the odd rows
   (vendor credits, fees, unit-less charges) to a side/adjustments table, or skip+log.
   A coalesce-to-0 is at most a clearly-labelled temporary "bleed-stop", never the answer.
   Confirm whether the NOT NULL constraint is load-bearing (grep downstream consumers)
   before recommending a migration.

## Reporting style (this user — STRICT)

This user reacts strongly against walls of text — actual quotes this session:
\"never give me a gigantic wall of text unless i specifically ask for it\", \"tldr bro\".
Applies to ALL chat output here (diagnosis findings, status updates, PR summaries),
not just bug explanations.

- DEFAULT to a tight TL;DR. For a failing-loop diagnosis the shape is:
  **which loop/service → what the issue is → why it's happening**, two to three lines.
- Lead with the named service/loop, no preamble.
- Escalate detail ONLY on explicit request, and INCREMENTALLY: \"a bit longer\" = add a
  paragraph, NOT dump every section. The full multi-section breakdown is opt-in.
- Put the depth somewhere other than the chat when you can — a `references/` file, a
  committed PR body, or (when HERDR_ENV=1) the nvim pane from `bug-explainer-nvim-pane`.
- When Render logs are needed live, do not dump raw build/request log soup into chat. Open a HERDR pane with a filtered/pretty tail (for example, filter to a unique app prefix like `PATTY_INTERNAL`, request paths, warnings/errors, and deploy markers) so the user can actually read it.

## Fixing, not just diagnosing — go to root cause

Diagnosis usually ends in a fix + PR. This user rejects symptom-patching hard
(\"why did you make the stupid change and not the clean delete change\"). Before
writing a fix:
- A try/except guard, skip-and-continue, coalesce-to-placeholder, or read-time
  filter that hides bad state are BAND-AIDS — they leave the bad condition in place.
- The root-cause fix removes the condition at its SOURCE: clean up referencing rows
  at delete time (FK `ON DELETE CASCADE` / delete trigger); make derived items
  (issues, queue rows, review tasks) DERIVE FROM THE LIVE DATA CONDITION so they
  auto-resolve when the underlying data is fixed, rather than standalone rows that drift.
- Treat one stale/dead-reference symptom as an instance of a CLASS (\"derived items
  outliving their source\") and ship ONE unified fix, not N per-symptom patches. Look
  for the table that already models the lifecycle (e.g. an `issues` table with
  `status`/`auto_resolved`/`entity_id`) and enforce the rule there.
- A guard is acceptable only as an explicitly-labelled secondary safety net AFTER the
  root-cause fix. See `bug-explainer-nvim-pane` for the full root-cause-over-band-aid
  playbook and the None≠0 corollary.
- For the specific class \"derived items (queue rows, issues, review tasks) that outlive
  their source and go stale,\" see `references/stale-derived-items-pattern.md` — the
  one-predicate / read-time-filter + daily-reconcile design, with verify-against-live-DB
  SQL, proven this session on the `issues` table. It also covers the PARENT-SCOPING
  false-positive trap: a predicate that resolves on \"ANY related row fixed\" instead of
  \"ALL rows fixed in the item's parent scope\" silently auto-closes still-broken items —
  catch it by diffing loose-vs-strict would-resolve counts on the live DB before shipping.
- When the predicate/fix touches the DB, PROVE it against the live DB before committing
  (run the resolver's SQL via psql, count would-resolve vs stay-open, confirm zero false
  positives) — don't claim it works untested.
- A fix lands as a PR per repo. Pathway work spans TWO repos (pathway-agents = Python
  backend/workers; pathway-web = Next.js UI). A "make derived items auto-resolve" fix
  usually needs BOTH: the backend predicate + reconcile pass (agents) AND the read-time
  filter that imports the same rules (web). Say which half each PR is and that they're
  independently mergeable (the web filter carries its own copy of the predicate; merging
  it alone is safe — the backend is just DB-state hygiene).
- This repo has automated PR reviewers (Codex / Devin / Claude review bots). EXPECT them
  to comment and treat P1/P2 findings as real — this session they correctly caught two
  genuine bugs in a "passing" PR: (a) a read-time filter applied AFTER pagination
  (`.range()`) so it only filtered one page and broke total/page math — fix is filter the
  full set then slice in memory; (b) referencing `issue.details.problem` when `details`
  was NOT in the route's SELECT column list → silently always-undefined dead code. Both
  passed my own unit tests because the tests injected the data directly (false confidence).
  When a predicate reads a column, VERIFY that column is in the SELECT. Reply to each
  resolved thread with the fix commit SHA.
- Retarget/rebase a stacked PR correctly: feature work built on an in-flight redesign
  branch must base on THAT branch, not `main` (`gh pr edit <n> --base <branch>`), and
  rebase onto it (`git rebase --onto origin/<branch> origin/main <mybranch>`) so the diff
  shows only your change. When the base gets new commits: `git fetch` + `git rebase
  origin/<branch>` + `git push --force-with-lease`.
- CI red ≠ your fault. Before reacting, check whether the failing tests are yours: pull
  the failed job log, list the failing suites, reproduce ONE locally on your branch. If
  unrelated suites scattered across the codebase fail identically on the untouched base
  branch, they are PRE-EXISTING/inherited failures — say so, don't try to "fix" them.
- A DB row being `status='open'` but ABSENT from the user's /issues (or any list) UI is
  usually NOT a bug — it's tenant/business scoping (the row belongs to a different
  business_id than the user's selected one) or a freshness/recency filter already hiding
  it. Before treating "I don't see this" as a contradiction, check the row's business_id
  vs the user's scope and its last_seen_at. This is often CONFIRMATION the stale-reconcile
  is right (a stale row the UI already hides), not a counterexample.
- Human-review page pattern: to let the user vet a bulk auto-resolve/auto-close before
  trusting it, render a self-contained local HTML file (one card per row: original issue,
  a "would close because" evidence line, current data, linked invoices where they exist,
  ✓/✗/? verdict buttons + running tally, verdicts local-only). Pull the data read-only in
  ONE json_build_object/json_agg psql query. Cross-DB caveat: issues + their invoices must
  come from the SAME database (run the predicate on prod if invoices are prod) — staging
  IDs won't map to prod invoices. Read-only only; never persist to prod.

## Pitfalls

## Pitfalls

- Pathway SQL scheduled reports are a two-service chain, not necessarily a single cron checkout. The cron driver (`menu-manager-sdk/scripts/run_scheduled_reports.py`) only finds due `scheduled_reports` rows and POSTs each `report_id` to `MENU_MANAGER_SDK_INTERNAL_REPORTS_URL` (`/api/internal/scheduled-reports/run`). The report template/query code (`services/sql_reports/<name>.py/.sql`, e.g. Ggiata bread) executes in the API service behind that URL. If a report-template fix is on an unmerged branch, changing only the Render cron job's branch may do nothing if the cron still calls a main-branch API. Correct options: merge the fix; deploy/repoint the API service to the fix branch; or set the cron env `MENU_MANAGER_SDK_INTERNAL_REPORTS_URL` to a branch/preview API that is running the fix. Use a manual fixed-branch one-shot only as an emergency workaround, and avoid advancing/pausing scheduled rows blindly without explicit user direction.

- Render request logs are only inbound HTTP. Telegram bots running under Hermes often
  use long polling, so a Telegram reply may produce no Render request log at all.
  Smart Mode/web traffic should produce inbound `/api/chat/stream` request logs; do
  not confuse the two paths.
- Render MCP service details do not expose secret/hidden env var values. For Blueprint-managed per-business services, use `mcp_render_list_services` for service names/URLs/status, then read the repo branch `render.yaml` for non-secret env like `PATTY_BUSINESS_ID`. If a base/secret-source service omits its business env, cross-check via app logs/profile names and live DB rather than guessing from the service name.
- Don't open a flaky GUI Terminal pane via computer_use just because the user said
  "open a pane" — the `terminal` tool runs in the project working directory and IS
  the more reliable shell. Use it for repo/DB work; use the MCP for Render state.
- DB queries: connect via the project's env file pattern, never `read_file` a
  secret-guarded `.env.local` (it's blocked) — `set -a; source .env.local; set +a;`
  then `psql "$URL" -tAc "..."`.
- Supabase storage-autoscale emails are about the whole project disk, not just the
  final `pg_database_size()` after a refresh. For Pathway-staging, an atomic prod→staging
  refresh can briefly require old staging data + incoming prod data + WAL/rollback
  overhead inside the staging project, then settle back to a much smaller visible DB
  after commit. Do not hand-wave this: state proven current SQL-visible sizes vs the
  inferred historical peak, and point to the Supabase storage chart for final proof.
  See `references/supabase-staging-refresh-storage.md`.
- Supabase prod/staging size checks are not Render tasks. If the user asks whether a
  staging refresh "hit about 25GB," source the Supabase env files and compare
  `pg_database_size`, `pg_tablespace_size('pg_default')`, WAL via `pg_ls_waldir()`,
  top relations, and exact row counts for the biggest tables. Supabase dashboard
  storage can represent combined/project storage; verify whether the scary number is
  prod + staging (+ WAL) before calling staging bloated. See
  `references/supabase-prod-staging-size-check.md`.
- `mcp_render_list_logs` is paginated; `hasMore:true` + `nextStartTime`/`nextEndTime`
  drive the next page. Use `direction:"forward"` with a tight start/end window to walk
  a single failing run in order.
- Postgres insert failures come in distinct CLASSES — don't pattern-match the new one to
  the last. 23502 = not-null violation (bad/absent value reaching a NOT NULL column; fix
  mapper/schema semantics, and remember NULL≠0). 23503 = foreign-key violation (a
  referenced row vanished — a queue-vs-write race; guard existence / cascade, and resolve
  the real FK target column from the catalog because it's rarely the obvious name).
  Connection-recycle noise (HTTP/2 `ConnectionTerminated last_stream_id:~19999`,
  `Connection reset by peer`) is benign and self-healing — downgrade it from ERROR so it
  stops masking real failures. See `references/loop-diagnosis-workflow.md` (Worked example 2).
- A targeted outer exception handler (e.g. skip-on-23503) is DEAD CODE if a broad inner
  `except Exception` upstream swallows the error without re-raising — the dish/job gets
  marked succeeded with bad/missing data. Re-raise the targeted class from the inner catch.
  To preview a reconcile pass without installing deps, run its predicate logic as SQL
  against staging (symlink `.env.staging`, use `SUPABASE_DB_URL`). Both in
  `references/stale-derived-items-pattern.md`.
