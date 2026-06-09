---
name: internal-report-previews
description: Render and QA internal preview emails for Pathway reports, especially CSV/table-backed weekly operational reports with Patty send-safety review.
version: 1.0.0
author: Hermes Agent
license: private
metadata:
  hermes:
    tags: [pathway, reports, email, qa, patty, procurement]
---

# Internal Report Previews

Use this when the user asks for an internal preview email, report preview, Patty report, send-safety review, or CSV/table-backed report analysis before customer send.

## Core rule

Send the actual internal preview, not a separate explanation memo. If the user provides a CSV or table as the data source, pass those rows through the preview renderer/path and attach the same CSV output. Do not substitute a hand-written comparison email unless they explicitly ask for one.

## Workflow

1. Identify the exact data source the user wants treated as current report data.
   - If they provide a CSV, read that CSV and pass its `columns` and `rows` into the preview rendering path.
   - If they ask to compare against table data, query the underlying source table separately for QA context, not as a replacement for the provided CSV.
2. Render through the internal-preview path with proof-check enabled and Patty/send-safety review enabled.
3. If Patty must investigate, let it use read-only purchase/report tools, but keep final email concise.
4. Attach the rendered CSV output.
5. Verify the plain text contains both proof-check output and `Patty review:` before saying it was sent.

## Patty review format preference

The user wants the Patty block to be terse and dashboard-like. Default shape:

```text
Status: NOT_SAFE_TO_SEND
- Bullet 1.
- Bullet 2.
- Bullet 3.
- Bullet 4.
- Bullet 5.
```

Rules:
- No section soup: avoid `Summary`, `Evidence checked`, `Warning explanations`, `Concerns`, `Recommended next check` unless the user explicitly asks.
- Exactly ~5 top-level bullets is ideal.
- One sentence per bullet; if extra context is needed, use an em dash in the same bullet.
- No nested bullets.
- Keep it email-skimmable; don’t narrate the investigation.

## Email formatting preference

Make the Patty block legible and visually consistent with dashboard cards:
- Bigger body font around 15px, line-height around 1.5.
- System/dashboard font stack: `-apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, Arial, sans-serif`.
- Spacious white panel with light border and rounded corners.
- Larger title/status badge than regular table text.
- Bold important bits: status, dollar amounts, percentages, and blocker words like `missing`, `underreported`, `incorrect`, `bug`, `must fix`, `not safe`.

## QA checks for weekly operational CSVs

For weekly aggregated CSVs, verify what the week row hides:
- Invoice-date coverage by day in the source table.
- Whether latest week has the same day count as prior weeks.
- Location and bread/product type coverage.
- Vendor/distributor scope for vendor-specific reports.
- Row-key diffs vs prior export: `Week, Location, Bread_Type` or equivalent.

If the latest CSV has Mon-Sat only while source data has Sunday rows, mark the preview `NOT_SAFE_TO_SEND`. The customer-facing issue is structural underreporting, not business performance.

## Common pitfalls

- Do not tell the user “comparison sent” when they asked for “internal preview.” Wrong dish.
- Do not bury Patty’s conclusion under five section cards. The review is a send/no-send call, not a research paper.
- Do not trust weekly totals without day coverage checks.
- Do not infer vendor scope from SKU names alone; verify distributor/vendor provenance.

## References

- `references/weekly-purchase-preview-qa.md` — concrete QA pattern for CSV-vs-table weekly purchase previews.
