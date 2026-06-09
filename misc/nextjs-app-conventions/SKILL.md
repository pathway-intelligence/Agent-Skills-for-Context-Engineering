---
name: nextjs-app-conventions
description: Next.js App Router file-location and config conventions that fail SILENTLY when violated — instrumentation files, middleware, env loading, special files — PLUS stale enum/allow-list constants and Pathway UI placement conventions that silently hurt product clarity. Use when debugging "this code never runs / never initializes / events never fire" OR "rows exist in the DB but the page shows nothing" in a Next.js app (especially the Pathway pathway-web / my-app project). See references/pathway-reports-ui-actions.md for `/reports` section-owned action placement. The defining symptom of these bugs is no error and no warning — the feature just silently does nothing.
---

# Next.js App Router conventions (silent-failure gotchas)

Next.js has a class of "special files" whose BEHAVIOR depends entirely on their
LOCATION. Put them in the wrong directory and Next.js does not error — it
silently ignores the file. The code looks correct, the import resolves, builds
pass, and the feature just never runs. This is the hardest class of Next.js bug
to spot because every individual piece looks right.

When investigating "X never initializes / events never fire / this never runs",
suspect file LOCATION before suspecting the code itself.

## The #1 gotcha: special files must live inside `src/` when `src/` is used

If a project keeps its app under `src/` (i.e. `src/app/...` exists), then
Next.js special files MUST also live under `src/`:

  - `src/instrumentation-client.js`   (client-side init, Next 15.3+)
  - `src/instrumentation.js`          (server/edge init)
  - `src/middleware.js` / `src/middleware.ts`

A copy at the **project root** (alongside `package.json`) is SILENTLY IGNORED
when `src/` exists. No error, no warning. The init code never runs.

This bit the Pathway `pathway-web/my-app` PostHog setup: `instrumentation-client.js`
sat at `my-app/` root while the app lived in `my-app/src/app`. Result: `posthog.init()`
never executed, so client-side capture never happened AND every downstream
`posthog.identify()` / `posthog.group()` call no-opped against an uninitialized
client. Only server-side `posthog-node` events (in API routes) reached PostHog.

Fix is a one-line move, no code change:
  `git mv instrumentation-client.js src/instrumentation-client.js`

### Diagnostic checklist for "client SDK never initializes"
1. Where is the app? `ls -d src/app app 2>/dev/null` — if `src/app`, the project uses `src/`.
2. Where is the special file? `ls instrumentation-client.js src/instrumentation-client.js` — it must be under `src/`.
3. Is the framework version high enough? `instrumentation-client.js` needs Next **15.3+**. Below that it's ignored regardless of location.
4. Are the public env vars set AND named with the `NEXT_PUBLIC_` prefix? Client code only sees `NEXT_PUBLIC_*`. A var without the prefix is `undefined` in the browser.
5. After moving any instrumentation/middleware file, **restart the dev server** — Next scans for these files at startup, not on hot reload.
6. Verify the fix WITHOUT a browser if the browser tool hangs (the PostHog/landing routes keep network connections open, so browser_navigate can time out on network-idle). Use `curl` against the running dev server instead:
   - `curl -s http://localhost:PORT/login | grep -o 'instrumentation-client[^"]*'` — the served HTML should now reference the bundled `instrumentation-client_*.js`. If the file was in the wrong place, this bundle was absent; its presence after the move is the smoking-gun proof Next picked it up.
   - `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:PORT/ingest/static/array.js` — confirms the PostHog reverse-proxy rewrite works end-to-end (expect 200).
   Check the dev log for `✓ Compiled /login` to confirm the route built rather than the request hanging on a heavy route.

## Gotcha: `next dev --turbopack` produces EMPTY captured output for ~60s+

When you start `next dev --turbopack` as a BACKGROUND process, the captured
stdout can stay completely empty for a minute or more — `process(action=poll/log)`
shows `total_lines: 0` even though the server is fully up and serving. Turbopack
buffers its startup banner ("Ready in ...", "Local: http://localhost:3000") and
does not flush it to a piped/non-TTY stdout promptly. Empty log output is NOT
evidence of a hung, crashed, or misconfigured server.

Do NOT chase phantom causes from the silence. In one session this empty output
led to wrongly suspecting (a) missing `node_modules` and (b) a port collision —
both red herrings; the server was listening and returning 200 the whole time.

VERIFY WITH CURL, NOT LOG SCRAPING. The proof a dev server is alive is an HTTP
response, not a log line:
  `curl -s -o /dev/null -w "HTTP %{http_code} in %{time_total}s\n" http://localhost:3000`
  → `HTTP 200` means cooked and serving, regardless of empty captured logs.

