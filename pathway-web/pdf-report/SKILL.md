---
name: pdf-report
description: |
  Render a polished, priority-ranked customer-facing PDF report from
  structured findings. Mechanical skill — you supply the content
  (cover meta, recommendations, data tables, action plan); the skill
  supplies the HTML scaffold, the print styles, the Chrome headless
  render command, and the per-page PNG verification step.
  Use when another skill (ubereats-audit, price-optimization, qa,
  audit, retro, etc.) has finished its analysis and needs to ship a
  customer- or stakeholder-facing PDF deliverable.
---

# pdf-report

Renders a multi-page PDF report (cover, executive summary, prioritized detail cards, appendices, action plan) from structured inputs. The skill is **mechanical** — it does not generate analysis or recommendations. Those come from the calling skill or the user.

## When to use it

Use this when you have:
- A title, subtitle, and metadata block for the cover
- A list of recommendations (each with priority, title, what/why/impact)
- Optional appendices with data tables
- Optional action plan with owners and effort

Don't use this for:
- One-off short documents (a markdown file is fine)
- Anything where the reader wants the raw data, not a finished artifact
- Internal notes — this is for customer-facing or stakeholder deliverables

## Step 1: Confirm the structured inputs

Before touching HTML, you should have these pieces nailed down:

| Section | What you need |
|---|---|
| Cover | Eyebrow line, title (1–4 words), subtitle, 4 meta key/value pairs, footer line |
| Executive summary | One-paragraph lede + table rows (priority pill, change name, why-it-matters, expected impact) |
| Detail cards | For each: priority tag, headline, "What," "Why," "Expected impact," optional embedded table |
| Appendices | Section title, lede, one or more data tables |
| Action plan | Rows: priority, change, owner, effort, dependency |

If any of these are loose, lock them down before you start writing HTML. **Do not invent content to fill gaps.**

## Step 2: Copy the template and fill it in

The canonical scaffold lives at `template.html` in this skill's directory. Read it, then write your filled version to `/tmp/<report-slug>.html`.

The template is structured as one `<div class="page">` per logical section, with `page-break-after` between sections and `page-break-inside: avoid` on cards. Cover bleeds to the page edge via a negative-margin trick that works with Chrome's `@page` margin.

Fill order:
1. Cover block — eyebrow, title, subtitle, meta grid, footer
2. Executive summary lede + table
3. P0 / P1 / P2 cards
4. Appendices
5. Action plan + cumulative-impact table

## Step 3: Render the PDF with Chrome headless

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="<absolute-output-path>" \
  "file:///tmp/<report-slug>.html"
```

**Why Chrome and not ReportLab / wkhtmltopdf / Puppeteer:**
- Chrome respects CSS `@page` rules, `page-break-*`, and modern CSS layout
- It ships everywhere a Mac dev box already has Chrome installed
- `--no-pdf-header-footer` strips the default URL / timestamp footer
- File output is one command, no Python or Node dependency

If the user is on Linux/CI, swap the binary for `google-chrome` or `chromium`.

## Step 4: Verify visually before declaring done

The HTML can pass and still ship a broken-looking PDF (column overflow, page breaks inside cards, table headers smashed, fonts swapped). Verify every page:

```bash
# Requires PyMuPDF (fitz) — usually available; otherwise pdftoppm from poppler
python3 -c "
import fitz
doc = fitz.open('<output-path>')
import os; os.makedirs('/tmp/pdf-preview', exist_ok=True)
for i, page in enumerate(doc):
    pix = page.get_pixmap(dpi=110)
    pix.save(f'/tmp/pdf-preview/page-{i+1:02d}.png')
