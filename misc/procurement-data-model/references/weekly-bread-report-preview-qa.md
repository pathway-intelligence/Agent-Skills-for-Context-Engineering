# Weekly purchase report internal preview QA

Use this when generating or debugging internal previews for weekly purchase CSV/report emails, especially bread/purchase reports.

## User-facing workflow lesson

When the user asks for the internal preview, send the actual internal preview email generated through the report preview renderer. Do not send a separate ad-hoc comparison email unless they explicitly ask for that format.

For a CSV-sourced preview:
1. Read the CSV into `columns` and `rows`.
2. Call the existing internal preview path with those exact rows, e.g. `ReportExecutor.render_sql_report_preview(..., columns=columns, rows=rows, include_proof_check=True, include_agentic_review=True)`.
3. Attach the rendered CSV output from the preview path.
4. Add a small internal note that the preview was rendered from the provided CSV, not fresh SQL output.
5. Verify the plain text contains both proof-check content and `Patty review:` before reporting success.

## Patty review format preference

For email previews, Patty review should be brutally concise:

```
Status: NOT_SAFE_TO_SEND
- Bullet 1
- Bullet 2
- Bullet 3
- Bullet 4
- Bullet 5
```

Rules:
- Exactly one status line plus about five top-level bullets.
- No separate sections like Summary, Evidence checked, Warning explanations, Concerns, Recommended next check.
- No nested bullets unless absolutely necessary; prefer one em dash inside the bullet.
- Each bullet should cover only material send-safety facts: send/no-send, root cause, strongest evidence, customer risk, next action.

## Data QA patterns from bread report debugging

Weekly aggregate CSVs can hide missing-day problems. Compare the CSV latest-week total against invoice-date totals from the purchase table.

Example check:
- If the latest week is 06/01 and the CSV total equals Mon-Sat but the table has Sunday 06/07 rows, the CSV/report is undercounting the latest week.
- The correct conclusion is not merely “spend dropped”; it is “not safe to send because the latest week is structurally missing a day.”

Vendor leakage pattern:
- If a Bread Artisan report changes after late ingestion, inspect vendor/distributor and SKU names for bread-like rows from other vendors.
- Example: Nature’s Produce `Bread (Ciabatta Loaf) Glu/Free` can be bucketed as Ciabatta and contaminate a Bread Artisan-only report unless the query explicitly filters distributor/vendor.

## Verification before final response

Before telling the user the preview email is correct:
- Confirm Gmail/API send result has `ok: True` and a message id.
- Confirm preview plain text includes `Patty review:`.
- Confirm proof-check content appears in the preview.
- If the user requested a provided CSV as source, confirm the row count matches that CSV and the email subject/body states it is CSV-sourced.
