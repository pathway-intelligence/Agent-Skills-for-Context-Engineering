---
name: pathway-web-testing
description: How to write and run tests for the Pathway pathway-web / my-app Next.js project. Vitest-based, node environment, with established mock-supabase + request helpers. Use when adding tests for API routes, lib/utils logic, or React hooks in pathway-web — and when a user asks to "write tests" for a PR there. Covers the house conventions (what gets unit-tested vs integration-tested), the test harness, and the worktree path-resolution gotcha that trips up file tools.
---

# Pathway pathway-web (my-app) testing conventions

The web app lives under `my-app/` in the pathway-web repo (and in herdr
worktrees like `.herdr/worktrees/pathway-web/<branch>/my-app`). It has a
mature vitest setup. Match the house style — do NOT invent a new harness or
pull in new test deps without asking.

## Runner & config
- Runner: **vitest** (`npm test` = `vitest run`, `npm run test:watch` = `vitest`).
- Config: `my-app/vitest.config.mjs` — `environment: "node"`, `@` alias → `src/`.
- **There is NO jsdom / testing-library / component-render setup.** The node
  environment means you CANNOT render React components out of the box. Adding
  component tests = installing jsdom + @testing-library + a new harness, which
  is real scope. Do not silently take that on; flag it and let the user decide.

## What gets tested how (the convention)
- **Pure logic** (`src/lib/*.js`, `src/utils/*.js`): plain unit tests in
  `tests/lib/` or `tests/utils/`. Import the functions, assert on outputs. No
  mocks needed beyond inputs. Example: `tests/lib/purchase-issues.test.js`,
  `tests/utils/*.test.js`.
- **API routes** (`src/app/api/.../route.js`): integration tests in `tests/api/`.
  These use the shared harness (see below): seed a mock Supabase DB, build a
  request with auth headers, call the exported `GET`/`POST`, assert on
  `response.status` and `await response.json()`. ALWAYS include an auth case
  (unauthenticated → 400) plus a cross-tenant isolation case (a restaurant_id /
  business_id from another tenant must be rejected or excluded).
- **React hooks** with async/race logic (e.g. `src/hooks/use-purchase-issues.js`):
  the genuinely risky stuff — AbortController on re-run, streaming batches,
  per-batch error swallowing, enabled toggles. High test value. Needs renderHook,
  which means a testing-library/jsdom dep — same scope caveat as components.

## The shared harness (use it, don't reinvent)
API-route tests import three helpers:
- `tests/helpers/mock-supabase.js` → `createMockSupabase()` returns
  `{ client, db, seed }`. `seed("table_name", [rows])` populates the in-memory DB.
- `tests/helpers/requests.js` → `makeRequest({method,url,headers})`,
  `makeAuthHeaders(userContext)`, `makeUserContext({businessIds:[...]})`.
- Mock the server client per test file:
  ```js
  vi.mock("@/utils/supabase/server", () => ({ createAdminClient: () => mockState.client }))
  ```
  and in `beforeEach`: `vi.resetModules()` + rebuild the mock + reassign
  `mockState.client/db/seed`. Routes are imported INSIDE each test with
  `await import("@/app/api/.../route.js")` so the reset takes effect.

Read an existing `tests/api/*.test.js` (e.g. `unlinked-skus.test.js`) and mirror
its structure exactly — section comment headers (`// ── Auth ──`), the makeGet
helper pattern, stable UUID constants for restaurants.

### Auth-failure status codes vary by route — read the route, don't assume
Routes differ in how they surface a missing user context. Some return **400**
(`createValidationErrorResponse("Authentication required")` → `body.message`),
others **401** (`NextResponse.json({error:"Authentication required"},{status:401})`).
This is decided by the route's own catch block (look for
`error?.message?.includes("User authentication failed")`). Check the route source
before asserting the status — e.g. `skus/[id]/purchase-history` returns 400,
`home-layout` and `issues/[id]` return 401.

### Route handlers that take params: pass a resolved-promise params object
App Router dynamic routes are `GET(request, { params })` where `params` is a
Promise (the route does `const { id } = await params`). In tests, build it as
`{ params: Promise.resolve({ id: "..." }) }` and pass as the second arg.

### Extending the mock-supabase harness is sometimes the prerequisite, not scope creep
The shared `mock-supabase.js` QueryBuilder implements a SUBSET of the Supabase
client. If a route uses a builder method the mock lacks, the route is currently
**untestable** (and that's often WHY it has zero coverage). Adding the missing
method to the shared helper is legitimate, contained work — it's infra the
existing tests also benefit from, with no behaviour change to passing tests.
Known example from this session: the mock had `single()` but NOT `maybeSingle()`.
`maybeSingle` must mirror real PostgREST: 0 rows → `{data:null,error:null}` (NOT
the PGRST116 error `single` returns), exactly 1 → the row, 2+ → a multiple-rows
error. Implement it as a `maybeSingleRow` flag handled in the select branch of
`execute()`, initialized in the constructor. After ANY harness edit, run the
FULL suite and compare failure counts (see baseline pitfall below) to prove you
didn't break the other ~50 files.

## Stale / degraded-reference tests (high-value, no new deps)
Pathway API routes constantly enrich a stored row by resolving references at
read time — joining a SKU/dish/ingredient, resolving restaurant_name, recovering
a cited invoice file by invoice_number. Each resolution can come back EMPTY
because the referenced thing was deleted, renamed, or re-ingested. These stale
paths are exactly where a route either degrades gracefully or dangles a dead
link / crashes, and they're cheap to test with the existing harness (just seed
the parent row and OMIT the referenced row). When asked to test "stale data" or
when reviewing a route that enriches references, add cases like:
- **Cited reference no longer resolves** — e.g. `attachCitedInvoice` matches a
  purchase by `invoice_number`; seed the review job with the number but NO
  matching `purchases_actual` row. Assert the cited number survives and the
  derived field (e.g. `invoice_storage_path`) is simply absent (`toBeUndefined`),
  not a 500.
- **Enriched entity deleted → fall back to stored value.** Routes often do
  `entity?.name || issue.entity_name || null`. Seed `entity_type:"sku"` with an
  `entity_id` that has no `canonical_sku` row; assert `linked_artifacts.entity`
  is null AND the response falls back to the STALE stored `entity_name` (not
  null, not a crash). Repeat per entity_type (sku/dish/ingredient).
