# Delivery markup pilot data contract pattern

Use this reference when building a Pathway PDF exhibit for Toast/API delivery metrics such as delivery order count, items/order, observed markup, and net delivery margin %.

## Correct sequence

1. Resolve restaurant IDs and timezone.
2. Choose the date field explicitly.
   - If the user wants business-local operational time, use `sent_date at time zone restaurant_timezone`.
   - Use inclusive-start/exclusive-end timestamp windows:
     - baseline: `>= 2026-05-13 00:00`, `< 2026-06-04 00:00`
     - latest: `>= 2026-06-04 00:00`, `< 2026-06-11 00:00`
3. Query observed delivery rows from `order_actual` with `order_source = 'API'` and non-void rows.
4. Save the query result to TSV/JSON.
5. Render the PDF from that saved artifact, not from hand-edited constants.
6. Verify PDF text extraction matches the artifact.
7. If challenged, produce an audit file with SQL, daily rows, period totals, boundary-day proof, and PDF text extract.

## Core SQL skeleton

```sql
with params as (
  select timestamp '<baseline_start> 00:00:00' as baseline_start_local,
         timestamp '<latest_start> 00:00:00' as latest_start_local,
         timestamp '<latest_end_plus_1> 00:00:00' as latest_end_exclusive_local,
         '<location_tz>'::text as tz
), locs as (...),
scoped as (
  select
    l.restaurant_name,
    oa.restaurant_id,
    oa.order_id,
    oa.order_source,
    oa.menu_item,
    oa.qty,
    oa.net_price,
    oa.sent_date,
    (oa.sent_date at time zone (select tz from params)) as sent_local
  from order_actual oa
  join locs l on l.restaurant_id = oa.restaurant_id
  cross join params p
  where oa.sent_date is not null
    and (oa.sent_date at time zone p.tz) >= p.baseline_start_local
    and (oa.sent_date at time zone p.tz) <  p.latest_end_exclusive_local
    and coalesce(oa.void_flag, 'false') <> 'true'
), perioded as (
  select *,
    case
      when sent_local >= (select baseline_start_local from params)
       and sent_local <  (select latest_start_local from params) then 'baseline'
      when sent_local >= (select latest_start_local from params)
       and sent_local <  (select latest_end_exclusive_local from params) then 'latest'
    end as period
  from scoped
)
```

## Observed metrics

For delivery/API rows:

```text
raw_orders       = count(distinct order_id)
weekly_orders    = raw_orders * 7 / baseline_day_count  -- baseline only when latest is 7 days
item_rows        = count(*)
items_per_order  = item_rows / raw_orders
delivery_revenue = sum(net_price)
```

## Observed markup and net delivery margin

Do not use planned markup constants (`m=1.10`, `m=1.15`) when the user asks for observed/latest data. That makes stores have the same margin by construction.

Observed markup:

```text
base_unit_price         = same-period non-API sum(net_price) / sum(qty) for same restaurant + menu item
base_equivalent_revenue = sum(delivery_qty * base_unit_price)
m_observed_weekly       = delivery_revenue / base_equivalent_revenue
net_delivery_margin_pct = 0.85 - 0.35 / m_observed_weekly
```

Track coverage:

```text
price_match_qty_pct = matched_delivery_qty / total_delivery_qty
```

If coverage is not near complete, disclose the limitation.

## Proof/audit file checklist

The audit file should include:

- DB and current user.
- Restaurant names and IDs.
- Raw daily API delivery rows for the full window.
- Period totals used in the report.
- Boundary-day proof for the latest window start and end dates.
- Observed markup inputs: delivery revenue, base-equivalent revenue, observed markup, price-match coverage.
- PDF text extraction from the final rendered PDF.

## Design lessons from the session

- Data-only means data-only: no “hold,” “rollback,” “stop rule fired,” or recommendation copy.
- Avoid fat dashboard cards and big heavy numerals; the user called these AI-looking.
- Use light editorial typography, subtle rules, and compact per-location tables.
- In Chrome PDFs, paint the page background with a full-size `.sheet`, not `@page` margins.
