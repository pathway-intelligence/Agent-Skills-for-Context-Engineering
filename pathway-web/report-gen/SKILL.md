---
name: report-gen
description: Use when the user invokes `/report-gen <brief>` or otherwise asks for a styled PDF report. Produces a Pathway-branded PDF on any topic — sales, labor, inventory, P&L, marketing, ad-hoc analysis, executive memo, whatever. Resolves what data is needed, gathers it (delegating to /sales-data, /procurement-data, etc. when the topic matches their domains), drafts the content as Typst markup using the bundled `template.typ`, and compiles to PDF. The cover and visual style stay constant; only the section content and the `report-kind` label change.
license: MIT
allowed-tools: Bash, Skill, Read, Write, Edit
---

# /report-gen — styled PDF report generator

This skill turns a brief into a Pathway-branded PDF. Runs end-to-end with: `/report-gen <brief>`.

`<brief>` can be anything — `/report-gen labor week of May 13 for E+ROSE`, `/report-gen Q2 sales recap for the network`, `/report-gen inventory audit at wash-park`, `/report-gen ad-hoc memo on cocktail attach rates`. The skill figures out what data is needed and what shape the report takes.

## Prerequisites

These CLI tools must be on PATH; `./setup.sh` at repo root installs them on macOS/Linux:

- **`typst`** — PDF compiler. Mac: `brew install typst`. Linux: package manager or `cargo install typst-cli`.
- **`pdftoppm`** (poppler) — optional, only used by the in-skill PNG sanity-check. Mac: `brew install poppler`. Linux: `apt install poppler-utils`. If missing, skip the preview step and trust `pdfinfo`.
- **Supabase MCP** — must be connected in the session (the skill calls `execute_sql` / `list_tables`). Each developer configures their own credentials.

If `typst` is missing at compile time, install it and rerun — don't try to substitute another renderer.

## Lock-in rules

1. **Lead with cards, not prose.** The body uses the bundled helpers — `kpi-grid` for a strip of headline numbers, `insight-card` for the "what stands out" findings, `recommendation-card` for actions, and `data-table` for any tabular rollup. Walls of paragraph text are a smell; one short summary paragraph per section is plenty, then cards / tables.
2. **Cover stays as-is.** Deep-green panel, three editorial lines, 2×2 stats. Don't touch the cover styling.
3. **No meta-narration in the PDF.** Per `~/.claude/CLAUDE.md` — never include "what changed from earlier," "methodology revisions," "the honest read," or any self-referential framing. The reader sees the deliverable, not the process.
4. **Numbers come from the database (or from the user), not the page.** Never quote a number you didn't pull. If a slice can't be computed cleanly, say so plainly and skip — don't fabricate.
5. **No back cover, no Contents page.** Sample is cover → numbered sections in order.
6. **Run `typst compile` at the end.** Do not hand the user a `.typ` without confirming it renders. PDF-info or render the first page before reporting done.

## Step 1 — Parse the brief

From the user's prompt, extract:

- **Topic** — what's the report ABOUT? (labor, sales, inventory, P&L, marketing, custom analysis, etc.)
- **Subject** — WHO is it for / about? (a single restaurant, a group, the whole network, an internal team)
- **Period** — what time range?
- **Audience signal** — operator, executive, board, customer? Tone follows.
- **Specific asks** — any tables, charts, comparisons the user mentioned?

If any of these is genuinely ambiguous and you can't make a reasonable default, ask one clarifying question. Otherwise pick the most sensible default and proceed.

Map the topic onto `report-kind` for the cover eyebrow:

| Brief mentions… | `report-kind` |
|---|---|
| labor / staffing / overtime | `Workforce` |
| sales / revenue / mix | `Sales` |
| inventory / counts / waste | `Inventory` |
| P&L / prime cost / margin | `P&L` |
| food cost / COGS / purchases | `Cost` |
| marketing / promo / channel | `Marketing` |
| reviews / NPS / customer | `Customer` |
| anything else | `Briefing` |

## Step 2 — Resolve the subject

Try to settle scope from the brief itself; only ask when something is genuinely ambiguous.

### 2a — Find the business

Look up matches by name, joined to `businesses`:

```sql
SELECT
  rl.restaurant_id,
  rl.restaurant_name,
  rl.business_id,
  b.business_name,
  rl.address,
  rl.timezone
FROM restaurant_locations rl
LEFT JOIN businesses b ON b.business_id = rl.business_id
WHERE (rl.restaurant_name ILIKE '%<arg>%' OR b.business_name ILIKE '%<arg>%')
  AND rl.active_status = true
ORDER BY b.business_name, rl.restaurant_name
LIMIT 20;
```

(If `businesses` is named differently in this schema, `list_tables` once and use the real name.)

Pick the business automatically when it's obvious:

