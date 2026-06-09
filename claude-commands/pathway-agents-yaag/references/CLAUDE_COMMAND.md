---
allowed-tools: mcp__supabase__execute_sql
argument-hint: [business-id]
description: Yesterday-at-a-glance sales snapshot for the current business.
---

# Goal
Deliver a concise “Yesterday at a glance” summary covering total sales, ticket count, average check, comparisons to last week and the 4-week weekday baseline, plus daypart revenue mix.

# Inputs
- Business ID: use the session business_id. If provided, the first argument `$1` overrides it.

# Protocol (text-only output)
1) **Resolve business_id**
   - Default to the session value (state.business_id).
   - If `$1` is non-empty, validate it looks like a UUID and use it instead.
   - If neither is available, reply "Missing business_id." and STOP.

2) **Prepare SQL**
   - Use the exact query below, substituting `{{BUSINESS_ID}}` with the resolved UUID.
   - Do not alter filters or add extra columns.

```
with params as (
  select
    rl.restaurant_id,
    coalesce(rl.timezone, 'UTC') as timezone,
    date_trunc('day', (now() at time zone coalesce(rl.timezone, 'UTC'))) as today_start,
    date_trunc('day', (now() at time zone coalesce(rl.timezone, 'UTC'))) - interval '1 day' as y_start,
    date_trunc('day', (now() at time zone coalesce(rl.timezone, 'UTC'))) - interval '35 day' as window_start
  from restaurant_locations rl
  where rl.business_id = '{{BUSINESS_ID}}'
),
line_items as (
  select
    oa.order_id,
    oa.restaurant_id,
    p.timezone,
    (oa.sent_date at time zone p.timezone) as sent_local,
    oa.net_price::numeric as net_price,
    oa.qty::numeric as qty
  from order_actual oa
  join params p on p.restaurant_id = oa.restaurant_id
  where oa.business_id = '{{BUSINESS_ID}}'
    and (oa.sent_date at time zone p.timezone) >= p.window_start
    and (oa.sent_date at time zone p.timezone) < p.today_start
),
orders as (
  select
    li.order_id,
    li.restaurant_id,
    min(li.sent_local) as first_item_time,
    sum(li.net_price) as revenue,
    sum(li.qty) as items
  from line_items li
  group by li.order_id, li.restaurant_id
),
daily as (
  select
    o.restaurant_id,
    date_trunc('day', o.first_item_time) as order_day,
    extract(isodow from o.first_item_time)::int as dow,
    sum(o.revenue) as revenue,
    sum(o.items) as items,
    count(*) as orders
  from orders o
  group by o.restaurant_id, date_trunc('day', o.first_item_time), extract(isodow from o.first_item_time)
),
yesterday as (
  select o.*
  from orders o
  join params p on p.restaurant_id = o.restaurant_id
  where o.first_item_time >= p.y_start
    and o.first_item_time < p.today_start
),
last_week as (
  select o.*
  from orders o
  join params p on p.restaurant_id = o.restaurant_id
  where o.first_item_time >= p.y_start - interval '7 day'
    and o.first_item_time < p.today_start - interval '7 day'
),
baseline as (
  select
    avg(d.revenue) as avg_revenue,
    avg(d.items) as avg_items,
    avg(d.orders) as avg_orders
  from daily d
  join params p on p.restaurant_id = d.restaurant_id
  where d.order_day >= p.y_start - interval '28 day'
    and d.order_day < p.y_start
    and d.dow = extract(isodow from p.y_start::date)
),
y_dayparts as (
  select
    case
      when extract(hour from o.first_item_time) between 5 and 10 then 'breakfast'
      when extract(hour from o.first_item_time) between 11 and 15 then 'lunch'
      when extract(hour from o.first_item_time) between 16 and 21 then 'dinner'
      else 'late'
    end as daypart,
    sum(o.revenue) as revenue,
    sum(o.items) as items,
    count(*) as orders
  from yesterday o
  group by 1
),
y_summary as (
  select
    coalesce(sum(o.revenue), 0) as revenue,
    coalesce(sum(o.items), 0) as items,
    coalesce(count(*), 0) as orders
  from yesterday o
)
select jsonb_build_object(
  'summary', jsonb_build_object(
      'yesterday_revenue', y_summary.revenue,
      'yesterday_items', y_summary.items,
      'yesterday_orders', y_summary.orders,
      'avg_check', case when y_summary.orders > 0 then y_summary.revenue / y_summary.orders else 0 end,
      'last_week_revenue', coalesce((select sum(revenue) from last_week), 0),
      'last_week_items', coalesce((select sum(items) from last_week), 0),
      'last_week_orders', coalesce((select count(*) from last_week), 0),
      'dow_avg_revenue', coalesce((select avg_revenue from baseline), 0),
      'dow_avg_items', coalesce((select avg_items from baseline), 0),
      'dow_avg_orders', coalesce((select avg_orders from baseline), 0)
  ),
  'dayparts', coalesce((
      select jsonb_agg(jsonb_build_object(
                 'daypart', daypart,
                 'revenue', revenue,
                 'items', items,
                 'orders', orders,
                 'share_of_revenue', case when y_summary.revenue > 0 then revenue / y_summary.revenue else 0 end
             ) order by revenue desc)
      from y_dayparts
  ), '[]'::jsonb)
) as payload
from y_summary;
```

3) **Execute**
   - Call `mcp__supabase__execute_sql` with the SQL.
   - If the tool returns an error, echo the message prefixed with "Supabase error:" and STOP.

4) **Interpret**
   - Extract `payload.summary` and `payload.dayparts` from the JSON result.
   - If `payload.summary.yesterday_revenue` is null, treat it as zero.
   - If the payload is empty or missing, reply "No sales recorded for yesterday." and STOP.

5) **Compose output** (text only)
   - Line 1: `Yesterday at a glance — Revenue $X | Orders N | Avg check $Y` (round money to 2 decimals).
   - Line 2: `Vs last week: $Δrev • Orders ΔN • Items ΔQ` where deltas = yesterday − last_week (show sign, 1 decimal; if the comparator is zero, say "No last-week data").
   - Line 3: `Vs 4-week weekday avg: $B • Orders O • Items I` using baseline averages (round to nearest whole unit; if baseline missing say "No baseline data").
   - Daypart section: each entry `- Lunch: $X (Y% share, Z orders)` with share = share_of_revenue × 100 rounded to one decimal.
   - Optionally add a note like "No sales captured" if totals are zero.

6) **Finish**
   - Keep the response under ~10 lines.
   - Do NOT return raw JSON or the SQL.
   - Do NOT run additional tools unless retrying the same SQL once after a transient error.

# Safety
- Never drop or weaken the business_id filter.
- Do not expand the date range or change daypart definitions.
- Surface Supabase errors verbatim instead of guessing.