- **Referenced restaurant gone** — `restaurant_id` set but no
  `restaurant_locations` row (deleted or out of business scope): assert
  `restaurant_name` resolves to null, not an error.

### Two DIFFERENT kinds of "stale data" — don't let one masquerade as the other
There are two distinct staleness classes, and a test for one does NOT cover the
other. Be explicit with the user about which you're testing.
1. **Stale-because-deleted/renamed (reference resolution)** — the cases above.
   A live read-time join comes back empty because the referenced row is gone.
   Testable and degradable; that's what the bullets above cover.
2. **Stale-because-snapshot (frozen computed payload)** — the route serves a
   STORED computed result that was frozen at creation time and is NEVER
   recomputed on read. Pathway's headline example: Patty's cost recommendation
   and her "cross-location consensus" prose live in `review_job.result_payload`,
   written at triage time. The issue-detail drawer renders them as-is
   (`recommendation={linked?.review_job?.result_payload}`); only `PurchaseHistory`
   fetches live. So an operator can approve a weeks-old "$X/case consensus" that
   the live purchase history below it already contradicts. Tell-tale in code: a
   comment like "stored as prose today" (see `SkuDataFixCard.jsx` `getComparables`).
   **A passing test that asserts "the stored snapshot is returned correctly" does
   NOT mean the freshness concern is handled — it can falsely signal coverage.**
   No test makes a snapshot fresh. This needs a product decision (stamp an "as of"
   date + "prices may have changed" affordance, re-validate against live data on
   open, or recompute server-side), not a green assertion. When asked to test
   "stale data," disambiguate WHICH class up front, and never let a snapshot-shape
   test stand in for "the stale-data problem is covered."

### Read-side vs client-side sanitizing is a real, testable boundary
Some routes return stored data RAW and rely on the CLIENT to clean it. Concrete
example: `GET /api/home-layout` returns the stored layout verbatim — it does NOT
re-run `sanitizeItems`, so a stale module id (a module removed from
`HOME_MODULE_META` after the user saved) round-trips out of the API unchanged.
The defence lives in `use-home-layout.js`, which re-sanitizes on load. This is
worth a test that PINS the actual contract (route returns the stale id; the
shared `sanitizeItems` helper drops it) plus a one-line comment in the test
saying where read-side sanitizing would surface if ever added. Don't "fix" the
route by adding read-side sanitizing unless asked — that's a behaviour change,
not a test. Surface it to the user as a finding instead.

## Testing JSX-derived logic without a render harness (extract a pure helper)
The node environment blocks rendering components, but most component bugs worth
testing live in the component's PURE DERIVATION (what text/count it computes from
props), not in the DOM. The house-style fix is NOT to install jsdom — it's to
extract that derivation into a plain `src/lib/<name>.js` function the component
imports, then unit-test the function in `tests/utils/`. This session: the
`/issues` briefing header's headline + counts were inline in
`briefing-header.jsx`; extracting `deriveBriefingHeader(summary, view, extraOpenCount)`
into `src/lib/briefing-header.js` made the whole headline state-machine testable
(13 cases) with zero new deps, and left the component a thin wrapper. Reach for
this whenever you need to test "what does this component decide to show" — it
keeps the no-jsdom constraint intact AND improves the component.

### Testing component wiring without jsdom: mock the child and capture props
Some UI regressions are not DOM-rendering bugs — they are missing callback/prop
wiring between a container and an already-tested child. Do NOT install jsdom just
to prove the child would click. In the existing node Vitest setup, mock the child
component, capture the props it receives (for example on `globalThis`), then
`renderToStaticMarkup(<Container />)` and assert the critical prop is present and
points at the correct hook function. This pins the seam where the bug lived while
keeping the no-browser harness intact.

Patty inline-chat example: MCQ/option bubbles in `MCQBlock.jsx` submit selected
choices via the `onSendMessage` callback supplied through `ChatConversationView`.
The full Patty page/drawer may already wire this correctly, while an embedded
home tile can forget it. When option bubbles look inert in an embedded Patty chat,
trace the callback chain first: option block → `ChatMessage`/UI block registry →
`ChatConversationView` → embedding container → `usePattyChat().sendMessageCore`.
The minimal fix is usually passing the existing core send function into the chat
view, not rewriting the option block. See
`references/patty-inline-option-bubbles.md` for the concrete regression pattern.

## UI-only shadCN page updates: verify without inventing a browser harness
When the task is a Pathway UI reshuffle (cards/tabs/tables/CTAs) with no new
business logic, do NOT add jsdom, Playwright, or Testing Library just to prove the
page looks different. That's extra scope and new deps. The reliable minimum is:
1. Read the existing component and nearby shadCN primitives (`components/ui/*`) so
   the new layout uses house components instead of custom garnish.
2. Preserve the existing data/API actions first (edit/delete/run-now/status/etc.);
   then layer the new information architecture on top.
3. Run targeted lint for the changed file:
   `cd my-app && npm run lint -- --file src/components/.../file.jsx`.
4. Run the full build: `cd my-app && npm run build`.
5. Start/identify the correct dev server and curl the route for HTTP 200. If
   multiple `next dev` servers are running, use the port/cwd recipe in
   `nextjs-app-conventions` before testing the wrong kitchen. For prod-data
   verification in a PR/worktree, symlink only the intended `.env.local` unless
   the user explicitly asks for `.env.development.local` too; remove any stale
   `.env.development.local`, restart Next, and verify the dev log says exactly
   `Environments: .env.local` before trusting the result. If the page still fails,
   first confirm the browser URL points at the worktree server/port you just
   started, not an older localhost server.