- All matches share one `business_id` → that's the business. Move on.
- Brief explicitly named the business (e.g. "E+ROSE", "the wash-park group") and one match dominates → use it.

Only ask the user when the same name fragment really does collide across two unrelated businesses. Then list the businesses and let them pick.

### 2b — Pick the restaurant(s)

Within the chosen business:

- One active location → use it.
- Multiple locations and the brief implies a rollup ("the group", "the network", "all locations", or the brief is plural / network-level by tone) → include every active location for that `business_id`.
- Multiple locations and the brief points at one ("at Brentwood", "for the Gulch location") → use the matched one.
- Multiple locations and the brief is genuinely ambiguous → list them and ask which one (or all).

Save: `business_id`, `business_name`, `restaurant_ids[]`, `restaurant_names[]`, `n_locations` — these feed the cover.

### 2c — Drop empty locations quietly

If the topic is workforce/sales/inventory etc., the relevant source table may not have rows for every location in the period. When pulling data in Step 4, just exclude locations with zero rows for the period and note the exclusion in passing — don't gate the whole report on a confirmation prompt. Stop only if **zero** locations have data, in which case tell the user plainly and offer the closest workable alternative (different period, different topic).

## Step 3 — Pick the period

Defaults if not stated in the brief:

| Topic | Default period |
|---|---|
| `Workforce` | last full payroll week |
| `Sales` | last full ISO week (Mon–Sun) |
| `Inventory` | most recent count session |
| `P&L` / `Cost` | last full month |
| `Marketing` | last 4 weeks |
| else | last 7 days |

Announce the chosen period and proceed.

## Step 4 — Gather the data

Use the most fitting existing skill rather than hand-rolling SQL:

| If topic is… | Delegate the data pull to… |
|---|---|
| sales / revenue / orders / forecasts | `/sales-data` |
| inventory / SKUs / purchases / food cost | `/procurement-data` |
| labor / time punches | run SQL directly via the Supabase MCP — there is no dedicated skill yet |
| anything that needs the web (competitor prices, public menus) | `/pathway-browse` |
| anything else | direct SQL via the Supabase MCP, using the tables you already know |

Gather enough for:

1. **A cover stats row of 2–4 pairs.** Convention: period first, then a count (locations / items / events), then 2 key context numbers.
2. **One headline summary paragraph** stating what happened and what stands out.
3. **One or two structured tables** — usually a location-level or item-level rollup.
4. **2–4 numbered sections** (executive summary → findings → recommendations is a safe shape).

Don't pull more than you'll use. Keep the report scannable, not exhaustive.

## Step 5 — Draft the Typst report

Read `<this-skill-dir>/template.typ` to confirm the available helpers:

- `report(...)` — main wrapper. Called via `#show: report.with(...)`.
- `kpi-grid(items, columns: 4)` — row of headline KPI cards. Items are `(label, value, delta, tone)` dicts. Lead the Executive Summary with this.
- `kpi-card(label, value, delta: none, tone: "neutral")` — single card when you need one in isolation. `tone` ∈ `"neutral" | "good" | "warning" | "bad"`.
- `insight-card(title, body, tone: "neutral")` — colored stripe + tone-colored title + body. Use for the "what stands out" findings. 2–4 stacked makes a strong Key Findings section.
- `recommendation-card(index, body)` — numbered mint circle + body. Drop them into a 2-column `grid(columns: (1fr, 1fr), …)` for the Recommendations section.
- `callout(body, title: none, icon: "?")` — boxed mint pull-quote with a brand-colored border and icon chip. One per section, max — reserve for the operator readout.
- `data-table(columns: …, rows: …)` — sans-serif bordered table with a tinted header row. `rows` is positional; the first row is the header.

### Authoring template

Write the report file to a temp dir alongside a copy of `template.typ`:

