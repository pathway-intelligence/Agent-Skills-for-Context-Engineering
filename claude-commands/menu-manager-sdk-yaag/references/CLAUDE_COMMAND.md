allowed-tools: mcp__supabase__execute_sql, mcp__feed__upsert_card, mcp__dates__resolve_dates_in_text
argument-hint: [business-id]
description: Yesterday-at-a-glance sales snapshot for the current business.
---

# Goal
Deliver a concise “Yesterday at a glance” summary covering:
- Sales KPIs: total revenue, items, orders, average check
- Labor KPIs: labor spend, labor hours, employees, $/hr, sales per labor $, labor % of sales
- Comparisons to last week (same weekday) and the 4-week weekday baseline, plus daypart revenue mix.

# Inputs
- Business ID: use the session business_id. If provided, the first argument `$1` overrides it.

# Protocol (text-only output)
1) **Resolve business_id**
   - Default to the session value (state.business_id).
   - If `$1` is non-empty, validate it looks like a UUID and use it instead.
   - If neither is available, reply "Missing business_id." and STOP.

2) **Prepare SQL**
   - Use the exact query below, substituting `{{BUSINESS_ID}}` with the resolved UUID.
   - Sales query is unchanged; appended labor CTEs compute business-wide labor for yesterday and last week using `labor_time_entries`.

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
y_labor_daily as (
  select
    lte.restaurant_id,
    lte.business_date as day,
    sum(coalesce(lte.earnings_total, 0)::numeric) as labor_spend,
    sum(coalesce(lte.worked_hours_total, 0)::numeric) as labor_hours,
    count(distinct lte.employee_guid) as employees
  from labor_time_entries lte
  join params p on p.restaurant_id = lte.restaurant_id
  where coalesce(lte.deleted, false) = false
    and lte.business_date >= (p.y_start::date - interval '7 day')
    and lte.business_date < p.today_start::date
  group by lte.restaurant_id, lte.business_date
),
yesterday_labor as (
  select
    sum(labor_spend) as spend,
    sum(labor_hours) as hours,
    sum(employees) as employees
  from y_labor_daily d
  join params p on p.restaurant_id = d.restaurant_id
  where d.day >= p.y_start::date and d.day < p.today_start::date
),
last_week_labor as (
  select
    sum(labor_spend) as spend,
    sum(labor_hours) as hours,
    sum(employees) as employees
  from y_labor_daily d
  join params p on p.restaurant_id = d.restaurant_id
  where d.day >= (p.y_start::date - interval '7 day') and d.day < (p.today_start::date - interval '7 day')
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
      -- Labor (business-wide, yesterday)
      'yesterday_labor_spend', coalesce((select spend from yesterday_labor), 0),
      'yesterday_labor_hours', coalesce((select hours from yesterday_labor), 0),
      'yesterday_labor_employees', coalesce((select employees from yesterday_labor), 0),
      'labor_per_hour', case when (select hours from yesterday_labor) > 0 then (select spend from yesterday_labor) / (select hours from yesterday_labor) else null end,
      'sales_per_labor', case when (select spend from yesterday_labor) > 0 then y_summary.revenue / (select spend from yesterday_labor) else null end,
      'labor_pct_sales', case when y_summary.revenue > 0 then (select spend from yesterday_labor) / y_summary.revenue else null end,
      'last_week_revenue', coalesce((select sum(revenue) from last_week), 0),
      'last_week_items', coalesce((select sum(items) from last_week), 0),
      'last_week_orders', coalesce((select count(*) from last_week), 0),
      -- Optional labor comparison (same weekday last week)
      'last_week_labor_spend', coalesce((select spend from last_week_labor), 0),
      'last_week_labor_hours', coalesce((select hours from last_week_labor), 0),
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
   - If labor fields are 0/NULL (no labor data yesterday), omit labor KPIs from the output line.
   - If the payload is empty or missing, reply "No sales recorded for yesterday." and STOP.

5) **Compose output (Markdown, Slack‑style)**
   - Pretend you’re sending a Slack message. Create:
     - Title (short lead, ≤ 80 chars), e.g.: `Yesterday Snapshot: $X revenue • N orders`
     - Emoji: pick a single emoji that captures the update (e.g., `📈` for up day, `⚠️` for soft day, `🧾` neutral).
     - Body (Markdown):
       - Heading: `## Yesterday at a glance`
      - KPIs (one line): `Revenue $X • Orders N • Avg check $Y`
      - Labor (one line, when available): `Labor $L • Hours H • Emp E • $/hr A • Sales/Labor S • Labor% P%`
      - Comparisons: `Vs last week: $Δrev • Orders ΔN • Items ΔQ`
      - Baseline: `Vs 4-week weekday avg: $B • Orders O • Items I`
      - Dayparts (bullets): `- Lunch: $X (Y% share, Z orders)` for each
   - Rounding: money 2 decimals; percents 1 decimal; counts as integers where possible.
   - If no data, title: `Yesterday Snapshot: No sales`, body: `No sales recorded for yesterday.`

6) **Persist to feed**
   - Compute `period_date` as the local date for “yesterday” (YYYY-MM-DD).
    - Call `mcp__feed__upsert_card` with:
      - `kind`: `"Yesterday Snapshot"`
      - `period_date`: `<yesterday YYYY-MM-DD>`
      - `title`: the Slack-style title you wrote
      - `message`: the Markdown body you composed
      - `emoji`: the single emoji you chose
      - `restaurant_id`: null (business-wide)
   - On error, print `Feed save error: <message>` and continue to return the text response.

7) **Final date sanity check (REQUIRED)**
   - After you have drafted the full “Yesterday at a glance” title and body, you MUST call
     `mcp__dates__resolve_dates_in_text` with your complete draft message in the `text` field
     before returning anything to the user or saving to the feed.
   - Use the corrected text from that tool as the final message you present and persist.

8) **Finish**
   - Keep the response under ~10 lines.
   - Do NOT return raw JSON or the SQL.
   - Do NOT run additional tools unless retrying the same SQL once after a transient error.

# Safety
- Never drop or weaken the business_id filter.
- Do not expand the date range or change daypart definitions.
- Surface Supabase errors verbatim instead of guessing.