6. For UI-visible changes, real browser/Playwright verification is a different
   class of evidence from curl. Prefer an existing Playwright/browser harness,
   browser tool, or screenshot/DOM inspection in a real browser. If the normal
   browser tool hangs on a local Next route, use a deterministic screenshot
   fallback before giving up: open the page in the user's requested browser if
   asked (for this user, often Vivaldi), then capture a separate headless Chromium
   screenshot from the same localhost URL and inspect it visually. Example:
   ```bash
   '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
     --headless=new --disable-gpu --no-sandbox --disable-background-networking \
     --disable-extensions --user-data-dir=/tmp/pathway-ui-shot \
     --virtual-time-budget=5000 --hide-scrollbars --window-size=1440,1100 \
     --screenshot=/tmp/pathway-ui.png http://127.0.0.1:PORT/
   ```
   Then run image/vision inspection on `/tmp/pathway-ui.png`. This is not the
   same as interactive Playwright, but it is real browser rendering evidence and
   catches layout/contrast/raw-hydration disasters that curl cannot. Beware tall
   one-shot screenshots for pages with `100vh`/`100svh` hero sections: increasing
   `--window-size` height can make the hero itself taller, so lower sections still
   never appear in the screenshot. To inspect below the fold, use a normal-height
   viewport and scroll/capture through a browser runtime, or capture separate
   route/anchor views and confirm the DOM from the hydrated page. Do not infer
   that a lower section is missing just because a huge screenshot only shows an
   enlarged hero. If no browser
   is available, say exactly: "No browser/UI verification performed; route health
   only." Do not call curl or raw SSR HTML inspection a browser check. Client-only
   hydrated strings may not appear in `curl` output, so use curl only for route
   health, not visual proof. Reviewers should preserve this distinction in their
   Kanban comments and PR bodies.

This gives the user a grounded verification story without turning a simple
shadCN UI update into a test-infra project. Beautiful. See
See `references/pathway-reports-ui-redesign-verification.md` for the concrete
`/reports` redesign verification pattern,
`references/pathway-reports-async-loading-and-build.md` for the follow-up async
loading + same-worktree build/dev verification lessons, and
`references/pathway-business-report-archive.md` for the durable business-level
report archive storage/API/UI ownership model.

When `/reports` adds a "Create with Patty" or generated-PDF path, include a seam check beyond page lint/build: inspect the PDF generation tool and chat download block. The PDF tool should use business report storage (`businesses/{businessId}/business/reports/...` via `uploadBusinessReportFile`) so `/api/reports/files` can list it; the chat PDF block should route those new report paths through `/api/reports/files/preview` while preserving old `reports/...` workspace links. UI-only verification is insufficient if Patty is still saving to the personal workspace.

### Invoice preview highlights: verify the evidence seam, not just the iframe
For inline invoice-review work, "the PDF viewer loads" is not enough. Check the whole evidence chain: the page must build a preview URL with `highlight=` params, the attachment route must pass `request.nextUrl.searchParams.getAll("highlight")` into `createInvoiceAttachmentResponse`, small PDFs must return the Pathway PDF.js HTML viewer, and the PDF matcher must actually find/stylize the terms. `InvoicePreviewPane` only renders `previewTarget.url`; it does not invent anchors. On `/purchases/review/invoices`, derive conservative terms from vendor/distributor, sender email aliases, resolved/current restaurant display name, invoice date variants, known existing restaurant aliases, and known existing distributor/vendor names from the loaded picker lists — unresolved rows often have no resolved field yet, but the PDF may still contain legal billing names like `THE GREEN COLLECTIVE II LLC` or email/local-part vendor names like `proctormech.inc@gmail.com`. Keep primary row-specific anchors first, then restaurant aliases, then known vendor aliases; raise/verify the server-side sanitized term cap so the list is not silently sliced away. If terms exist but no marks paint, inspect the PDF text with `pdftotext` and harden the matcher to normalize both terms and text-layer spans before matching. For Sysco-style PDFs where text-layer spans drift or fragment, prefer row-band highlighting from pdf.js text-item coordinates over span styling; full-row cues catch the operator's eye and survive zoom better than pretending the PDF has perfect DOM text. Also verify `InvoicePreviewPane` sandboxes iframe previews safely: do not grant `allow-same-origin` together with `allow-scripts` for same-origin invoice attachments; validate preview URLs to same-origin app routes.

For wonky vendor PDFs such as Sysco, pixel-perfect glyph/span highlighting is the wrong target: the selectable text layer can be misaligned, split strangely, and drift during zoom. Prefer an eye-catching full-row highlight band. Build it from pdf.js `getTextContent()` items, group items into line rows by Y position, match strong row-identity terms against the whole normalized row, and draw a lightweight absolutely-positioned row overlay. Ignore weak single-word alphabetic anchors like `natural`; keep multi-word product phrases and numeric/item-code/date-shaped anchors, sorted longest-first. The product goal is "catch the operator's eye on the right row," not perfect character highlighting. Force iframe/img remounts with `key={url}` when the preview URL changes so stale highlights do not stick between selected rows.

For preview-pane layout complaints, verify the exact view the user names/screenshot shows before patching — `/purchases/review/invoices`, `/issues` detail drawer, and `/issues` invoice-resolve drawer are separate kitchens. A code change in one pane does not prove the other is fixed. If the complaint is `/issues`, stay in `/issues`; do not "helpfully" resize `/purchases/review/invoices` just because it also uses `InvoicePreviewPane`. For `/issues` invoice-resolve/page-attachment drawers, "text/form and invoice side-by-side and resizable" means an INTERNAL splitter between the form/text column and the invoice pane, not a resizable outer `SheetContent`. Keep the sheet at its normal width and resize only the split so the dragger sits between the two panes. In shadCN sheets, remember `SheetContent` starts as `flex-col`; set an explicit desktop row direction (`sm:flex-row`) and `h-full` on both panes or the invoice preview can stack below the form and look missing.

When testing JSON invoice attachments, include both a valid nested JSON fixture and a malformed JSON fixture. The expected contract is `text/html` either way: valid JSON renders scalar fields plus nested object/pre blocks, and malformed JSON renders an escaped raw `<pre>` fallback. Do not let `.json` attachments fall through to raw browser JSON inside an iframe.

For `/issues` virtual purchase/invoice intake rows, distinguish fetch batching from UI batching. `usePurchaseIssues` streams unmatched product fetches in vendor batches, but the visible `/issues` worklist should still page the virtual issue cards in small batches (same 10-at-a-time Pagination pattern as `/purchases/review/invoices`) while leaving real DB-backed issues on server paging/Load more. When virtual `purchase_sku_link` products render in a separate vendor-batched section instead of `groupIssuesByCategory`, they must still participate in the header category controls: Products pill/count present, All count includes them, and selecting Products shows the virtual product section. Otherwise the worklist body and the inline category filter disagree — same class of derived-count/source divergence as the briefing header bug.