Also confirm the process actually bound a port (Turbopack auto-increments to
3001, 3002… if 3000 is taken, and only the buffered banner would tell you which):
  `lsof -iTCP:3000-3010 -sTCP:LISTEN -nP` — find the `next-server` PID and its port.

Note `search_files(target='files')` does NOT descend into `node_modules`, so a
zero-result search for `node_modules` there does not mean deps are missing —
check with `ls -d node_modules` / `ls node_modules/.bin/next` instead.

## Gotcha: client components are not proven by server HTML curl

For App Router client components (`"use client"`), `curl http://localhost:PORT/route` often will NOT contain the user-facing text rendered after hydration. Do not treat a missing string in server HTML as proof the UI change failed — that is raw reasoning. Verify with a browser/DOM tool when possible. If browser automation is unavailable or page lifecycle waits hang, use a deterministic fallback:

1. Prove the correct dev server/worktree is serving the route with HTTP status and process cwd/port checks.
2. Run the relevant component/unit tests and `npm run build`.
3. Search the built/dev `.next` chunks for the component wiring and expected client-only strings, e.g. the route chunk or `.next/static/chunks/...` containing the changed component, link label, imported child component, or key props.
4. Only then report browser automation as the blocker; do not keep editing the component based solely on absent server HTML.

This is especially useful for home/dashboard tiles that import client hooks and render after hydration. The compiled client chunk is not a visual QA replacement, but it is a valid smoke proof that the correct client code reached the served bundle when the browser tool is wedged.

## Gotcha: editing the wrong worktree / dev server / port makes correct UI fixes invisible

Pathway often has many `pathway-web` worktrees and several `next dev` servers running at once. If a UI fix compiles but the browser still shows old behavior, do NOT keep changing the code blindly. First prove which filesystem path and port the browser/dev server is actually using.

Durable pattern from `/home` missing location debugging: the correct filter removal was made in a fresh `feat/issues-ui` worktree, but the user was looking at a server running from another worktree (`migrate-recipe-issues/my-app`, port 3002). The symptom looked like "filter removal didn't work"; the root cause was "edited a different kitchen than the one serving dinner." Bloody classic.

Port 3000 is especially unsafe on this user's machine: local Hermes/bridge services may bind IPv4 `127.0.0.1:3000` while Next binds IPv6 `*:3000`, so curl/browser behavior can split by address family (`127.0.0.1` hits the bridge, `::1` hits Next). Do not default to 3000 for Pathway visual QA. Pick a clean high port (for example 3057+), verify with `lsof -nP -iTCP:<port> -sTCP:LISTEN`, run dev with `npm run dev -- --port <port>` in the visible HERDR pane, and report the exact URL. If debugging an existing 3000 complaint, check both `http://127.0.0.1:3000/...` and `http://[::1]:3000/...` before assuming the app is down.

### Diagnostic recipe for "I changed the UI but it still doesn't show"
1. List active Next servers and their cwd/ports:
   ```bash
   for p in $(pgrep -f 'next dev|next-server'); do
     echo "--- PID $p ---"
     ps -p "$p" -o pid,command=
     lsof -Pan -p "$p" -iTCP -sTCP:LISTEN 2>/dev/null || true
   done
   ```
2. Compare the running cwd/port to the file path you edited. If they differ, either edit the active worktree or restart dev from the edited worktree.
3. Search sibling worktrees for the old filter/constant before declaring the fix failed:
   `search_files(..., path="/Users/akash/.herdr/worktrees/pathway-web", pattern="the_old_code")`.
4. Only after cwd/port and source path match should you chase API data, auth scope, cache, or component state.

Pitfall: do not create a new worktree for a tiny UI patch unless the user asked for isolation. For live-debugging a page the user is viewing, prefer the active dev-server worktree or explicitly tell the user which port/worktree to run.

## Gotcha: stale enum/allow-list constant silently drops DB rows from the UI

A whole class of "feature shows nothing / rows never appear" bugs in pathway-web
is NOT a file-location problem at all — it's a hardcoded allow-list constant that
the database has outgrown. An API route filters rows by `column IN <CONSTANT_ARRAY>`,
the DB grows a new enum value that nobody added to the constant, and every row of
that value is silently filtered out before it reaches the client. No error, no
warning — same silent-no-op symptom, different root cause.

Concrete case (`/issues` page): `src/lib/issues.js` exports `ISSUE_TYPES`, and the
`/api/issues` route does `query.in("issue_type", issueTypes)`. The DB had 71 open
issues of type `suspicious_quantity_increase` (the "purchase/invoice" issues:
"Inventory increased without purchases: …") but that string was missing from
`ISSUE_TYPES`, so the page never displayed a single one. Fix is two lines in
`src/lib/issues.js`: add the value to the `ISSUE_TYPES` array AND a human label to
`ISSUE_TYPE_LABELS` (keep both in sync — they live in the same file).

