allowed-tools: mcp__supabase__execute_sql, mcp__feed__upsert_card, mcp__dates__resolve_dates_in_text
argument-hint: [window?] [items?]
description: Surface notable patterns: daypart vs item sales (owner-friendly, succinct).
---

# Goal
Identify items that over‑index by time of day (daypart concentration).

# Inputs
- Business ID: use the session business_id only.
- Window: optional; default last 56 days.
- Items: optional list; if empty, limit analysis to top N by qty (e.g., top 50 business‑wide for the window).

# Protocol (text-only)
1) Resolve `business_id` and `window_days` (default 56). If no item filter is given, later restrict to top N items by qty.

2) Daypart analysis (SQL)
   - Derive local hour and daypart from `order_actual` using `restaurant_locations.timezone`.
   - Use EXACT SQL below; only substitute `{{BUSINESS_ID}}` and `{{WINDOW_DAYS}}`.

```
WITH params AS (
  SELECT rl.restaurant_id, COALESCE(rl.timezone,'UTC') AS tz
  FROM restaurant_locations rl
  WHERE rl.business_id = '{{BUSINESS_ID}}'
),
sales AS (
  SELECT 
    oa.restaurant_id,
    (oa.sent_date AT TIME ZONE p.tz) AS sent_local,
    oa.menu_item,
    oa.qty::numeric AS qty
  FROM order_actual oa
  JOIN params p ON p.restaurant_id = oa.restaurant_id
  WHERE oa.business_id = '{{BUSINESS_ID}}'
    AND COALESCE(lower(oa.void_flag),'false') = 'false'
    AND (oa.sent_date AT TIME ZONE p.tz) >= (current_date - INTERVAL '{{WINDOW_DAYS}} days')
    AND (oa.sent_date AT TIME ZONE p.tz) < current_date
),
daypart_rows AS (
  SELECT 
    date_trunc('day', sent_local)::date AS date,
    CASE 
      WHEN EXTRACT(hour FROM sent_local) BETWEEN 5 AND 10 THEN 'breakfast'
      WHEN EXTRACT(hour FROM sent_local) BETWEEN 11 AND 15 THEN 'lunch'
      WHEN EXTRACT(hour FROM sent_local) BETWEEN 16 AND 21 THEN 'dinner'
      ELSE 'late'
    END AS daypart,
    menu_item,
    restaurant_id,
    SUM(qty) AS qty
  FROM sales
  GROUP BY 1,2,3,4
),
item_daypart AS (
  SELECT 
    menu_item,
    daypart,
    SUM(qty) AS qty_daypart,
    SUM(SUM(qty)) OVER (PARTITION BY menu_item) AS qty_total
  FROM daypart_rows
  GROUP BY 1,2
)
SELECT menu_item, daypart, qty_daypart, qty_total
FROM item_daypart
ORDER BY menu_item, daypart;
```

3) Interpret
   - Daypart: compute daypart shares per item = `qty_daypart / qty_total`; flag items over‑indexing by ≥ 15 percentage points vs their overall mix.

4) Compose output (Markdown, Slack‑style)
   - Title + one emoji, e.g., `Daypart Patterns 🎯`
   - Summary paragraph (≤ 4 lines): 2–3 strongest daypart patterns overall
   - Bullets (max 6): `- Latte over‑indexes at breakfast (+24 pp share)`
   - Note: “Directional; last {{WINDOW_DAYS}} days. Ask for tables to see detail.”

5) Persist (optional)
- `period_date`: latest date present
- Call `mcp__feed__upsert_card` with:
  - `kind`: `"Daypart & Weather Patterns"`
  - `period_date`: `<YYYY-MM-DD>`
  - `title`: the Slack-style title
  - `message`: the Markdown body
  - `emoji`: the emoji you chose
  - `restaurant_id`: null (business-wide)

# Safety
- Always filter by the session `business_id`.
- Enforce minimum sample sizes; avoid over-claiming.
- No stats jargon; keep it owner‑friendly and succinct.

## Final date sanity check (REQUIRED)
- After you have drafted the full daypart patterns title and body, you MUST call
  `mcp__dates__resolve_dates_in_text` with your complete draft message in the `text` field
  before returning anything to the user or saving to the feed.
- Use the corrected text from that tool as the final message you present and persist.
