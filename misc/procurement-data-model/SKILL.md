---
name: procurement-data-model
description: "This skill should be used when the user mentions"
version: 1.0.0
author: Claude import
license: private
metadata:
  hermes:
    tags: [imported, claude]
---

# Procurement Data Model

## Mental Model

There are two types of costs in the system:

### Actual Costs
Derived from real purchase transactions.

```
purchases_actual → canonical_sku → inventory_snapshots
```

The only way to calculate actual costs is through the `purchases_actual` table. When a restaurant buys something, that purchase flows through and updates costs on the `canonical_sku` table.

### Theoretical Costs
Derived through ingredient linking for recipe costing.

```
canonical_sku ← restaurant_distributors_sku → ingredients → recipes
```

The `restaurant_distributors_sku` table is a **linking table**. It links a SKU to an ingredient. This link is what enables theoretical recipe cost calculations.

---

## Cost Sources

Costs appear in multiple columns with different sources. **Priority: latest → legacy → llm**

| Cost Type | Source | When Populated |
|-----------|--------|----------------|
| `*_latest` | Purchases pipeline | Ongoing with each purchase |
| `*_legacy` | Initial onboarding | One-time when restaurant is first set up |
| `*_llm` | AI estimate | Rarely used, essentially a guess |

### How Latest Costs Get Populated

1. Restaurant makes a purchase from a distributor
2. Invoice arrives via email
3. Invoice is ingested by the purchases pipeline
4. Line items are inserted into `purchases_actual`
5. Each line item is matched to an existing SKU OR a new SKU is created in `canonical_sku`
6. The `*_latest` cost fields are updated on the matched/created SKU

### How Legacy Costs Get Populated

When a restaurant is first onboarded, costs are imported from their existing system. These populate the `*_legacy` fields and serve as fallback when no purchase data exists yet.

### LLM Costs

AI-generated guesses. Not actively used. Ignore unless specifically relevant.

---

## Table Purposes

| Table | Purpose |
|-------|---------|
| `purchases_actual` | Raw purchase transactions from ingested invoices |
| `canonical_sku` | Master SKU table - the source of truth for SKU definitions and costs |
| `restaurant_distributors_sku` | **Linking table** - connects SKUs to ingredients for recipe costing |
| `inventory_sessions` | Groups inventory counts into sessions |
| `inventory_snapshots` | Individual inventory line items within a session |
| `recipes` | Recipe definitions - links dishes to ingredients with quantities |
| `ingredients` | Master ingredient list |
| `ingredient_unit_conversions` | Unit conversion factors per ingredient |

---

## Key Relationships

```
purchases_actual.sku_id → canonical_sku.id
restaurant_distributors_sku.canonical_sku_id → canonical_sku.id
restaurant_distributors_sku.ingredient_id → ingredients.ingredient_id
recipes.ingredient_id → ingredients.ingredient_id
recipes.sku_id → canonical_sku.id
inventory_snapshots.canonical_sku_id → canonical_sku.id
inventory_snapshots.ingredient_id → ingredients.ingredient_id
ingredient_unit_conversions.ingredient_id → ingredients.ingredient_id
```

---

## Scoping Rules

### business_id
Use for multi-location restaurant groups. Scopes data across all locations owned by a business.

### restaurant_id
Use when data needs to be scoped to a specific location.

**Tables that may need restaurant_id filtering:**
- `purchases_actual`
- `canonical_sku`
- `restaurant_distributors_sku`
- `inventory_sessions`
- `inventory_snapshots`

---

## Important Notes

### restaurant_distributors_sku
- This is a **linking table** - it links SKU ↔ ingredient
- The `is_preferred` flag exists but should NOT be used as a default filter
- Primary purpose: enable theoretical recipe cost calculations by connecting SKUs to ingredients

### Procurement report QA pitfalls
- For vendor-specific purchase reports, verify the source SQL filters the intended vendor/distributor explicitly (e.g. by joining `distributors` and checking `distributor_name`), not just SKU/category text. Bread-like SKUs from another vendor can leak into bread-type buckets and create false week-over-week changes.
- When comparing weekly purchase CSVs, always reconcile the latest week against invoice-date coverage in `purchases_actual`; weekly CSV rows can hide a missing day. A 6-day Mon-Sat latest week compared to prior 7-day Mon-Sun weeks is **not safe to send** without regeneration or disclosure.
- Investigate inconsistencies at three levels: row-key diff (`Week, Location, Bread_Type`), vendor/SKU provenance in `purchases_actual`, and invoice-date coverage/day counts for the affected week.

### canonical_sku
When comparing weekly purchase/report CSVs and a prior week changes after a newer export, treat it as a procurement data QA problem, not just arithmetic.

Required checks:
1. Compare by `(Week, Location, Bread_Type/SKU bucket)` and isolate exact row-level deltas before explaining anything.
2. Check whether changed historical-week rows were late-ingested by querying `purchases_actual.created_at` versus `invoice_date`.
3. Check vendor/distributor scope explicitly. If the report is vendor-specific, join/filter on `distributors.distributor_name` (or the report’s canonical vendor field) rather than relying on SKU/bread-type names alone.
4. Watch for non-target vendors whose SKU names contain the same bucket term (example class: gluten-free ciabatta from another vendor getting bucketed as `Ciabatta`). This is vendor leakage, not a real change in the target vendor’s report.
5. For customer-facing vendor-specific reports, use the target-vendor-only totals; all-vendor totals may be more complete but wrong for that scoped report.

Evidence standard:
- State the exact delta, affected locations/SKUs, vendor names, invoice dates, and ingestion/created dates.
- Only call a report “correct” after confirming whether the intended scope is all vendors or a named vendor.