### Diagnostic recipe for "rows exist but the page is empty"
Do NOT guess data vs code. Check BOTH, in order:
1. **What's actually in the DB?** Group by the filtered column to see every value:
   ```
   cd /Users/akash/Desktop/pathway/pathway-web/patty-agent-service
   set -a; source .env.local; set +a
   psql "$PATTY_DATABASE_URL" -tAc "SELECT issue_type, count(*) FROM issues GROUP BY issue_type ORDER BY count(*) DESC;"
   ```
   (Generalize: GROUP BY whatever column the route filters on.)
2. **What does the allow-list permit?** Read the constant the route filters against
   (`ISSUE_TYPES` in `src/lib/issues.js`, or the equivalent enum for the feature).
3. **Diff them.** Any DB value NOT in the constant is being silently dropped. That
   set is your missing data. If the DB has zero rows of the expected type, it's the
   opposite problem (nothing is generating them) — a pipeline/agent issue, not UI.

Before claiming "it's a data problem" or "it's a code problem", you must have run
step 1. The two conclusions are mutually exclusive and the fix differs completely.

Note: the entity that backs a dropped issue type may already be wired in the route
(e.g. `suspicious_quantity_increase` rows have `entity_type = inventory_snapshot`,
which `fetchInventorySnapshotMap` already resolves). So adding the type to the
allow-list is often the WHOLE fix — the rendering plumbing already exists.

## Other silent-failure conventions worth checking
- **Pathway topbar/navigation source of truth**: topbar desktop/mobile navigation and command-menu breadcrumbs are driven from `my-app/src/config/navigation.js` (`NAV_CATEGORIES`), not hardcoded in `TopNavigation`. For a request like "add `/reports` to Insights in the topbar," make the smallest change there: add `{ name: 'Reports', href: '/reports', staffAllowed: false }` under the `Insights` category. Then verify with targeted lint for `src/config/navigation.js`, full `npm run build`, and a `/reports` HTTP smoke if a dev server is running. Do not edit desktop and mobile nav separately like a donkey duplicating garnish.
- **Env-file precedence in `next dev`**: `.env.development.local` overrides `.env.local`. If a Pathway web worktree must run against prod, symlink BOTH `<worktree>/my-app/.env.local` and `<worktree>/my-app/.env.development.local` to the canonical prod env (`/Users/akash/Desktop/pathway/pathway-web/my-app/.env.local`) before `npm run dev`, then restart the dev server. Verify the startup banner includes `Environments: .env.development.local, .env.local`. If only `.env.local` points at prod while `.env.development.local` points at dev, the app still uses dev — sneaky bastard.
- **`NEXT_PUBLIC_` prefix**: only vars with this prefix are inlined into client bundles. Missing prefix = `undefined` in the browser, no error.
- **`.env.local` quoting**: Next's env loader strips surrounding quotes, so `KEY="value"` and `KEY=value` behave identically. Quoted values are NOT a bug — don't chase them.
- **`"use client"` placement**: must be the first line of the file (before imports) or the directive is ignored and the component stays a Server Component.
- **Special-file restart requirement**: `instrumentation*`, `middleware`, and `next.config.*` changes require a dev-server restart to take effect; hot reload does not pick them up.
- **Build/dev cache cross-contamination**: after running `npm run build` in the same `my-app` directory as an active `next dev` server, the dev route can throw a transient 500 from stale `.next` artifacts even though lint/build passed. Do not start debugging app logic from that 500. Restart the dev server cleanly, then curl the route again. First kill every `next dev`/`next-server` process whose cwd is the same worktree, then remove `.next`, then start one fresh server. If Turbopack repeatedly throws temp manifest ENOENTs such as `.next/static/development/_buildManifest.js.tmp.*`, use the deterministic fallback `npx next dev -p <port>` (non-Turbopack) for local smoke verification. With HERDR panes, `herdr pane run` may not replace an already-running command; send Ctrl-C, then send the exact command text plus newline. The durable verification is the post-restart HTTP status, not the stale first failure.

## Pathway `/home` dashboard layout gotchas

The modular `/home` dashboard layout is business-scoped product configuration, not a per-user preference. If you touch its migration/API/tests, key persistence by `business_id` (`business_home_layouts`) and resolve the active business from `requireUserContext`: prefer `selectedBusinessId`, fall back only when the user has exactly one `businessId`, and reject ambiguous or out-of-scope selections. Do not create or keep `user_home_layouts` unless the product explicitly changes back to private per-user layouts.

