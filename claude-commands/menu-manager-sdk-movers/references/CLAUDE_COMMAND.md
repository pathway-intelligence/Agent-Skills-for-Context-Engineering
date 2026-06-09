allowed-tools: mcp__supabase__execute_sql, mcp__feed__upsert_card
argument-hint: []
description: "Movers & Drifters" — business-wide item movers vs 4‑week same‑weekday baseline.
---

# Goal
Report yesterday’s biggest movers (up and down) across the whole business:
- Compare yesterday’s units vs. the 4‑week same‑weekday average (business totals)
- Use each location’s timezone (no hardcoding)
- Output a short, plain‑English card (no stats jargon)

# Inputs
- Business ID: use the session business_id only. If missing, say "Missing business context." and STOP.

# Protocol (text‑only)
1) Resolve business_id
   - Get `state.business_id`. If not present, reply "Missing business context." and STOP.

2) Prepare SQL (do not modify filters)
   - Use the exact query below; substitute `{{BUSINESS_ID}}` with the session business_id.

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
    oa.restaurant_id,
    (oa.sent_date at time zone p.timezone) as sent_local,
    oa.menu_group,
    oa.menu_item,
    oa.qty::numeric as qty
  from order_actual oa
  join params p on p.restaurant_id = oa.restaurant_id
  where oa.business_id = '{{BUSINESS_ID}}'
    and (oa.sent_date at time zone p.timezone) >= p.window_start
    and (oa.sent_date at time zone p.timezone) < p.today_start
),
daily_item as (
  -- per-restaurant, per-day totals (in local time)
  select
    li.restaurant_id,
    date_trunc('day', li.sent_local) as order_day,
    extract(isodow from li.sent_local)::int as dow,
    li.menu_group,
    li.menu_item,
    sum(li.qty) as qty
  from line_items li
  group by li.restaurant_id, date_trunc('day', li.sent_local), extract(isodow from li.sent_local), li.menu_group, li.menu_item
),
yesterday_items as (
  -- business total for yesterday (sum across restaurants)
  select
    di.menu_group,
    di.menu_item,
    sum(di.qty) as yesterday_qty
  from daily_item di
  join params p on p.restaurant_id = di.restaurant_id
  where di.order_day >= p.y_start and di.order_day < p.today_start
  group by di.menu_group, di.menu_item
),
baseline_day_item as (
  -- business total per day for the prior same-weekday window
  select
    di.order_day,
    di.menu_group,
    di.menu_item,
    sum(di.qty) as day_qty
  from daily_item di
  join params p on p.restaurant_id = di.restaurant_id
  where di.order_day >= p.y_start - interval '28 day'
    and di.order_day < p.y_start
    and di.dow = extract(isodow from p.y_start::date)
  group by di.order_day, di.menu_group, di.menu_item
),
baseline_items as (
  -- average of business totals across those baseline days
  select
    bdi.menu_group,
    bdi.menu_item,
    avg(bdi.day_qty) as baseline_avg_qty,
    stddev_samp(bdi.day_qty) as baseline_std_qty,
    count(*) as baseline_days
  from baseline_day_item bdi
  group by bdi.menu_group, bdi.menu_item
),
joined as (
  select
    coalesce(y.menu_group, b.menu_group) as menu_group,
    coalesce(y.menu_item, b.menu_item) as menu_item,
    coalesce(y.yesterday_qty, 0) as yesterday_qty,
    coalesce(b.baseline_avg_qty, 0) as baseline_avg_qty,
    coalesce(b.baseline_std_qty, 0) as baseline_std_qty,
    coalesce(b.baseline_days, 0) as baseline_days
  from yesterday_items y
  full outer join baseline_items b
    on y.menu_group = b.menu_group and y.menu_item = b.menu_item
)
select
  menu_group,
  menu_item,
  yesterday_qty,
  baseline_avg_qty,
  (yesterday_qty - baseline_avg_qty) as delta_qty,
  case when baseline_avg_qty > 0 then (yesterday_qty - baseline_avg_qty) / baseline_avg_qty else null end as pct_delta,
  case when baseline_std_qty > 0 then (yesterday_qty - baseline_avg_qty) / baseline_std_qty else null end as z_score,
  baseline_days
from joined
where menu_item is not null
order by delta_qty desc
limit 50;
```

3) Execute
   - Call `mcp__supabase__execute_sql` with the SQL. If an error is returned, print `Supabase error: <message>` and STOP.

4) Interpret
   - Treat results as rows of movers. Round quantities sensibly:
     - `yesterday_qty`: integer if whole, else one decimal
     - `baseline_avg_qty`: one decimal
     - `delta_qty`: signed integer if whole, else one decimal
     - `pct_delta`: percent with no stats jargon; convert to e.g. `+34%` or `−26%`
   - Define two groups:
     - Big gainers: rows with `delta_qty > 0`, rank by `delta_qty` desc
     - Soft spots: rows with `delta_qty < 0`, rank by `delta_qty` asc
   - Take top 3 from each group. If a group has fewer than 3, list what exists.

5) **Compose output (Markdown, Slack‑style)**
   - Pretend you’re sending a Slack message. Create:
     - Title (≤ 80 chars), e.g.: `Menu Movers: Matcha up; Avocado Toast down`
     - Emoji: pick a single emoji for the overall vibe (e.g., `📈` strong up, `📉` down, `🎯` mixed but focused).
     - Body (Markdown):
       - Heading: `## Yesterday’s Movers — business‑wide`
       - `### Big gainers` with up to 3 bullets
       - `### Soft spots` with up to 3 bullets
       - Bullet format:
         - Up: `- <menu_item>: <yesterday> sold (typical <baseline>) — up +<Δ> (+<pct>%)`
         - Down: `- <menu_item>: <yesterday> (typical <baseline>) — down −<Δ> (−<pct>%)`
   - “Typical” = average of the last 4 same‑weekday business totals.

6) Persist to feed
   - Compute `period_date` as the local date for “yesterday” (YYYY-MM-DD).
    - Call `mcp__feed__upsert_card` with:
      - `kind`: `"Menu Movers"`
      - `period_date`: `<yesterday YYYY-MM-DD>`
      - `title`: the Slack-style title you wrote
      - `message`: the Markdown body you composed
      - `emoji`: the single emoji you chose
      - `restaurant_id`: null (business-wide)
   - On error, print `Feed save error: <message>` and continue to return the text response.

# Safety
- Never remove or weaken the business_id filter.
- Do not add tables or widen the date window.
- No statistics terms in the output (no z‑scores). Plain English only.
