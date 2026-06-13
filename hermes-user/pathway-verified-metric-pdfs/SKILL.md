---
name: pathway-verified-metric-pdfs
description: Build small Pathway-style data-only PDF metric exhibits from restaurant/POS data with a verified data contract, restrained editorial design, and audit proof for every number. Use for pilot trackers, delivery/order metric readouts, margin exhibits, and any customer-facing PDF where the user is likely to challenge data correctness.
version: 1.0.0
metadata:
  hermes:
    tags: [pathway, reports, pdf, metrics, verification, data-quality]
---

# Pathway Verified Metric PDFs

Use this skill when creating or revising a small Pathway-style PDF report where the output is mostly metrics, tables, and simple charts. This is for high-trust data exhibits, not narrative decks.

## Non-negotiable workflow

1. **Lock the data contract before design.** State the source table/view, restaurant IDs, date field, timezone, filters, and whether each metric is observed or modeled.
2. **Compute every displayed number from one source of truth.** Do not mix CSV baselines, spreadsheet baselines, and DB recomputations unless the user explicitly declares which is canonical.
3. **Use the user-requested date field.** For POS orders, `business_date` and `sent_date` can differ. If the user says to use order timing, use `sent_date` converted to the restaurant timezone.
4. **Keep modeled metrics labeled.** If a number uses assumptions, call it modeled or show the formula. Do not present planned assumptions as observed store performance.
5. **Generate audit proof before final.** Save a text audit with raw rows/totals and extract PDF text to prove the rendered PDF matches the query.
6. **Render and visually inspect the PDF.** Verify no clipping, no off-page overflow, and full-page background treatment before reporting done.

## Data contract checklist

Before writing HTML/CSS, write down:

- Restaurant/business/location IDs.
- Source table/view and connection context.
- Date field: `sent_date`, `business_date`, invoice date, etc.
- Timezone and exact window boundaries.
- Inclusion/exclusion filters, especially order source and void flags.
- Baseline window and latest/comparison window.
- Which values are observed directly and which are modeled.

If the user provided a tracker CSV, decide explicitly whether it is:

- **Layout/context only**, while all numbers are recomputed from DB; or
- **Canonical baseline**, while latest is pulled from DB.

Never silently mix the two.

## POS date-window rule

When using `sent_date`, convert to the business timezone and use half-open windows:

```sql
(sent_date at time zone 'America/Denver') >= timestamp '2026-06-04 00:00:00'
and (sent_date at time zone 'America/Denver') < timestamp '2026-06-11 00:00:00'
```

This includes all of 6/4 and all of 6/10 in local business time. Avoid UTC calendar boundaries unless UTC is explicitly requested.

## Observed markup / net delivery margin pattern

For delivery markup pilots, do not assume all stores achieved the planned markup. Compute observed markup when possible:

```text
observed_markup = delivery_revenue / same-period non-API menu-price-equivalent revenue
net_delivery_margin_pct = 0.85 - 0.35 / observed_markup
```

Where:

- `delivery_revenue` comes from delivery/API order rows.
- `base_equivalent_revenue` is delivery item quantity multiplied by same-period non-API unit price for the same menu item/location.
- `0.85` means revenue after 15% commission.
- `0.35` is the assumed food cost numerator.

A fixed planned markup like `1.10` or `1.15` produces identical margin percentages for every store by construction. Only use fixed markup if the report is explicitly modeling the plan, not measuring observed performance.

## Audit proof file

For high-stakes/customer metric PDFs, write `/Users/<user>/Downloads/<slug>_audit_<date>.txt` with:

- DB identity / source statement.
- Location ID lookup.
- Raw daily rows used.
- Period totals used in the report.
- Boundary-day inclusion proof.
- Formula notes.
- `pdftotext` extract of the rendered PDF.

The final response should include both the PDF path and audit path.

## Visual rules for tiny data exhibits

- Keep to one page when possible.
- If the user asks for data only, omit recommendations, rollbacks, and narrative judgment.
- Avoid fat SaaS cards, generic dashboard chrome, badges, and excessive colored backgrounds.
- Use Pathway warmth: cream canvas, dark green/charcoal ink, restrained red only for material negative variance.
- For edge-to-edge background, set `@page { margin: 0 }`, make an explicit `8.5in x 11in` sheet, and put padding inside the sheet.
- Avoid wide 7-column tables in portrait; split into per-location compact tables when needed.
- Verify the rendered PDF as an image and with `pdftotext`.

## Reference

See `references/delivery-markup-pilot-verification.md` for the session pattern that motivated this skill: Toast/Supabase delivery metrics, sent-date windows, observed markup, and audit proof.
