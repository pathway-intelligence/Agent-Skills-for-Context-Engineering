allowed-tools: mcp__supabase__execute_sql, mcp__feed__upsert_card, mcp__dates__resolve_dates_in_text
argument-hint: [window?]
description: Revenue per employee, sales$/labor$, and labor $/hr by location over time with week-over-week deltas.
---

# Goal
Quantify labor productivity by location and highlight where it’s improving or declining:
- RPE = revenue per employee
- SPL$ = sales dollars per labor dollar
- Labor $/hr = total labor spend divided by total hours worked

# Inputs
- Business ID: use the session business_id only.
- Window: optional; default last 28 days (daily). Accept: `7d`, `28d`, `35d`, `56d`, `90d`.

# Protocol (text-only output)
1) Resolve `business_id` from session. Resolve `window_days` (default 28).

2) Prepare SQL (do not change filters/joins; only substitute `{{BUSINESS_ID}}` and `{{WINDOW_DAYS}}`).

```
-- Pull daily ops + labor hours for the trailing window
WITH base AS (
  SELECT 
    o.business_id,
    o.restaurant_id,
    o.date,
    o.total_revenue,
    o.total_qty,
    o.employees,
    o.total_labor_spend,
    l.total_hours_worked,
    l.total_spend AS labor_total_spend
  FROM v_ops_daily_location o
  LEFT JOIN v_labor_daily_location l
    ON l.business_id = o.business_id
   AND l.restaurant_id = o.restaurant_id
   AND l.business_date = o.date
  WHERE o.business_id = '{{BUSINESS_ID}}'
    AND o.date >= (current_date - INTERVAL '{{WINDOW_DAYS}} days')
    AND o.date < current_date
)
SELECT 
  business_id,
  restaurant_id,
  date,
  total_revenue,
  total_qty,
  employees,
  total_labor_spend,
  total_hours_worked,
  labor_total_spend,
  CASE WHEN employees > 0 THEN total_revenue / employees ELSE NULL END AS rpe,
  CASE WHEN total_labor_spend > 0 THEN total_revenue / total_labor_spend ELSE NULL END AS sales_per_labor,
  CASE WHEN total_hours_worked > 0 THEN labor_total_spend / total_hours_worked ELSE NULL END AS labor_per_hour
FROM base
ORDER BY restaurant_id, date;
```

3) Execute
- Call `mcp__supabase__execute_sql` with the SQL above, substituting `{{BUSINESS_ID}}` and `{{WINDOW_DAYS}}`.
- If error, reply `Supabase error: <message>` and STOP.

4) Interpret
- Compute, per location:
  - 7D and prior-7D (same weekdays) averages for RPE and SPL$; deltas = last7 − prior7
  - Latest day’s Labor $/hr
- Compute business-wide averages for the same KPIs.
- Drop days where denominators are 0 or NULL (employees, labor$, hours).

5) Compose output (Markdown, Slack‑style)
- Title (≤ 80 chars) + one emoji, e.g.: `Labor Productivity: RPE up at 4 locations 📈`
- Summary paragraph (≤ 4 lines): business-wide averages + notable movers
- Small table (top 6 movers by RPE delta):
  - `Location | RPE | WoW Δ | Sales$/Labor$ | WoW Δ | Labor $/hr (latest)`
- Rounding: money 2 decimals; percents 1 decimal; counts as integers.

6) Persist to feed (REQUIRED)
- Set `period_date` to the latest `date` present in the window (local business day, YYYY-MM-DD).
- Call `mcp__feed__upsert_card` exactly once with the following payload:

```json
{
  "kind": "Sales per Employee",
  "period_date": "<YYYY-MM-DD>",
  "title": "<your Slack-style title>",
  "message": "<your Markdown body>",
  "emoji": "<single emoji>",
  "restaurant_id": null
}
```

- On error, print `Feed save error: <message>` and still return the text response.

# Safety
- Always filter by the session `business_id`.
- Do not invent missing values; skip divisions by zero.
- Respect view dates (already localized); do not re-derive timezones.
- On SQL error, return the error and STOP.

## Final date sanity check (REQUIRED)
- After you have drafted the full “Sales per Employee” title, table, and body, you MUST call
  `mcp__dates__resolve_dates_in_text` with your complete draft message in the `text` field
  before returning anything to the user or saving to the feed.
- Use the corrected text from that tool as the final message you present and persist.
