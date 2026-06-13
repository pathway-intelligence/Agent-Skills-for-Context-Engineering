---
name: pathway-metric-pdf-exhibits
description: Build compact Pathway-style PDF metric exhibits from verified restaurant/POS data. Use when the user asks for a small data-only PDF/report with charts/tables, especially baseline-vs-latest or week-vs-week comparisons from Toast/Supabase data.
version: 1.0.0
metadata:
  hermes:
    tags: [pathway, pdf, metrics, reports, sales-data, verification]
---

# Pathway Metric PDF Exhibits

Use this skill for small Pathway-style PDF metric exhibits: one-page or two-page data-only PDFs with restrained charts/tables and a verified data contract. This is not a narrative deck skill and not a recommendation generator.

## Core rule

Separate the data contract from the visual pass.

1. Define every metric, source table, date field, timezone, filters, and formulas before rendering.
2. Pull all report values from one canonical query/output.
3. Generate the PDF from that output only.
4. If the user changes a metric/window, rerun the data query and regenerate; do not hand-edit isolated labels or mix old spreadsheet baselines with database pulls.
5. When the user says “beautify” or critiques visual quality, preserve the data contract and only restyle the artifact.

## Data contract checklist

Before making the PDF, record:

- Business/location names and IDs.
- Source table/view, e.g. `order_actual`.
- Date field: use exactly what the user requested. If they say not `business_date`, use `sent_date` converted to the business timezone.
- Timezone and window semantics: local-time inclusive start / exclusive end is preferred for timestamp fields.
- Filters: order source, void handling, location scope, row exclusions.
- Whether each metric is observed or modeled.

For Toast delivery reports from Pathway Supabase:

- Delivery rows: `order_actual.order_source = 'API'`.
- Exclude voided rows: `coalesce(void_flag, 'false') <> 'true'`.
- Average order value / basket value: `sum(net_price) / count(distinct order_id)`.
- Items/order: item rows divided by distinct orders, unless the user explicitly asks for quantity-based items/order.
- Adjacent-week comparison: compare latest 7 local dates to the immediate prior 7 local dates, not an older pilot baseline.

## Net delivery margin %

Do not assume planned markup if the user asks for observed margin.

Observed markup:

```text
m_observed = delivery_revenue / same_period_non_API_menu_price_equivalent_revenue
```

Net delivery margin %:

```text
0.85 - 0.35 / m_observed
```

Where:

- `delivery_revenue` comes from delivery rows (`order_source = 'API'`) and `net_price`.
- `same_period_non_API_menu_price_equivalent_revenue` is delivery item quantity multiplied by same-location, same-period non-API unit price for the same menu item.
- `0.85` reflects 15% delivery commission retained after commission.
- `0.35` is the food-cost assumption.

Label this as `Net delivery margin %`; if any part is formula-based, note the formula in the artifact.

## Design rules

Use the Pathway warm house style:

- Canvas: `#F5F3F0`.
- Surface cards: `#FBFAF8`.
- Tinted containers: `#EEF3EF`.
- Ink: `#2D2A26`; headings/key numbers: `#1F1D1A`.
- Sage/green: `#4A7C59` / `#1B4332`.
- Amber for attention: `#FBF1DE` / `#9A6B16`.
- Borders over shadows; no decorative gradients.
- Use pill geometry for badges/deltas and rounded cards.
- Keep it data-only if the user asks for “just the data”: no rollback/hold/recommendation language.

## Verification proof

When a user questions correctness, produce an audit trail before arguing:

- Raw daily rows for the full date range.
- Period totals used in the report.
- Boundary-day proof for first and last days.
- Formula inputs and computed outputs.
- Text extract of the rendered PDF to prove the file matches the query output.

See `references/every-little-thing-delivery-markup-audit.md` for the session pattern that motivated these guardrails.