For PDF zoom controls, test the served attachment viewer seam, not just React. The zoom UI lives in `createInvoiceAttachmentResponse`'s generated pdf.js HTML for small PDFs, so add/adjust `tests/utils/invoice-attachment-response.test.js` assertions for the toolbar ids (`pw-pdf-toolbar`, zoom in/out/reset), `fitScale * zoom`, explicit canvas style sizing, textLayer `--scale-factor`, and browser text-scaling guards. Targeted verification is linting `src/utils/invoice-attachment-response.js` plus the invoice attachment response Vitest file; a `/purchases/review/invoices` curl is only a page-health smoke, not a visual proof of zoom interaction.

The durable layout pattern for `/purchases/review/invoices`: bound the page to the visible viewport (`h-[calc(100dvh-4rem)]` or equivalent under the purchases sidebar), make the two-column grid `min-h-0 flex-1 overflow-hidden`, make each half `min-w-0`, let the left review list scroll internally, and make the right `InvoicePreviewPane` fill top-to-bottom. Avoid sticky sidebars with independent viewport heights that can overlap the page chrome or leave the pane shoved below the form. Use `md`/available-width breakpoints if the user expects a half-page pane on laptop widths, not only `lg`.

For PDF highlight complaints on Sysco-style/generated invoices, do not keep tweaking text-layer span styling like a donkey. The selectable text layer can be visually misaligned with the canvas and drift on zoom. Use strong row identity anchors, ignore generic single-word terms, key iframe/img previews by URL to avoid stale viewer state, and prefer full-row overlay bands derived from `page.getTextContent()` item coordinates. See `references/invoice-preview-pdf-highlights.md` for the durable row-band strategy and `references/invoice-preview-json-and-row-band.md` for the session-specific JSON + Sysco row-band recipe.

HTML/email invoice attachments are a different fit problem from PDFs. Many `body.html` attachments contain fixed-width email tables/images that blow out the iframe even when the React pane is sized correctly. Serve HTML invoices through `createInvoiceAttachmentResponse` with injected pane-fit CSS even when no highlight terms exist: viewport meta, `box-sizing:border-box`, `html,body{max-width:100%;overflow-x:hidden}`, `img/table/pre/...{max-width:100%}`, `pre{white-space:pre-wrap}`, and `overflow-wrap:anywhere` for text cells. Add a utility regression test that a wide `body.html` receives the fit style. JSON invoice attachments must also always render as HTML inside the pane: valid JSON gets a readable table/pre preview, nested objects get pretty `<pre>` sections, and malformed/vendor-wrapped JSON falls back to escaped raw text in HTML instead of raw browser JSON (blank iframe risk). For PDFs, use a large fixed viewport-relative iframe height with `min-h-0` so the PDF can scroll internally; avoid both `min-height` clipping and over-shrinking the pane. For custom PDF.js viewers, native browser controls are unavailable if app-controlled highlights are required; render canvas and text layer together at `fitScale * zoom`, pin zoom controls with `position:fixed` inside the iframe, use `width:max-content; min-width:100%` so zoomed pages can scroll all the way left, reject weak single-word alphabetic anchors, and keep highlight borders subtle. See `references/invoice-preview-pdf-highlights.md` for PDF highlight debugging, `references/invoice-preview-pdf-viewer-ergonomics.md` for zoom/pan/highlight ergonomics, and `references/invoice-preview-layout-and-cache-rot.md` for the exact half-page layout recipe, HTML/JSON email fit CSS, and Next/Turbopack manifest cache-rot recovery sequence.

### Invoice preview PDF/JSON ergonomics

For Sysco-style/generated PDFs with wonky text layers, do not chase pixel-perfect span highlights. Use strong row identity anchors (full item phrase + item code, no generic single-word terms or price-only anchors), group `page.getTextContent()` items into Y-position line bands, and paint a lightweight full-row overlay. The user's accepted product preference: catching the operator's eye is more important than perfect glyph-level highlighting.

If a custom pdf.js viewer has zoom, keep controls fixed inside the iframe viewport and make the root `width:max-content; min-width:100%` so zoomed pages can pan fully left/right. Native browser PDF controls are simpler but prevent custom highlight overlays; use them only when highlights are not needed.

JSON invoice attachments must always render as HTML in the inline pane. Valid JSON should show scalars, nested objects, and arrays readably; malformed/vendor-wrapped JSON should still render as escaped raw text in a `<pre>`. Do not fall through to raw `application/json`, which can look blank in an iframe.

When an invoice preview sits beside a SKU resolve/writing panel, make the target item prominent in the app panel too: add a top card with the invoice-line/SKU name in large bold text, plus item code and pack/case metadata when present. Do not rely on invoice highlights alone to orient the operator.

See `references/invoice-preview-pdf-json-ergonomics.md` for the full row-band, zoom, JSON, and writing-panel recipe.

When `/reports` hides or labels reports as "internal-only", treat it as an access-control seam, not just presentation. Do not only hide a toggle or filter rows in React. Verify the API route (`/api/scheduled-reports`) filters internal-only scheduled reports for non-superadmins using `userContext.isSuperAdmin`, then make the UI consume that same superadmin signal so only superadmins see the "Show internal-only" affordance. Internal-only means every recipient is `@workwithpathway.com` (and zero-recipient rows should be considered internal-only rather than accidentally public).

For quick review questions like "is the Show X internal-only button restricted to superadmins?", check BOTH recurring-report affordances in `src/components/reports/reports-list.jsx`: the card-header button (`isSuperAdmin && hiddenInternalOnlyCount > 0`) and the empty-state action (`isSuperAdmin && recurringReports.length > 0`). Then verify `usePattySelectedBusinessState()` gets `isSuperAdmin` from `/api/user/context`, and that `src/app/api/scheduled-reports/route.js` filters `isInternalOnlyReport(report)` out for non-superadmins. Report the answer tersely with code locations — no need to run a browser for a pure code-gating question unless the user asks for a visual check. Run targeted lint, full build, and a clean `/reports` smoke test after making code changes.

### Async scoped-data loading: unknown is not empty
For Pathway pages whose data depends on hydrated user/business context, never let
"scope not loaded yet" render as an empty list. Expose readiness from the context
hook (for example `{ selectedBusinessId, loaded }`), initialize dependent lists as
`null` while unknown, maintain an explicit section loading flag, and gate empty
states behind both `loaded === true` and a completed fetch. This prevents the
classic flash where the page says "No generated reports" for 5 seconds and then
PDFs appear. Empty means confirmed empty; pending scope means loading.

When a list page links to heavier create/edit flows, keep the list route light:
async-load the form route with `next/dynamic` and prefetch the target route from
CTA hover/focus/pointerdown. Do not pull the form module into the initial list
render just because the CTA exists.