Do not fix one tile's runaway height by making the entire home grid use fixed rows. Keep `gridAutoRows: minmax(ROW_HEIGHT, auto)` so cards can still capture full module content; constrain overflow locally with `min-h-0`, `flex-1`, and `overflow-y-auto` inside the problematic module. For Ask Patty specifically, match the Issues tile rhythm: no custom nested card chrome, no Patty-only grid height special-case, default/min height should stay aligned with Issues (`h=2`) while preserving a normal bento max so users can extend it. Let `HomeTile` own the chrome and put scroll containment inside the chat/input pieces instead of making the grid item a bespoke fixed-height cage. For inline chat/input modules, bound the textarea with `resize-none overflow-y-auto` and max heights rather than letting the card permanently stretch.

For the Ask Patty home tile, reuse the existing Patty chat hook/conversation component, disable card-level navigation while keeping one header "Expand to full chat" action, put prompts under the chat box when the UX calls for it, and preserve continuity by linking to `/patty?session=<current-session-id>` with `/patty` selecting that session on load.

See `references/pathway-home-dashboard-layout.md` for the concrete table/API shape, grid pitfall, and verification commands.

## Pathway navigation config gotcha

Pathway top navigation and command-menu navigation share a single source of truth at `src/config/navigation.js` (`NAV_CATEGORIES`). For simple requests like "add `/reports` to Insights in the topbar," edit that config, not `src/components/top-navigation.jsx`. `TopNavigation` renders `filterCategoriesByRole(...)` from the shared config for desktop and mobile, and breadcrumbs also read `NAV_CATEGORIES`, so a one-line config item is the cleanest change and avoids duplicating nav state. Verify with targeted lint on `src/config/navigation.js` plus the normal build for frontend PRs.

## Pathway inline invoice preview convention

For invoice review/operator flows, "View invoice" should mean inline preview first, with "Open in new tab" only as a secondary fallback. The known reusable pattern is `src/components/invoice-upload/invoice-review-page.jsx`: fetch `/api/pipeline-review/jobs/{jobId}/attachment-url`, render PDFs/JSON/HTML through the attachment response viewer, render images with img, and keep the user in the current workflow. For `/issues`, prefer expanding the issue detail Sheet into a two-pane detail + invoice preview surface on wide screens. For `/purchases/review/invoices`, prefer selected-job state with the queue/fields on the left and one sticky preview pane on the right; do not embed every invoice preview by default like a donkey stuffing every garnish on the plate. The desktop preview must be in the normal page flow as a bounded two-column layout (`lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]`, `min-w-0`, sticky right column), not a `fixed`/high-`z-index` overlay that can overlap the page or steal width. Do not wrap the entire `/purchases/review/invoices` workspace in a card/constrained container; use the full page so the queue and preview have room. For review cards, keep the primary `Submit` button high and adjacent to the distributor/restaurant/date fields; burying it in a lower action row wastes vertical space and makes the invoice pane feel cramped. If the operator asks for a bigger invoice window, bias the desktop grid strongly toward the preview (for example roughly `minmax(22rem,0.7fr)` left and `minmax(0,1.6fr)` right) rather than keeping a 50/50 split.

Layout pitfall from `/purchases/review/invoices`: do NOT make the invoice preview a `fixed`/high-`z-index` overlay with matching right padding on the queue (`fixed right-2 top-2 bottom-2 z-20 w-[min(...)]` plus `pr-[calc(...)]`). That looks okay until viewport/page chrome changes, then the PDF overlaps the app like a bloody serving tray across two tables. Keep the preview in normal document flow: desktop `lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]`, left pane `min-w-0` with its own scroll, right pane `lg:sticky lg:top-6 lg:h-[calc(100vh-3rem)] min-w-0`, and pass `className="h-full max-h-full"`, `bodyClassName="min-h-0 flex-1"`, `frameClassName="!h-full !min-h-0"` into `InvoicePreviewPane`. Also keep `InvoicePreviewPane` defaults sane for standalone/mobile (`h-[70vh] min-h-[28rem]`) but let callers override them; avoid hard-coded `h-[90vh]`/`min-h-[65vh]` inside child iframe/img elements that force the parent to overflow. If invoice cards or the selected row ring look clipped at the scroll container edges, add small internal padding to the scroll list (`py-1 pl-1 pr-2`-style) and make the selected ring inset (`ring-inset`) rather than drawn outside the card. If the custom PDF.js viewer needs zoom, remember the browser's native PDF controls are not usable when app-controlled highlights are required; pin the zoom toolbar inside the iframe viewport (`position:fixed`), render at fit-scale times zoom, and make the PDF root expand with `width:max-content; min-width:100%` so zoomed content can scroll all the way left instead of disappearing off-center.

