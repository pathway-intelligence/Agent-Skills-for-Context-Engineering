# Delivery markup pilot verification pattern

This reference captures the durable lessons from a delivery markup pilot PDF where the user repeatedly challenged data correctness.

## What went wrong

The initial report mixed sources:

- Tracker CSV baselines were used for some values.
- Supabase recomputations were used for other values.
- Margin % was first computed from fixed planned markups (`1.10`, `1.15`), which made both stores show the same margin by construction.
- The date field was assumed to be `business_date` before the user clarified to use `sent_date`.

Avoid all of that. Build a verified data contract first.

## Correct POS windowing

For restaurant-local order timing, use `sent_date` converted to the restaurant timezone:

```sql
with params as (
  select
    timestamp '2026-05-13 00:00:00' as baseline_start_local,
    timestamp '2026-06-04 00:00:00' as latest_start_local,
    timestamp '2026-06-11 00:00:00' as latest_end_exclusive_local,
    'America/Denver'::text as tz
)
...
where (sent_date at time zone p.tz) >= p.baseline_start_local
  and (sent_date at time zone p.tz) < p.latest_end_exclusive_local
```

Split periods with half-open windows:

```sql
case
  when sent_local >= baseline_start_local and sent_local < latest_start_local then 'baseline'
  when sent_local >= latest_start_local and sent_local < latest_end_exclusive_local then 'latest'
end
```

## Orders and items/order

Use delivery/API rows only:

```sql
order_source = 'API'
coalesce(void_flag, 'false') <> 'true'
```

For a 22-day baseline compared to a 7-day latest week:

```text
weekly_orders = raw_baseline_orders * 7 / 22
items_per_order = item_rows / raw_orders
```

## Observed markup and net delivery margin

Do not assume the latest achieved exactly 15% markup. Calculate observed markup from data.

```sql
base_prices as (
  select restaurant_id, period, lower(trim(menu_item)) menu_key,
         sum(net_price) / nullif(sum(qty), 0) as base_unit_price
  from priced_lines
  where order_source <> 'API'
  group by 1,2,3
),
delivery_items as (
  select restaurant_name, restaurant_id, period, lower(trim(menu_item)) menu_key,
         sum(qty) delivery_qty,
         sum(net_price) delivery_revenue
  from priced_lines
  where order_source = 'API'
  group by 1,2,3,4
),
observed_markup as (
  select d.restaurant_name, d.period,
         sum(d.delivery_revenue) delivery_revenue,
         sum(d.delivery_qty * bp.base_unit_price) base_equiv_revenue,
         sum(d.delivery_revenue) / nullif(sum(d.delivery_qty * bp.base_unit_price), 0) as observed_markup
  from delivery_items d
  left join base_prices bp
    on bp.restaurant_id = d.restaurant_id
   and bp.period = d.period
   and bp.menu_key = d.menu_key
  group by 1,2
)
```

Then:

```text
net_delivery_margin_pct = 100 * (0.85 - 0.35 / observed_markup)
```

## Audit output

Create an audit file in Downloads with:

1. DB/source identity.
2. Location ID lookup.
3. Raw daily rows used.
4. Period totals used in report.
5. Boundary-day proof.
6. PDF text extract.

This lets the user verify the PDF without trusting the assistant.

## Response posture

If the user challenges the numbers, do not defend vibes. Run proof queries immediately and show the exact source rows and formulas. If a previous assumption was wrong, say so plainly and regenerate from the corrected contract.
