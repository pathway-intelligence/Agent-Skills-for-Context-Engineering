# Purchase report CSV comparison and Patty/internal preview workflow

Use this when comparing two exported purchase/procurement report CSVs, especially when the user asks why a prior week changed or wants a Patty/internal preview from supplied CSV files.

## Core workflow

1. Treat the supplied CSV paths as the source of truth for the comparison.
   - Read both files directly.
   - Compare schema, row counts, date/week coverage, and rolling-window adds/drops.
   - Use exact row keys such as `(Week, Location, Bread_Type)` before summarizing totals.

2. Isolate the disputed period first.
   - Compute old vs new totals for the week/date in question.
   - Break the diff down by location, product/bread type, and row key.
   - Produce a small diff CSV when emailing the result.

3. Verify against source purchase data when possible.
   - Query `purchases_actual` scoped by `business_id` or restaurant locations.
   - Join `restaurant_locations`, `distributors`, and `canonical_sku`/SKU columns as needed.
   - Always include tight date filters and LIMITs for exploratory queries.
   - Check `invoice_date`, `created_at`, `invoice_number`, vendor/distributor, SKU name, quantities, and total cost.

4. Look specifically for late/backfilled rows and vendor leakage.
   - If an old week changes in a newer export, compare newly ingested purchase rows whose `created_at` is after the older export but whose `invoice_date` falls inside the old week.
   - If the report is vendor-scoped, verify the SQL/report filters by distributor/vendor explicitly. Do not infer scope from SKU names alone.
   - A non-target vendor SKU bucketed into a generic product group is report contamination, not a true target-vendor change.

5. Patty/internal preview expectations.
   - If the user asks for the Patty report or actual internal preview using supplied CSVs, run the actual internal preview/report rendering path against those exact CSV inputs. Do not hand-roll a lookalike email unless the real path is impossible.
   - If using `MenuManagerAgent`, `send_message()` only sends the prompt. Collect the answer with `receive_response()` and concatenate `AssistantMessage`/`TextBlock` content. A return value from `send_message()` is not the report text.
   - If agent collection fails, say so explicitly; do not silently substitute a manual report while calling it Patty.

## Output style

- Lead with the exact diff and root cause.
- Include evidence: file paths compared, totals before/after, changed rows, DB rows/source checks.
- For customer-facing recommendations, state whether the report is safe to send and what filter/source should be used.
- Keep Patty/internal-preview cards concise and evidence-backed; causes require strong support, otherwise say what check is still needed.