PDF viewer pitfall: browser-native PDF controls are attractive because zoom/pan are built in, but they are a black box and do not support Pathway's exact invoice highlight layer. If highlights matter, keep the PDF.js viewer, but make the custom controls behave like native chrome: position the zoom toolbar `fixed` inside the iframe viewport so it does not scroll away; render 100% as fit-to-pane; apply zoom as a multiplier on the fit scale; and set the PDF root to `width:max-content; min-width:100%` so zoomed pages can be panned fully left and right instead of centering into unreachable negative space. Keep highlight marks subtle: translucent yellow fill plus at most a 1px translucent amber outline; heavy 2px borders or big padding hide invoice text and frustrate review operators.

If inline attachment iframes are blocked by `X-Frame-Options: DENY`, keep normal page routes at `DENY` but allow the invoice attachment endpoints to return `SAMEORIGIN` and pass the request through every middleware `addSecurityHeaders` branch. The embedding iframe itself still needs a sandbox. For same-origin invoice attachment routes, do **not** use the dangerous combo `sandbox="allow-same-origin allow-scripts"`; that gives vendor-supplied HTML script a same-origin execution context. Prefer `sandbox="allow-scripts allow-popups"` plus same-origin/relative URL validation in the React preview component so `javascript:`, `data:`, protocol-relative, and cross-origin URLs are rejected before they reach `src`. For wonky Sysco-style PDFs whose selectable text layer drifts from the rendered canvas, do not chase pixel-perfect span highlighting; match strong row-identity terms against `page.getTextContent()` items, group items by Y position into invoice rows, and paint a subtle full-row band overlay. Operators need to find the line, not admire perfect glyph boxes. See `references/pathway-inline-invoice-preview.md` for concrete seams and verification.

If inline attachment iframes are blocked by `X-Frame-Options: DENY`, keep normal page routes at `DENY` but allow the invoice attachment endpoints to return `SAMEORIGIN` and pass the request through every middleware `addSecurityHeaders` branch. Even with same-origin routes, embed invoice HTML/JSON/PDF viewers through a sandboxed iframe (`sandbox="allow-scripts allow-popups"`) and harden preview URLs to same-origin app routes; do not combine `allow-same-origin` with `allow-scripts` for vendor invoice HTML unless there is a reviewed reason. See `references/pathway-inline-invoice-preview.md` for concrete seams and verification, and `references/pathway-invoice-preview-pane-hardening.md` for sandbox/URL/PDF/JSON edge cases.

## Pathway `/issues` invoice evidence panel convention

The `/issues` surface has THREE invoice-related drawer/link paths. Do not assume changing one fixes the user's complaint — that's how you plate raw chicken. If the user says `/issues`, do not patch `/purchases/review/invoices` unless they explicitly name it.

1. `src/components/issues/issue-detail-drawer.jsx` handles normal persisted issue details. It should attach invoice evidence when the issue has linked review-job invoice metadata, not only when `status === "auto_resolved"`. Build the preview target from `linked.review_job.result_payload.prefetch_metadata.invoice_storage_path` (after the API has run `attachCitedInvoice`) and show it as part of the panel: desktop side pane on wider screens, inline reveal on small screens.
2. `src/components/issues/issue-invoice-resolve-drawer.jsx` handles virtual/page-attachment invoice issues opened from the `/issues` worklist (`IssueInvoiceResolveDrawer`). This is the drawer the user may call the "page attachment view." It does NOT go through `IssueDetailDrawer`; it receives a `job` directly and should use `/api/pipeline-review/jobs/{job.id}/attachment-url` in an attached `InvoicePreviewPane` instead of a link-only `InvoiceCard`.
3. `src/components/PurchaseSkuDrawer.jsx` handles virtual unmatched-product / SKU-link issues opened from `/issues`. It may show a `View invoice` link built from `purchase.job_id` or `purchase.invoice_storage_path`. Anything with `View invoice` should default to an attached side-panel preview, not a new-tab-only link — HTML, PDF, JSON, text, and images should all flow through `InvoicePreviewPane` against `/api/pipeline-review/jobs/{job_id}/attachment-url` or `/api/purchases/invoice-url`.

Do not persist a hidden invoice preview preference in `sessionStorage`; a user hiding one invoice should not make future issue drawers open without evidence. Reset preview visibility per `issueId` / drawer open so the default popup panel starts with the invoice attached whenever evidence exists.