### Pathway shadCN page taste rules from `/reports`
When updating an existing Pathway page, match the pre-existing design language before adding branded garnish. Do **not** introduce decorative eyebrow pills/badges like "Patty Reports" unless that pattern already exists on the page — the user called that out as looking bad. Keep header copy functional: title, brief purpose if needed, CTAs.

Avoid over-carded summary blocks. If the feedback says a card is "not needed to be a card," use a lightweight inline stat strip or plain flex row instead, and remove explanatory bottom text that only restates the label. Reserve full cards/sections for the actual work areas (tables, forms, report lists), not dashboard garnish.

For table-heavy shadCN pages, give cells breathing room (`td`/`th` horizontal padding and row vertical padding) and avoid unnecessary secondary undertext in cells unless it is operationally useful. In generated report tables, a file path under the display name is noise; show the human filename and actions.

Never show an empty state while data is still loading. Gate empty states behind completed loads; while `reports === null`, `files === null`, etc., show a spinner/loading indicator in the section and in any stat values instead of `—` or "No reports". Empty states are for confirmed emptiness, not pending fetches.

If a user asks whether delete can "easily" exist for user-scoped generated report artifacts, implement it only if the backend can enforce the same selected-business + current-user scope as list/preview/download. Add a confirmation dialog; do not broaden into business-level deletion unless the storage contract changes.

### Pathway landing page redesigns: match the reference, not generic SaaS polish
When redesigning the public landing page from hospitality/editorial references, treat the reference's proportions and typography as constraints. Do not add gradients, glow, glass, over-rounded cards, or pill-heavy SaaS garnish unless the reference actually uses them. Inspect computed styles when possible; for the Nuno/Spinlink-style reference, the right direction was a condensed Times-like serif for headings, Aileron/Inter-like sans body/nav, flat black/cream/beige blocks, thin borders, square-ish panels, and only small button radii. If the user says the text is "too shouty" or flags the hero `h1` as too large, reduce max heading size, increase line-height toward ~1, and reduce aggressive negative tracking before changing copy.

For the accepted Pathway/Spinlink-inspired landing direction, keep the hero cleaner than a dashboard: strong split text/video composition, simple text-link CTAs, no hero HUD/evidence card unless explicitly requested, and no generic signal/ticker strip like `Sales / Labor / Purchases` if the user says it feels like garnish. Add Hermes/Pathway atmosphere as a subtle background layer, not a full control-room overlay: procedural grid/noise + warm radial atmosphere on dark sections, visible only enough to add texture. If a landing chat input looks inert, add a small blinking caret affordance inside the empty textarea/input wrapper so users understand they can type; placeholder text alone may not read as interactive.

For a pre-demo Patty experience on the landing page, reuse the public landing-chat seam (`/api/landing-chat` + `src/components/landing-chat.jsx`) and add an explicit embedded mode if needed. Keep the interaction as a polished editorial section — explanatory copy on one side, flat chat panel on the other — instead of dropping in the authenticated Patty app shell. See `references/pathway-landing-page-editorial-redesign.md` for the concrete design and verification pitfalls.
### Pathway landing page redesigns: match the reference, not generic SaaS polish
When redesigning the public landing page from hospitality/editorial references, treat the reference's proportions and typography as constraints. Do not add gradients, glow, glass, over-rounded cards, or pill-heavy SaaS garnish unless the reference actually uses them. Inspect computed styles when possible; for the Nuno/Spinlink-style reference, the right direction was a condensed Times-like serif for headings, Aileron/Inter-like sans body/nav, flat black/cream/beige blocks, thin borders, square-ish panels, and only small button radii. If the user says the text is "too shouty" or flags the hero `h1` as too large, reduce max heading size, increase line-height toward ~1, and reduce aggressive negative tracking before changing copy.

For the accepted Pathway/Spinlink-inspired landing direction, keep the hero cleaner than a dashboard: strong split text/video composition, simple text-link CTAs, no hero HUD/evidence card unless explicitly requested, and no generic signal/ticker strip like `Sales / Labor / Purchases` if the user says it feels like garnish. Add Hermes/Pathway atmosphere as a subtle background layer, not a full control-room overlay: procedural grid/noise + warm radial atmosphere on dark sections, visible only enough to add texture. If a landing chat input looks inert, add a small blinking caret affordance inside the empty textarea/input wrapper so users understand they can type; placeholder text alone may not read as interactive.

For a pre-demo Patty experience on the landing page, reuse the public landing-chat seam (`/api/landing-chat` + `src/components/landing-chat.jsx`) and add an explicit embedded mode if needed. Keep the interaction as a polished editorial section — explanatory copy on one side, flat chat panel on the other — instead of dropping in the authenticated Patty app shell. See `references/pathway-landing-page-editorial-redesign.md` for the concrete design and verification pitfalls.

Watch the `.landing-subtle-noise > * { position: relative }` trap in `globals.css`: it can silently override an absolutely positioned hero nav and make it participate in the hero grid, pushing the media column below the fold while the page still looks "clean" at first glance. For hero layouts using `landing-subtle-noise`, either put the actual split grid inside a wrapper below the nav or force the nav back to absolute (`!absolute`) and verify DOM geometry. A screenshot alone can mislead; inspect browser rects for the nav, hero grid children, and video/card if the right media column is missing.

For a pre-demo Patty experience on the landing page, reuse the public landing-chat seam (`/api/landing-chat` + `src/components/landing-chat.jsx`) and add an explicit embedded mode if needed. Keep the interaction as a polished editorial section — explanatory copy on one side, flat chat panel on the other — instead of dropping in the authenticated Patty app shell. See `references/pathway-landing-page-editorial-redesign.md` for the concrete design and verification pitfalls.nly small button radii. If the user says the text is "too shouty," reduce max heading size, increase line-height toward ~1, and reduce aggressive negative tracking before changing copy. If they ask for Hermes-style grain/procedural backgrounds on this kind of landing page, add it as subtle background atmosphere only; remove foreground HUD/evidence cards and label strips when feedback calls them clutter. Beware `.landing-subtle-noise > * { position: relative }`: it can override absolute hero nav/overlays and push the video column below the fold; use an inner grid wrapper or `!absolute` only where needed, then verify with a screenshot at the reported viewport.