```bash
WORKDIR=$(mktemp -d -t reportgen-XXXX)
cp ~/.claude/skills/report-gen/template.typ "$WORKDIR/template.typ"
cat > "$WORKDIR/report.typ" <<'TYP'
#import "template.typ": report, callout, data-table, kpi-grid, insight-card, recommendation-card

#show: report.with(
  title: "<formal title used for PDF metadata>",
  subtitle: "<period_label>",
  brand: "Pathway",
  report-kind: "<Workforce | Sales | Inventory | P&L | Cost | Marketing | Customer | Briefing>",
  company: "<restaurant / group / topic name — will be uppercased>",
  tagline: "<one editorial sentence — the angle, not the dates>",
  cover-stats: (
    (label: "Period", value: "<period_label>"),
    (label: "<Count Label>", value: "<count>"),
    (label: "<Headline Metric 1>", value: "<value>"),
    (label: "<Headline Metric 2>", value: "<value>"),
  ),
)

= Executive Summary

<One short paragraph — what happened and what stands out. 2–4 sentences max.>

#kpi-grid((
  (label: "<Metric 1>", value: "<value>", delta: "<+8% WoW>", tone: "good"),
  (label: "<Metric 2>", value: "<value>", delta: "<−2% WoW>", tone: "warning"),
  (label: "<Metric 3>", value: "<value>", delta: "<flat>",    tone: "neutral"),
  (label: "<Metric 4>", value: "<value>", delta: "<+12%>",    tone: "good"),
))

#v(0.5cm)

#callout(title: "Operator readout")[
  <One sentence with the call to action.>
]

== <First sub-section — usually the location-level rollup>

#data-table(
  columns: (2.2fr, 1fr, 1fr, 1fr, 1.1fr),
  (
    ("<Col 1>", "<Col 2>", "<Col 3>", "<Col 4>", "<Col 5>"),
    ("<row1c1>", "<row1c2>", "<row1c3>", "<row1c4>", "<row1c5>"),
    // ...
  ),
)

= <Section 2 — Key Findings>

== <2.1 What stands out>

#insight-card("<Finding A title>", "<one or two-sentence body>", tone: "warning")
#v(8pt)
#insight-card("<Finding B title>", "<body>", tone: "bad")
#v(8pt)
#insight-card("<Finding C title>", "<body>", tone: "neutral")

== <2.2 Optional benchmarks or comparisons>

#data-table(columns: (…), rows: (…))

= Recommendations

#grid(
  columns: (1fr, 1fr),
  column-gutter: 10pt,
  row-gutter: 10pt,
  recommendation-card(1, "<Action 1 — tied to a card or row above.>"),
  recommendation-card(2, "<Action 2.>"),
  recommendation-card(3, "<Action 3.>"),
  recommendation-card(4, "<Action 4.>"),
)
TYP
```

Conventions:

- **Lead each section with the visual, not prose.** Executive Summary → 1 paragraph + KPI grid + callout. Key Findings → insight-cards (one per finding). Recommendations → 2-col grid of recommendation-cards. Tables for location/item rollups.
- **Dollar signs need escaping** in Typst markup mode: write `\$41.2K`, not `$41.2K`. Inside string literals (card args, table cells passed as plain strings) you don't escape.
- **Tone discipline.** `good` = green (positive movement / on-target), `warning` = orange (attention needed), `bad` = red (problem), `neutral` = grey (informational). Don't paint everything one color.
- One callout per major section, max. The operator readout is its canonical use.
- For non-restaurant briefs (executive memo, internal analysis), keep `brand: "Pathway"` and set `company` to the topic name (e.g. `"NETWORK PRICING"`, `"OPS REVIEW"`).
- Charts: if a single chart materially carries the story, generate it as an SVG outside the skill and embed via `image("chart.svg", width: 100%)`. The template doesn't ship a chart helper — KPI grids + tables carry most reports.

## Step 6 — Compile and verify

```bash
cd "$WORKDIR" && typst compile report.typ
pdfinfo report.pdf | grep -E '^(Title|Pages):'
```

If compile fails:

- "expected expression, found `$`" → escape a dollar sign in markup.
- "the argument `rows` is positional" → drop the `rows:` keyword, pass the tuple positionally.
- "unclosed delimiter" → almost always a `$` in a paragraph that needs `\$`.

Render to PNG for a visual sanity check:

```bash
pdftoppm -png -r 100 report.pdf "$WORKDIR/page" -f 1 -l 1
```

Confirm the cover has the deep-green field, three left-aligned lines, hairline + 2×2 stats below. If the hero overflows, the `company` value is too long for 2/3 width — shorten or use an acronym.

## Step 7 — Hand over the PDF

Move the artifact to a known path:

```bash
mv "$WORKDIR/report.pdf" ~/Desktop/<slug>-<kind>-report.pdf
```

Reply with one short sentence pointing to the file. Do not paste the Typst source in chat.

## Quick reference — template helpers

```typst
// Main wrapper (call once at the top via show)
#show: report.with(
  title: str,
  subtitle: str | none,
  report-kind: str,         // "Sales" | "Workforce" | "P&L" | "Briefing" | …
  company: str,             // big hero on cover (uppercased)
  tagline: str,             // editorial line under hero
  cover-stats: array of (label, value) dicts,  // 2–4 items
  brand: str,               // default "Pathway"
  include-cover: bool,      // default true
)

// Body helpers
#callout(body, title: none)              // italic block-quote with left rule
#sidenote(body, dy: -0.4em)              // small margin note
#data-table(columns: (…), rows: (…))     // hairline table
```

## Out of scope

- Charts. If a chart materially carries the story, draft an SVG separately and `image()` it. For most reports, tables + concise prose carry it better than a chart.
- Multi-restaurant comparison reports, unless the brief explicitly asks for it.
- Anything that requires an actual back cover, contents page, or alternate visual identity — that's a different template.