print(f'Pages: {len(doc)}')
"
```

Then read 3–4 representative pages (cover, exec summary, a card page, the action plan) via the Read tool. Look for:
- Cover gradient bleeds to all four edges (no white frame)
- Exec summary table doesn't have a single row orphaned on the next page header
- Cards don't break mid-card
- Data tables don't have header text crushed into one another
- Numeric columns are right-aligned and tabular
- No emoji slipped into the output

If any of those fail, edit the HTML and re-render.

## Style rules (non-negotiable)

These apply to every report this skill produces:

1. **Zero meta-narration in the deliverable.** No "previously I said," no "this report does not use," no "methodology revisions." The reader is the recipient, not the engagement history. (See `~/.claude/CLAUDE.md` — "Customer-facing deliverables contain zero meta-narration.")
2. **No emojis** — anywhere in the output.
3. **No "verification note" / process exposition** — the reader doesn't need to see your iteration.
4. **Brand voice in any descriptive copy** — take it from the customer's own website or product, not generic AI copy.
5. **Every claim with a number gets a table** — never assert a lift, a unit count, or a price without a backing row the reader can audit.
6. **Tabular numerals + right-alignment** — use `.num` class on all numeric `<td>`. Use `font-variant-numeric: tabular-nums` (already in template).
7. **Colour with intent** — green = good / standard, amber = priority watch, brick-red = flagged outlier. Don't decorate beyond this palette without a reason.

## Inputs the calling skill must hand off

If you are designing a new caller for this skill, hand off content in this shape:

```python
{
  "cover": {
    "eyebrow": "LET FOOD BE THY MEDICINE",      # all-caps tagline, optional
    "title": "Every Little Thing\nWash Park",   # supports \n for line break
    "subtitle": "Uber Eats storefront audit & growth plan",
    "meta": [
      {"label": "Location", "value": "1058 South Gaylord Street\nDenver, CO 80209"},
      {"label": "Channel", "value": "Uber Eats — Delivery storefront"},
      {"label": "Listing rating", "value": "4.5 ★ (190+ ratings)"},
      {"label": "Period analyzed", "value": "Trailing 28 days (through May 17, 2026)"},
    ],
    "footer": "Prepared for Green Collective leadership · Pathway · May 2026",
  },
  "exec_summary": {
    "lede": "<one paragraph>",
    "rows": [
      {"pri": "P0", "change": "...", "why": "...", "impact": "$1,500–$2,500"},
      ...
    ],
  },
  "cards": [
    {
      "pri": "P0", "num": "#1", "title": "Reset the listing identity",
      "what": "...", "why": "...", "impact": "...",
      "table": {"headers": [...], "rows": [...]}  # optional
    },
    ...
  ],
  "appendices": [
    {"eyebrow": "APPENDIX A", "title": "Pricing", "lede": "...",
     "tables": [...], "callouts": [...]}
  ],
  "action_plan": {
    "lede": "...",
    "rows": [{"pri": "P0", "change": "...", "owner": "...", "effort": "...", "dep": "..."}],
    "impact_summary": [{"bucket": "P0", "lift": "$3,600 – $5,800"}, ...]
  }
}
```

The template uses plain HTML, so a calling skill can also just emit HTML directly into the placeholders. Don't over-engineer a templating layer if you only need to ship one report.

## Common pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Cover has a white frame around the green | `@page` margin is left intact; cover doesn't bleed | Cover `.cover` div uses `margin: -0.6in -0.55in` (negative of the `@page` margin) — already in template |
| ReportLab output looks broken | Wrong tool | Don't use ReportLab. Use Chrome headless on HTML |
| Table column header text smashed together | Columns too narrow + CSS `white-space: nowrap` somewhere | Remove nowrap; widen header cells; reduce font-size of the `<th>` if needed |
| Card splits across two pages | Default break behavior | Already handled — every `.card` has `page-break-inside: avoid` |
| Page count differs run-to-run | Content reflowed; tables grew | Re-verify visually. Padding for one extra row of every long table is wise |
| Emojis showing as squares | Font fallback to a font without emoji glyphs | Don't put emojis in the report. (Rule 2 above.) |
| Numbers don't line up in tables | Mixed proportional digits | Use `.num` class on every numeric `<td>`; template sets `font-variant-numeric: tabular-nums` |
| PDF font doesn't match local rendering | Chrome substituted a font | The template uses system fonts (`-apple-system, "Inter", Helvetica`) that exist on macOS, Linux and Windows |
| `pdftoppm` not installed during verification | Some envs lack poppler | The verification snippet above uses PyMuPDF (`fitz`); fall back to `pdftoppm` if `fitz` import fails |

## What this skill does NOT do

- It does not generate analysis. The caller decides what the recommendations are.
- It does not score / rank items. Priority assignment is the caller's job.
- It does not write copy. The "Why it matters" sentences come from the caller.
- It does not pull data. SQL / scrapes happen upstream.
- It does not upload anywhere. The PDF lands on the local filesystem; the caller can hand the path back to the user or invoke `gws-drive-upload` separately.