For Pathway's Spinlink/Nuno-inspired homepage, a polished pass should add restaurant-specific operational texture, not just bigger typography: visible top nav, a stronger editorial hero, concrete operating signals/metrics, before-vs-after framing, and an evidence-style Patty card over the kitchen media (e.g. "Patty noticed / Prep risk tonight"). Keep it restrained: thin borders, flat cream/green blocks, no gradients/pills/cards-for-everything.
### Pathway landing page redesigns: match the reference, not generic SaaS polish
When redesigning the public landing page from hospitality/editorial references, treat the reference's proportions and typography as constraints. Do not add gradients, glow, glass, over-rounded cards, or pill-heavy SaaS garnish unless the reference actually uses them. Inspect computed styles when possible; for the Nuno/Spinlink-style reference, the right direction was a condensed Times-like serif for headings, Aileron/Inter-like sans body/nav, flat black/cream/beige blocks, thin borders, square-ish panels, and only small button radii. If the user says the text is "too shouty" or flags the hero `h1` as too large, reduce max heading size, increase line-height toward ~1, and reduce aggressive negative tracking before changing copy.

For the accepted Pathway/Spinlink-inspired landing direction, keep the hero cleaner than a dashboard: strong split text/video composition, simple text-link CTAs, no hero HUD/evidence card unless explicitly requested, and no generic signal/ticker strip like `Sales / Labor / Purchases` if the user says it feels like garnish. Add Hermes/Pathway atmosphere as a subtle background layer, not a full control-room overlay: procedural grid/noise + warm radial atmosphere on dark sections, visible only enough to add texture. If a landing chat input looks inert, add a small blinking caret affordance inside the empty textarea/input wrapper so users understand they can type; placeholder text alone may not read as interactive.

For a pre-demo Patty experience on the landing page, reuse the public landing-chat seam (`/api/landing-chat` + `src/components/landing-chat.jsx`) and add an explicit embedded mode if needed. Keep the interaction as a polished editorial section — explanatory copy on one side, flat chat panel on the other — instead of dropping in the authenticated Patty app shell. See `references/pathway-landing-page-editorial-redesign.md` for the concrete design and verification pitfalls.

When the user asks to compare a Pathway landing branch against a live inspiration/reference site, judge concrete polish rather than generic "looks nice" mush: visual specificity, narrative rhythm, editorial texture, typography/hierarchy, hero media intent, CTA/nav maturity, and brand fit versus raw polish. If browser automation times out on the local Next route, use a deterministic headless Chrome screenshot and inspect that image; do not pretend curl is visual verification. See `references/landing-page-reference-comparison.md` for the Spinlink/Nuno comparison pattern and reporting style.

## Bug class: `/api/issues` read-time freshness can crash on stale/type-mismatched references
`/api/issues` does more than list DB rows: it enriches issues and runs read-time
freshness filtering before pagination. That means one bad issue row can 500 the
whole page for only the affected business. When the log shows Postgres `22P02`
(`invalid input syntax for type uuid`) with a numeric-looking value, trace every
freshness/enrichment query that feeds an id into a UUID column — do NOT start in
the React list. Concrete unit-conversion trap: `issue_type:"unit_conversion"`
can target either an ingredient UUID (`ingredient_unit_conversions.ingredient_id`)
OR a canonical SKU numeric id (`sku_unit_conversions.canonical_sku_id`). The
freshness code must choose the table from `details.ingredient_id` /
`details.canonical_sku_id` and `entity_type`, then normalize units the same way
as the write path. Pin with API-route tests for both states: SKU-targeted issue
stays visible when no SKU conversion exists; it hides when a matching
`sku_unit_conversions` row exists. Same family: `sku_link` freshness must only query
`recipes.ingredient_id` with valid UUID ingredient ids, and `/api/issues/[id]`
must guard every UUID-backed entity/parent lookup before `.eq()` (`dish_id`,
`inventory_session_id`, `ingredient_id`, `snapshot_id`). See
`references/pathway-issues-unit-conversion-freshness.md`.

## Bug class: `/issues` freshness predicates must respect entity target type
`GET /api/issues` runs read-time freshness filtering before pagination, so a bad
predicate can 500 the whole page for a tenant. For `unit_conversion` issues, do
not assume `entity_id` is always an ingredient UUID. Some production rows are
SKU-targeted (`entity_type: "sku"`, `entity_id: "56503"`,
`details.canonical_sku_id: 56503`). Querying
`ingredient_unit_conversions.ingredient_id = "56503"` throws Postgres `22P02`
because that column is UUID. The root fix is target classification: ingredient
UUID → `ingredient_unit_conversions.ingredient_id`; numeric canonical SKU id →
`sku_unit_conversions.canonical_sku_id`. Add API-route regression tests proving
SKU-targeted unit-conversion issues return 200 and hide only when the matching SKU
conversion exists. See `references/pathway-issues-unit-conversion-freshness.md`
for the concrete bug shape, SQL probe, and test recipe.

## Bug class: `/issues` read-time freshness can crash on mismatched id domains
Pathway `/issues` does read-time freshness filtering before pagination, and those
predicates often query live tables using ids stored on old issue rows. Treat the
`entity_type`/`details` target as the source of truth before querying. A concrete
trap: `unit_conversion` issues can target either an ingredient UUID or a numeric
canonical SKU id. Do NOT blindly send `issue.entity_id` to
`ingredient_unit_conversions.ingredient_id`; SKU-shaped rows like
`entity_type:"sku", entity_id:"56503"` will produce Postgres `22P02` because
`ingredient_id` is UUID. The clean fix is target dispatch: ingredient UUID →
`ingredient_unit_conversions.ingredient_id`; numeric SKU id or
`details.canonical_sku_id` → `sku_unit_conversions.canonical_sku_id`. Be careful
with unit normalization: ingredient conversion rows are stored with trimmed unit
strings such as `fl oz`, so read-time direct DB predicates must preserve spaces
(`trim().toLowerCase()`), while SKU conversion units use their own lowercased
storage. Do not reuse fuzzy duplicate-detection normalization that strips
non-alphanumerics unless you normalize both sides in memory. Pin with `/api/issues`
tests for both "SKU conversion missing → issue stays visible", "SKU conversion
exists → issue hides", and "ingredient compound unit like `fl oz` hides when the
matching ingredient conversion exists." See `references/issues-unit-conversion-freshness-uuid.md` for the prod
repro, SQL blast-radius probe, and regression shape.