Resizing lesson: when asked to "make the invoice/text panel resizable" in `/issues`, add a horizontal split dragger BETWEEN the left text/form pane and the right invoice preview pane. Do NOT resize the entire Sheet/drawer from the outer edge; that moves/anchors weirdly and is not what the user means. Keep the overall drawer width at the established `sm:max-w-6xl` unless explicitly asked to change it; resize only the internal left/right split.

When a user says they still cannot see the attached pane in `/issues`, first identify which path is actually open: normal persisted issue detail, virtual invoice resolve/page-attachment drawer, or virtual unmatched-product SKU resolve drawer. Then patch the matching component, not the one you wish were involved.

When the user asks for `/issues` invoice text/form and invoice to be side-by-side and "resizable," do NOT add a drag handle to the outer Sheet edge or make the whole drawer width change — that moves the affordance to the wrong edge and is not what they mean. Keep the outer `SheetContent` at the normal width (`sm:max-w-6xl` unless they explicitly ask for a wider drawer), then put a horizontal splitter/drag handle BETWEEN the left text/form column and the right `InvoicePreviewPane`. The splitter should resize the internal split only: left column fixed/default-ish, invoice pane takes the remaining width. This applies especially to `IssueInvoiceResolveDrawer` (page attachment / virtual invoice resolve); do not disturb `/purchases/review/invoices` for this complaint.

ShadCN `SheetContent` has a base `flex-col` class. If an `/issues` invoice pane is visible only as a header/card below the issue form, or the user says "I don't see the pane" while the invoice controls appear near the bottom, suspect flex direction before data. A class like `flex w-full ...` is NOT enough because it leaves the inherited `flex-col`; explicitly set responsive direction, e.g. `flex h-full w-full flex-col ... sm:flex-row`, and give both the left issue column and right invoice `<aside>` `h-full min-w-0`. Otherwise the right preview stacks under the writing panel and looks hidden.

When the conversation context is `/issues`, keep every layout tweak scoped to `/issues`. Do not “helpfully” patch `/purchases/review/invoices` because it has similar invoice preview code; the user may be looking at a completely separate drawer. If you did touch the wrong surface, revert that commit before layering the correct `/issues` fix.

When the user asks to bring the “batching” or resolution grouping from `/purchases/review/products` into `/issues`, do NOT interpret that as generic pagination. They mean the product-review resolution grouping: vendor buckets, expandable vendor groups, unique SKU/product decision cards, and per-card purchase rows with invoice/date/attachment evidence. In `/issues`, apply that only to virtual `purchase_sku_link` product issues; leave real persisted issues and virtual `invoice_review` cards on their existing paths unless asked otherwise. Because virtual product issues are often rendered as a separate vendor-batched section instead of being merged into `groupIssuesByCategory`, explicitly wire them into the header/category pill control too: include a Products pill/count, include virtual products in the All count, and make the Products filter show the virtual product section rather than hiding it below the normal category groups. The hand-rolled Products section also needs its own collapse state/arrow to match normal `IssueGroup` behavior.

For SKU & Cost duplicate/repeat complaints, group lightly without hiding work: in rows view, cluster repeated `sku_link` / `sku_data` / `unit_conversion` cards by `issue_type`, `entity_type`, and `entity_id` when present, otherwise normalized title. Use a subtle wrapper and label like `N related SKU & Cost issues`, but keep every original card visible. Do NOT show one representative with an `N repeats hidden` expander; the user rejected hidden repeats because they may still need separate review. Keep counts honest and do not bulk-edit costs, globally apply unit conversions, or mark siblings resolved client-side. The safe flow is to fix the underlying data once, refetch `/api/issues`, and let server-side freshness remove truly resolved repeats. See `references/pathway-invoice-preview-and-issues-grouping.md` and `references/pathway-issues-products-sku-cost-grouping.md`.

For persisted `/issues` `sku_link` items in the SKU & Cost category, do not make operators open an intermediate issue-detail Sheet whose only useful action is "Link to a SKU." That pane is wasted garnish. In `IssuesHub`, route both card open and card action for non-virtual `issue_type === "sku_link"` directly into `SkuLinkDrawer` via the same `openLinker(issue)` target used by the old button. Keep virtual `purchase_sku_link` items on `PurchaseSkuDrawer`, and keep other persisted issue types on `IssueDetailDrawer`. This is a small routing change in `src/components/issues/issues-hub.jsx`, not a refactor of `IssueDetailDrawer` or `SkuLinkDrawer`. Verify with targeted lint for `issues-hub.jsx` and a full build.

