# Sales Momentum Report Pattern

Use this when asked to "cook something" or produce a quick sales-performance artifact from Pathway sales data.

## Scope

Default to a business-level report when the user gives freedom and no location. Pick a business with meaningful recent `order_actual` volume, then compare the latest complete 28-day `business_date` window against the prior 28 days.

## Data slices

Use `order_actual` filtered by:
- `business_id`
- non-null `business_date`
- `coalesce(void_flag, 'false') <> 'true'`

Core slices that make an operator-useful report:
1. Summary: sales, distinct orders, qty, active locations, AOV for current vs prior window.
2. Location table: current sales, prior sales, orders, dollar change, percent change, AOV. Rank decisions by dollar change, not percent alone.
3. Weekday table: current vs prior sales/orders by ISO weekday to identify timing-specific interventions.
4. Menu group table: current vs prior sales/qty to show category demand movement.
5. Item movers: top gainers and decliners by absolute dollar change.
6. Order source: current vs prior sales/orders, but treat labels cautiously if source strings are uneven.

## Recommendation logic

- If sales are down but AOV is up, frame the issue as traffic/order-count or location execution before basket-value panic.
- Avoid chain-wide discount recommendations unless backed by source/channel and margin context.
- Top-line percent changes are not enough; prioritize GM action by absolute dollar drag.
- For item winners, recommend margin/prep validation before featuring.
- For item losers, recommend checking availability, menu placement, channel mix, and execution before discounting.
- For weak weekdays, recommend targeted tests instead of blanket discounting.

## Deliverables

For a polished artifact, generate:
- PDF rendered from HTML
- HTML source
- Markdown summary for quick reading
- JSON/TSV backing data for auditability

If using the PDF report skill, visually verify cover, executive summary, a dense table page, and action plan page. A common CSS guard is `* { box-sizing: border-box; }` so a full-bleed cover with negative margins does not create a stray blank page.