## Bug class: two count sources diverge ("all caught up" while items are listed)
A recurring Pathway `/issues` bug: a header/badge count is derived from ONE data
source while the body list is rendered from the UNION of that source plus another.
Concretely, the briefing header's "Open" count and "You're all caught up" headline
came only from `summary.status_counts.open` (triaged issue ROWS from `/api/issues`),
but the worklist body also renders **virtual issues** — purchase/invoice review
items streamed live from the pipeline-review endpoints by `usePurchaseIssues` and
mapped to issue-shaped cards (they have no DB row, so they're absent from
`summary`). Result: header says "all caught up" while N unmatched products sit in
the list below. This is the same family as the `nextjs-app-conventions`
"rows-in-DB-but-page-shows-nothing" silent bugs — a derivation that ignores a
data source — just inverted (body shows them, header ignores them). When you see a
zero-state / count that disagrees with what's rendered, check whether the body
merges a SECOND source (a hook, a virtual-issues list) that the count never learned
about. The fix is to fold the second source's count into the derivation (here:
`extraOpenCount`, passed in the open view only — high/handled views must NOT absorb
virtual issues since they carry no severity and are never auto-resolved), and pin
it with a regression test asserting "0 triaged + N virtual ≠ all caught up."

## Pitfalls
- **Worktree path resolution differs across tools.** In a herdr worktree the
  app is at `<worktree>/my-app/`. The `read_file`/`patch`/`write_file` tools
  resolve from the WORKTREE ROOT — prefix paths with `my-app/`. But
  `search_files` resolves from `my-app/` itself — use BARE paths (`./tests/...`,
  `vitest.config.mjs`) there. The `terminal` tool persists `cd` across calls, so
  a `cd my-app` earlier in the session changes where later bare commands run.
  When confused, run `pwd` and an absolute `find <worktree-root> -name X` to
  re-anchor before guessing. **Two concrete failure symptoms of getting this
  wrong:** (1) a `write_file` with a `my-app/` prefix while the tool already
  resolves under `my-app/` produces a stray `my-app/my-app/...` double-path file
  — `ls` for it, `mv` it to the right place, and `rmdir` the empty stray dirs;
  (2) repeated `search_files` "Path not found" on `my-app/src/...` triggers the
  tool-loop warning after ~3-4 tries. The robust fix once you've been bitten:
  stop using relative prefixes entirely and pass ABSOLUTE paths
  (`/Users/.../<worktree>/my-app/...`) to `read_file`/`write_file`/`patch` — they
  always resolve, no cwd guessing. Confirm a file's real location with a terminal
  `find` from a known absolute cwd, not by trial-and-error prefixing.
- **"Write tests for everything" on a big PR is a trap.** Don't blanket-test a
  5000-line PR. Triage: (1) async hooks with race conditions, (2) new/modified
  API routes touching DB+auth, (3) pure lib logic — in that value order.
  Components/tiles with no existing render harness are LOWEST value and highest
  setup cost. Present the menu and let the user pick scope before writing files.
- **PR bodies can lie about test coverage.** A PR claiming "unit tests pass" may
  list a test file in its diff that doesn't exist on disk. Verify with
  `search_files` before trusting the PR's verification section.
