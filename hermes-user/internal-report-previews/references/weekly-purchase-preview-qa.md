# Weekly purchase preview QA

Use this pattern when a weekly purchase report CSV changes unexpectedly or an internal preview must be verified against source purchase tables.

## Deterministic comparison

1. Parse both CSVs with exact decimal handling for units/spend.
2. Compare totals for the affected week.
3. Diff at the report row key, usually:
   - `Week`
   - `Location`
   - `Bread_Type` / product bucket
4. Group diffs by location and product bucket to isolate the moving slice.

## Source-table reconciliation

For Pathway procurement reports, source truth is `purchases_actual` plus restaurant/location and distributor/SKU joins.

Check:
- `invoice_date::date` coverage for the latest week.
- row count and distinct invoice count by day.
- units and spend by day.
- distributor/vendor and SKU names for changed buckets.
- late ingestion via `created_at::date` when an older week changes in a newer export.

## Vendor leakage pattern

Symptom: a vendor-specific report changes because another vendor has a bread-like SKU mapped into the same report bucket.

Fix/check:
- Join `distributors` and filter explicit `distributor_name`, instead of relying only on SKU/category text.
- Explain the customer-facing difference as vendor leakage, not true spend movement.

## Missing latest-day pattern

Symptom: latest week shows a large spend drop, but source data has another invoice day not represented in the CSV.

Example logic:
- CSV latest week total equals Mon-Sat source totals.
- Source table also has Sunday invoices.
- Prior weeks were Mon-Sun.

Conclusion:
- Mark `NOT_SAFE_TO_SEND`.
- State that the CSV underreports latest week and creates misleading WoW comparison.
- Either regenerate with the full week or disclose/standardize week length.

## Patty review output

Keep Patty concise:

```text
Status: NOT_SAFE_TO_SEND
- Latest week is missing Sunday data — source table has 06/07 invoices not included in CSV.
- CSV underreports spend by $X / Y% versus source table.
- Prior weeks use seven days, so WoW decline is structurally misleading.
- Spike/dip explanation is high-confidence only if supported by invoice history.
- Regenerate full-week report before customer send.
```