### canonical_sku
- This is the **master SKU table**
- Contains both legacy and latest costs
- Updated by the purchases pipeline when new purchases come in

### Procurement reporting pitfalls
- For vendor/distributor-specific reports, do **not** rely on SKU-name matching alone. Explicitly join/filter the distributor (`purchases_actual.distributor_id -> distributors.distributor_id`, preferably by stable ID or exact `distributor_name`) before applying item-name rollups. Otherwise bread-like or produce/vendor SKUs can leak into a report intended for a single distributor.
- When comparing weekly purchase exports, late-ingested invoices can legitimately change prior invoice-date weeks. Determine whether the report should be invoice-date complete, ingestion-snapshot exact, or distributor-only before calling either export "wrong."
- For scheduled SQL reports with internal preview flows, distinguish the customer send path from the internal preview render path. If the user asks for an internal preview email, call the preview renderer (`render_sql_report_preview`-style path) instead of the normal scheduled customer send path.

### recipes
- When a report is described as vendor/distributor-specific, filter explicitly through `purchases_actual.distributor_id → distributors.distributor_id` and the distributor name/id. Do not rely on SKU-name patterns alone; other vendors can have matching bread-like or ingredient-like SKU names and contaminate historical weeks.
- Back-dated invoices can change already-reported weeks because reports usually bucket by `invoice_date`, not ingestion date. If two exports disagree for a historical week, compare row-level deltas and check `created_at`/`updated_at` plus vendor/distributor before declaring the later export correct.
- Example pitfall: Ggiata Bread Artisan weekly bread report should explicitly require `d.distributor_name = 'BREAD Artisan Bakery'`; otherwise Nature's Produce gluten-free ciabatta rows bucket under `Ciabatta` and inflate the 05/25/2026 week.
- When fixing this class of report, update the scheduled SQL source of truth (not only a scratch/test copy), run the SQL against the relevant DB, and verify a known affected historical week at aggregate level before emailing or opening a PR.

### recipes
- Each row represents one ingredient in a recipe (not the whole recipe)
- Rows are grouped by `dish_id`
- `is_active` flag exists for filtering active recipes
- `IsSubRecipe` indicates if this is a sub-recipe used in other recipes

---

## Weekly Export Comparison / Backfill Triage

When comparing two purchase-derived weekly CSV exports for the same vendor/category and an older week changes between export dates, first suspect late-ingested invoices/backfills — not arithmetic errors.

Workflow:
1. Compare rows by stable key: `Week + Location + product/bread type`.
2. Summarize total delta in units and spend, then list only changed keys.
3. Query `purchases_actual` for the affected business, invoice week, and SKU/vendor terms. Include a `LIMIT` for exploratory queries.
4. Check `created_at` / `updated_at` against the export dates. If rows have invoice dates in the old week but `created_at` after the first export, the later export is more complete.
5. Distinguish regular product rows from newly included related SKUs that roll up to the same category/bread type. Example pattern: Gluten Free Ciabatta (`Bread (Ciabatta Loaf) Glu/Free`) can roll up under `Ciabatta` and change historical weekly Ciabatta totals.
6. Report invoice numbers, locations, net units, net spend, and created date as evidence. Watch for credits/negative quantities; use net sums.

Pitfall: Do not call the two CSVs “inconsistent” until you verify whether the later file simply includes invoices ingested after the earlier export. That is a backfill / data freshness issue, not necessarily a calculation bug.

---

## Detailed Schemas

For complete column definitions, see:
- @references/schema-purchases.md
- @references/schema-skus.md
- @references/schema-inventory.md
- @references/schema-recipes.md

For vendor issue automation patterns, especially Sysco missing-price/preferred-link triage, see:
- @references/sysco-vendor-issue-automation.md

For internal purchase/report preview QA — concise Patty review formatting, proof-check summarization, CSV-vs-table reconciliation, vendor leakage, and exact missing-day arithmetic — see:
- @references/internal-purchase-report-preview-qa.md

For purchase report QA, CSV-vs-table reconciliation, vendor leakage, late/backfilled rows, and concise internal-preview formatting, see:
- @references/purchase-report-qa-patterns.md

---

## Purchase Report QA Principles

When validating purchase reports, especially customer-facing weekly bread/vendor reports:

1. Treat the CSV/report as an output artifact, not source truth. Reconcile suspicious totals back to `purchases_actual` with invoice_date, vendor/distributor, location, SKU, invoice_number, total_cost, and created_at/backfill timing.
2. Check latest-week daily coverage before interpreting spend movement. A weekly CSV may be missing a whole day (often Sunday) even when source table rows exist.
3. Verify vendor-specific reports with an explicit distributor/vendor filter. Bread-like SKUs from another vendor can bucket into the same normalized bread type and contaminate totals.
4. For prior-week inconsistencies, diff by `(Week, Location, Bread_Type)` first, then query the exact changed week/source rows to explain the delta.
5. Internal preview QA should be concise: show only relevant proof-check metrics and a short Patty review (status + about 5 bullets). Avoid proof-detail tables and verbose section soup unless debugging is requested.

For internal weekly purchase-report preview QA, CSV-sourced preview workflow, concise Patty review formatting, missing-day checks, and vendor leakage patterns, see:
- @references/weekly-bread-report-preview-qa.md

For comparing purchase/procurement report CSV exports, investigating old-week inconsistencies, vendor leakage, late-ingested purchase rows, and sending actual Patty/internal previews from supplied CSVs, see:
- @references/purchase-report-csv-comparison.md

For comparing weekly purchase CSV exports, explaining prior-week inconsistencies, ingestion lag/backfills, vendor leakage, and proof-checking internal procurement reports, see:
- @references/weekly-purchase-report-qa.md