- **The suite has PRE-EXISTING failures — establish the baseline before blaming
  yourself.** Running `npm test` after adding files will likely show failures in
  unrelated files (this branch had 24 failing across 9 files: distributors,
  price-trends, recipe-modifiers, production-schedule, chat-input-validation,
  etc.). Before concluding YOUR change broke something, `git stash push -u my-app/tests/`
  (or stash all your work), run the clean suite, record the failure count, then
  pop. If the count is identical, the failures are pre-existing and not yours.
  Report the baseline failures to the user as a separate finding — don't fix them
  unless asked (that's a different task than "write tests for this PR").
- **Check the worktree isn't stale before testing against it.** A herdr worktree
  branch can be many commits behind origin and literally MISSING files the PR
  lists as added. Before writing tests: `git fetch origin <branch>` then
  `git rev-list --left-right --count HEAD...origin/<branch>`. If behind and the
  tree is clean, `git merge --ff-only origin/<branch>` so you're testing current
  code, not a snapshot. (`git ls-tree origin/<branch> <path>` confirms a file
  exists upstream even when it's absent locally.) Never commit or push as part of
  this — CLAUDE.md forbids unprompted git writes; a clean fast-forward of an
  already-tracking branch is fine, a commit is not.
- **Route/env tests must defend against CI-provided env leakage.** If a route
  chooses behavior from optional env vars, `beforeEach` should delete every
  optional selector that could change endpoint precedence, not just the var under
  test. For Patty Smart Mode this means clearing both `PATTY_AGENT_SERVICE_URL`
  and `PATTY_HERMES_SERVICE_URLS` before each case, then explicitly setting them
  in tests that need them. Prove robustness by running the targeted suite with a
  simulated leaked env var, e.g.
  `PATTY_HERMES_SERVICE_URLS='{"biz-1":"https://leaked.example.com"}' npx vitest run tests/api/patty-chat.test.js`.
- **When testing prod-backed Pathway worktrees, `.env.local` means `.env.local` — not the whole env pantry.** If the user says to use the correct/prod env, do not blindly symlink both `.env.local` and `.env.development.local`. A stale `.env.development.local` can override the intended database and leave you testing copy/staging while claiming prod. Link/remove env files deliberately, restart Next fully, and verify the startup banner. The correct prod-only state should show `Environments: .env.local`. If it shows `.env.development.local, .env.local`, you are not done — remove the development env and restart again.
- **Don't run `next build` over a live same-worktree `next dev` server.** If a
  full build appears to sit forever or times out with no useful failure while a
  dev server is running from the same `<worktree>/my-app`, stop only that dev
  server, rerun `npm run build`, then restart dev after the build passes. The
  useful lesson is not "Next is broken"; it is avoiding `.next` contention during
  PR verification. See
  `references/pathway-reports-async-loading-and-build.md` for the concrete
  `/reports` verification sequence.
- **After mixing build/dev, a running dev server can serve 500s from stale `.next`
  manifests.** Symptom: `curl /reports` or `/` returns 500 and the dev log shows
  `ENOENT ... .next/server/.../build-manifest.json` or
  `app-build-manifest.json`. Treat this as cache rot, not an app failure: kill the
  affected same-worktree dev process, `rm -rf my-app/.next`, restart with the
  usual Pathway env symlinks, then verify the route again with curl. Do not report
  the page as down until you have performed this clean restart check.
- **Prod-data dev verification: `.env.development.local` can poison the kitchen.**
  Next loads `.env.development.local` in `next dev` and it can override `.env.local`
  with copy/staging DB values. When the user wants the PR branch pointed at the
  real/prod-like app env, symlink or copy ONLY `my-app/.env.local` unless they
  explicitly ask for `.env.development.local`; remove any existing
  `.env.development.local` symlink in that worktree, restart the visible dev pane,
  and verify the dev log says `Environments: .env.local` (not both files). If it
  says both, you are not testing the env the user asked for — stop and fix it.

## Committing & pushing the tests (only when explicitly asked)
CLAUDE.md forbids unprompted git writes. Stage/commit/push ONLY after the user
says so. When they do:
- Stage just your test files explicitly by path (`git add my-app/tests/...`) —
  never `git add -A`. Run `git status --porcelain` first and confirm nothing
  stray (no source changes, no accidental double-`my-app/my-app/` dir from the
  path-resolution gotcha) is about to ride along.
- Use the repo's **categorised commit message** convention (from CLAUDE.md):
  group the body under `Feature additions:` / `Feature modifications:` /
  `Bug fixes:` headers. A test-only commit is typically all `Feature additions:`
  (the new test files) plus a `Feature modifications:` line if you also touched
  shared infra (e.g. "Add maybeSingle() to the supabase test mock").
- After push, VERIFY it actually landed: `git status -sb | head -1` should show
  the branch level with origin, and `git rev-list --count @{u}..HEAD` should be
  `0`. Quote the `old..new` ref range from the push output back to the user.
- When the user asks "did you push?" — don't assert from memory; run the verify
  commands above and show the output.

### Secrets sanity before/around commits (MCP keys live in Hermes, not the repo)
If a new MCP server (e.g. Render) was wired up this session, its API key lives in
`~/.hermes/config.yaml` (under the `mcp`/server block as an `Authorization:
Bearer ...` header), NOT in the project repo. To confirm nothing key-shaped is
tracked or staged: `git grep -lI -iE "rnd_[a-z0-9]{20,}|RENDER_API_KEY" HEAD` and
`git diff --cached | grep -iE "render|rnd_"` — beware false positives on the
literal word "render" appearing in code/comments (re-render). `~/.hermes/` is the
user's Hermes home, separate from the repo, so it can't ride along on a PR.

## Agent/reviewer validation hygiene for UI-visible Pathway changes

For Patrick/Patapop or any remote reviewer reviewing a UI-visible Pathway change, keep the evidence labels precise:

- Real browser verification means Playwright/MCP/browser automation, screenshot evidence, or DOM inspection through an actual browser runtime.
- Curl, Python `urllib`, or raw HTTP checks against `localhost` are only route-health/dev-server smoke. They do not prove the hydrated UI rendered or that a user can click the changed controls.
- If the dev server cannot run because of disk, symlinked `node_modules`, Turbopack root issues, middleware edge runtime errors, or other local environment blockers, say exactly: “browser/UI verification was not performed,” then list the attempted command(s), port(s), HTTP status/errors, and the substitute evidence (targeted tests, code path inspection, partial build output).
- Do not let an “approved review” summary imply visual verification happened when it did not. Approval based on code review + targeted Vitest/lint is acceptable for tiny copy/chip changes only when the browser blocker is explicit.

## Agent worktree dependency hygiene

When Pathway web is being edited by a deployed multi-worker agent (Patrick/Patapops, remote VM, or any setup with many git worktrees), do not install a fresh `node_modules` in every worker worktree by default. A correct git worktree can still waste gigabytes if `npm ci` recreates dependencies locally.

Use this order:

1. Check disk: `df -h . /workspace`.
2. Symlink only env files when needed, usually `my-app/.env.local`; remove/avoid `.env.development.local` unless explicitly required.
3. Never symlink dependency directories such as `node_modules`, `.next`, `.turbo`, caches, or build outputs between worktrees/checkouts.
4. If deps are absent and the task is small copy/UI-only, run lightweight checks first (`git diff --check`, targeted source inspection, existing lint/tests only if already available) and report limited validation rather than filling the VM.
5. If full validation truly requires deps and disk is healthy, run the repo's normal install command in that worktree or validate from a prepared non-worker checkout. Do not create dependency symlinks.

## Reviewing Patapop handoffs for Pathway web

When a Patapop blocks with `review-required`, separate stale blockers from real blockers. Re-inspect the commit, re-run the narrow validation the card claims passed, then resolve anything that became unblocked since the worker ran.

For GitHub push blockers on Patrick/Patapop worktrees, source Patrick's generated runtime env before retrying; the worker may have run before the App token fix or before regenerated profile envs existed:

```bash
set -a; . /var/data/hermes/.env; set +a
cd /workspace/<worker-worktree>
git ls-remote origin HEAD
git push -u origin HEAD
git status -sb
git rev-list --count @{u}..HEAD
```

If push now works, update the Kanban task/comment and keep any remaining validation blockers separate. For tiny UI-copy prompt changes, a focused static-render/component test plus targeted `next lint --file ...` can be acceptable substitute evidence when full `next build` and browser verification are genuinely blocked by VM disk/dev-server constraints, but report that trade-off explicitly instead of calling the task fully green.

## Browser verification evidence: curl is not a browser

For UI-visible changes and reviewer cards, keep evidence labels brutally precise:

- `curl`, Python `urllib`, or plain HTTP 200 checks are **route/server health smoke**, not browser/UI verification.
- Static render tests (`renderToStaticMarkup`) can prove labels/props/callback wiring, but they are not visual/responsive/browser checks.
- Real browser verification means Playwright/browser tooling, browser screenshots, DOM inspection from a browser context, or equivalent local browser automation.
- If a dev server fails before browser automation can inspect the page, say exactly: `browser verification not performed; dev-server/browser runtime blocked`.

Reviewer wording rule: do not write “browser checked” or imply visual approval unless a browser tool actually loaded the route. Use wording like `browser/dev-server smoke attempted via HTTP and failed` when only curl/urllib happened. This matters because a Kanban task can be “approved review” based on code + tests while still lacking browser verification.

## Verify
- `cd my-app && npm test` runs the whole suite; `npx vitest run tests/api/foo.test.js`
  for one file. Tests should pass in the node environment with no browser.