Critical layout trap: shadCN `SheetContent` defaults to `flex-col`. For a desktop side-by-side `/issues` invoice preview, explicitly override the direction with `sm:flex-row` and give both the left content column and right invoice aside `h-full`. Widening to `sm:max-w-6xl` or adding plain `flex` is not enough — the invoice pane will stack underneath the form and look hidden below the card.

For `/issues` invoice preview ergonomics, see `references/pathway-issues-invoice-drawers.md`: it documents the side-by-side text/form + invoice layout, moving Submit up into the form, and the full-Sheet resize handle pattern. For hardening/layout edge cases discovered during invoice preview work, see `references/pathway-invoice-preview-pane-hardening.md`.

Important shadCN Sheet pitfall: `SheetContent` defaults to `flex-col`. If an `/issues` invoice drawer renders the evidence pane underneath the issue form instead of beside it, do not chase invoice sizing first — explicitly set the drawer content to desktop row layout (`sm:flex-row`) and give both left panel and right aside `h-full min-w-0`. A plain `flex` class does not override the base `flex-col`, so the invoice pane stacks below the writing panel like a bloody tray under the table.

If the active complaint says `/issues`, keep the whole fix scoped to `/issues` unless the user explicitly switches surfaces. Do not get lured by similar invoice-preview code in `/purchases/review/invoices`; that's a separate page and a change there will be invisible to the operator in the issues drawer. For layout feedback like “move the submit button higher” or “make the invoice window bigger,” apply it to both `/issues` invoice drawer variants when the user hasn’t disambiguated: `IssueInvoiceResolveDrawer` for page-attachment/virtual invoices and `IssueDetailDrawer` for persisted issues with evidence. The durable pattern is: widen the Sheet (`sm:max-w-[96vw]` or similar), constrain the left form/detail column to a fixed narrow width, let the invoice `<aside>` flex to fill the remaining width, and put the primary Submit action in the form body near the required fields rather than pinned down in `SheetFooter`.

## Pathway reports scope gotcha

The `/reports` surface mixes two different scopes unless you are explicit:

- `scheduled_reports` / recurring reports are business-level. Rows carry `business_id` and `created_by_user_id`, but the list is business-access filtered; they are not merely "my reports".
- The `/reports` Business reports archive is business-level too. Files are directly uploaded/listed from `patty-workspaces/businesses/{businessId}/business/reports/{timestamp}-{safe-original-filename}` via `/api/reports/files`.
- Patty/user workspace artifacts are separate and must not be displayed in `/reports` Business reports. Their prefix is `businesses/{businessId}/users/{userId}/workspace/reports/...` and belongs to Patty workspace flows.

UI copy must not call user-level generated files a generic shared "Report archive" unless the backend has been changed to store business-level report artifacts. Use wording like "My generated reports" for the current implementation. If the product wants a shared business archive, implement a real business-level storage path first (for example `businesses/{businessId}/business/reports/...`) and update list/preview/download/generation routes together — do not fake it with labels.

