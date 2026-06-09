# Weekly Purchase Report QA

Use this when comparing two weekly purchase CSV exports or explaining why a prior week changed between report runs.

## Core pattern

1. Compare the same week across both exports by stable business dimensions:
   - week start/date bucket
   - location / restaurant
   - item or bread type / SKU label
   - vendor / distributor if present
   - quantity and spend totals
2. Identify rows present in the later export but absent in the earlier export.
3. Check whether the newly present rows were created or ingested after the earlier export timestamp.
4. Treat prior-week changes as likely ingestion lag/backfill until proven otherwise; do not call it a report bug without row-level evidence.
5. Check vendor leakage explicitly. If the report is meant to cover one vendor, filter by distributor in SQL rather than relying on item names.

## Ggiata bread report lesson

A 05/25 week inconsistency between the 2026-06-01 and 2026-06-08 Ggiata bread CSVs was explained by late-ingested Nature's Produce gluten-free ciabatta rows. They were not present at the 06/01 export time and appeared in the 06/08 export. The later report was correct given the data available then; the inconsistency was ingestion lag/backfill, not a calculation bug.

For Bread Artisan-only reporting, the SQL should join distributors and filter to the intended distributor (for example `d.distributor_name = 'BREAD Artisan Bakery'`) so non-Bread-Artisan items such as Nature's Produce gluten-free ciabatta do not leak into the report.

## Proof-checks that help future reports

- Latest completed week coverage: expected locations × expected item types.
- Previous-report handoff: the prior report's latest week should appear as the next report's previous week, otherwise flag a continuity gap.
- Missing location/item combinations.
- Large week-over-week swings, but explain them only with concrete row-level/vendor evidence.
- Include CSV attachment for auditability when emailing internal previews.

## Communication rule

When the user asks why a week changed, answer with the concrete delta first: which rows/vendors/items were added or removed, when they appeared, and whether the later export is correct. Keep the explanation short unless they ask for the full audit.