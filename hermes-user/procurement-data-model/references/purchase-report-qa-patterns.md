# Purchase report QA patterns

Use this when reconciling restaurant purchase CSV/report outputs against source purchase tables.

## Weekly CSV vs table reconciliation

- Treat weekly CSV totals as an output artifact, not source truth. Reconcile back to `purchases_actual` by invoice date, vendor/distributor, location, SKU, and created/backfill date.
- For latest-week anomalies, check daily invoice-date coverage first. A weekly aggregate can silently exclude Sunday/last-day rows even when the table has them.
- Compare the CSV's latest-week total to the sum of source rows for the intended date window. If Mon-Sat matches the CSV and Sunday exists in the table, the report cutoff/window is wrong.
- Always distinguish invoice_date coverage from created_at/backfill timing. A current report may change a prior week because rows with prior invoice_date were created later.

## Vendor leakage pattern

When a bread/purchase report is supposed to be vendor-specific, explicitly verify distributor/vendor scoping:

- Join to `distributors` (or use the table's real vendor column) and filter to the intended vendor, e.g. `d.distributor_name = 'BREAD Artisan Bakery'`.
- Check for bread-like SKUs from other vendors that can bucket into the same normalized bread type, e.g. gluten-free ciabatta from Nature's Produce being bucketed as `Ciabatta`.
- If a prior-week total changes between report runs, diff by `(week, location, bread_type)` and then query source rows for the changed week with vendor, SKU, invoice_number, invoice_date, total_cost, and created_at.

## Email/internal preview QA style

- Keep the deterministic proof-check summary short: status, latest week, latest spend, coverage, and one main finding.
- Do not show implementation/provenance tables like `Proof-check details` unless the user explicitly asks for debugging evidence.
- Patty/agentic review should be a status line plus ~5 bullets. No section soup.
- Bold only important blockers, dollar amounts, percentages, missing/underreported/bug language, and send/no-send status.