Reports UI polish rules learned from `/reports` review:
- Do not add decorative product badges such as "Patty Reports" unless they already exist in the app pattern; extra pills/badges read as ugly garnish on this surface.
- Keep summary/count areas lightweight. Avoid card wrappers and avoid explanatory undertext under each count unless it answers a real user question.
- Treat recurring reports and generated reports as the two full-width primary sections, not cramped cards in a grid.
- While data is loading, show loading affordances inside the actual recurring/generated report sections. Do not flash the empty state first, and do not put spinners in every summary stat; stats can quietly show `—` until data arrives.
- If report files depend on async business/user context, track context readiness separately from the loaded file array. A temporary `selectedBusinessId === null` during `/api/user/context` hydration is "still loading," not "loaded empty". Do not set `reportFiles = []` until the business scope has finished loading and the scoped file fetch has completed.
- For generated reports, a scoped delete option is appropriate if it uses the current business + current user workspace resolver and requires confirmation before deleting. Do not expose the generic workspace deleter directly from a reports-management API: validate the normalized path at the API boundary and reject anything outside `reports/...` before calling shared storage helpers. Otherwise a user-controlled path such as `business-memory/...` can delete shared Patty memory files even if the UI only shows report rows. The generic resolver is defense-in-depth, not the product-scope gate.
- Race-proof generated report loading. When selected business/user scope can change, use an `AbortController` plus a monotonically increasing request id/current-request guard so stale scoped fetches cannot overwrite newer results. Also abort on component unmount. Empty state means "the latest scoped request completed with zero rows," never "an older request returned late" or "scope is still hydrating."
- If prefetching edit/detail routes from a list, keep it bounded and deduped. Debounce the prefetch effect, cap the number of rows (e.g. first 20), and remember prefetched ids in a ref-backed `Set`; do not blindly call `router.prefetch` for every row whenever the list identity changes.
- Recurring reports shown on `/reports` should default to client-facing schedules. Hide reports whose `recipients` are empty or entirely `@workwithpathway.com` internal addresses, because those are internal-only/admin schedules and clutter the operator-facing list. Provide a small explicit toggle such as "Show N internal-only" so Pathway admins can audit them without making the default view noisy. Empty state copy must distinguish "no recurring reports exist" from "all reports are hidden by the internal-only filter."
- If a create/customize/editor flow pulls in heavy client modules, do not import that form/editor synchronously into the page route. Use route-level async loading (`next/dynamic` or equivalent) with a lightweight fallback, and prewarm navigation/module loading from the launching surface on `onPointerEnter`, `onFocus`, and `onPointerDown` so the click feels instant. For `/reports`, the recurring report create/edit forms should be async chunks and the "New recurring report" / "Add" links should prefetch `/reports/new` before navigation.
- Patty launch CTAs should feel like Patty, not like a bare link. Reuse the existing Ask Patty launch affordance (ChefHat overlay, pulsing dots, ~420ms delay, reduced-motion immediate routing) when a section action seeds `/patty`, especially `/reports` → "Create with Patty".
- When `/reports` seeds Patty to generate a PDF, verify the generation tool's storage path, not just the UI route. Patty's `generate_pdf` must save via the business-report storage helper (`uploadBusinessReportFile`) so artifacts land under `businesses/{businessId}/business/reports/...`, which `/api/reports/files` lists. Do not leave generated PDFs in the legacy user workspace path `businesses/{businessId}/users/{userId}/workspace/reports/...` unless the UI is explicitly a personal Files workspace. Also update the chat PDF download block/prompt copy so new business-report paths open through `/api/reports/files/preview`, while legacy `reports/...` workspace links can keep using `/api/patty/workspace/files/preview`. This is the seam that otherwise looks fine in chat but leaves `/reports` empty — absolutely raw.

## Reference
- `references/pathway-inline-invoice-preview.md` — Pathway invoice preview UI convention: "View invoice" stays inline first, new tab fallback second; `/issues` two-pane sheet pattern, `/purchases/review/invoices` selected-job sticky preview pattern, shared PDF/image rendering notes, and the middleware `X-Frame-Options` exception needed for same-origin iframe previews.
- `references/pathway-home-dashboard-layout.md` — Pathway `/home` modular dashboard persistence and inline Patty notes: business-level `business_home_layouts`, active-business resolution, grid sizing pitfall, scrollable chat module constraints, and verification commands.
- `references/pathway-next-dev-smoke-after-build.md` — deterministic local dev smoke pattern after `npm run build`: kill same-worktree Next processes, clear `.next`, use non-Turbopack `npx next dev -p <port>` fallback in HERDR panes, then verify with curl.
- `references/pathway-home-module-configs.md` — Pathway `/home` module configuration notes: what the current business-level layout infra supports, the Ask Patty max-height pitfall, and when to use embedded per-item config vs a separate `business_home_module_configs` table.
- `references/posthog-nextjs-wiring.md` — full PostHog wiring map for pathway-web (every file, the reverse-proxy rewrites, client vs server split) and the exact reproduction of the root-vs-src bug.
- `references/pathway-invoice-pipeline-data-model.md` — the invoice-ingestion pipeline data model spanning pathway-agents + pathway-web: `jobs` / `purchases_actual` / `email_data` / `distributors` tables, the per-vendor parser model, the `needs_review:missing_invoice_date` review-queue mechanic, the `manifest_path → email_data` join, the resolve/attachment-url API surface, and the key insight that the "missing" invoice date is usually already in `email_data.received_at`. Load when debugging or automating the invoice/SKU review queues.
- `references/pathway-issues-invoice-drawers.md` — concise map of the two `/issues` invoice drawer paths (`IssueDetailDrawer` vs `IssueInvoiceResolveDrawer`), their evidence sources, and the debug checklist for missing attached invoice previews.
- `references/pathway-invoice-preview-and-issues-grouping.md` — session notes for invoice preview hardening (row-band PDF highlights, safe iframe sandboxing) and the `/issues` virtual product grouping pattern copied from `/purchases/review/products`.
- `references/pathway-invoice-preview-pane-hardening.md` — session-derived invoice preview hardening/layout details: shadCN SheetContent `flex-col` trap, iframe sandboxing without `allow-same-origin`, Sysco-style PDF row-band highlights, JSON fallback rendering, and `/issues` virtual purchase/invoice UI batching.
