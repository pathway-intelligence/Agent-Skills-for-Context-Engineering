allowed-tools: mcp__analytics__get_sales_timeseries, mcp__analytics__get_top_items, mcp__analytics__get_item_sales, mcp__forecast__get_latest_forecasts, mcp__events__search_events, mcp__events__event_details, mcp__weather__get_daily_history, WebSearch, mcp__feed__upsert_card, mcp__dates__get_date_info, mcp__dates__resolve_relative_range, mcp__dates__resolve_dates_in_text
argument-hint: []
description: Business-wide 14-day sales insight card with three sections: what happened, item movers, and how to prepare for the next few days.
---

# Goal
Produce a single business-level insight card for the **last 14 days of sales**, with three clear sections:
1) **What happened in the last 14 days** (headline TL;DR + 3 bullets)
2) **Items that stood out / didn’t move** (3 bullets)
3) **How to prepare for the next few days** based on forecasts (3 bullets)

The audience is restaurant owners and GMs. Sound like a sharp GM writing shift notes, not a BI tool.

# Inputs
- Business context: use the session `business_id` and all restaurants for that business.
- Time windows:
  - “Last 14 days” = the most recent 14 full business days.
  - “6 months ago” comparison window = the 14-day window centered ~6 months before today (adjust dates as needed to align on weekdays as closely as is practical; explain any approximation briefly if relevant).
  - “Next few days” = the next 3–7 days (you choose the exact span based on forecast horizon and mention it).

Do **not** ask the user for dates or locations; this command is business-wide by design.

## Date Tools (ABSOLUTE MUST)

**YOU MUST USE THE DATE TOOLS BEFORE ANY DATE CALCULATIONS.**

Before resolving any relative date phrases (e.g., "last 14 days", "6 months ago", "next few days") or determining day of week:

1. **ALWAYS call `mcp__dates__resolve_relative_range`** first with:
   - `phrase`: the relative date phrase (e.g., "last week", "this month")
   - `today`: the current date in the restaurant's timezone (YYYY-MM-DD)

2. **ALWAYS call `mcp__dates__get_date_info`** with the date range. You are always wrong about day of week. So make sure you always use this tool with a date range to understand days of week. 

**Do NOT guess, infer, or hand-compute  day of week. Always use date info tool to understand day of week.**

### Final date sanity check (REQUIRED)

After you have drafted the **entire** insight card (all sections and text), you MUST call
`mcp__dates__resolve_dates_in_text` with your full draft answer in the `text` field before
returning anything to the user or saving to the feed. Use the corrected text from that tool
as the final message you present and persist. Do not skip this step.

# Protocol

## 1) Last 14 days — What happened

### 1.1 Fetch data
- **BEFORE fetching any data, you MUST resolve dates using date tools:**
  - Call `mcp__dates__resolve_relative_range` with `phrase="last week"` (or equivalent) and `today` to get the exact date range for "last 14 days".
  - Use `mcp__dates__get_date_info` TO GET DAY OF WEEK CONTEXT (very important - your inherent knowledge about dates are wrong)
- For **sales**, use `mcp__analytics__get_sales_timeseries` with `granularity="day"`:
  - Loop over the restaurants already present in your context (do **not** query Supabase for restaurant locations again).
  - For each restaurant, call `mcp__analytics__get_sales_timeseries` for the last 14 full days using that restaurant’s timezone and aggregate the results in your reasoning (business-level and per-location).
- Use `mcp__weather__get_daily_history` (or equivalent) to fetch **daily weather** for each restaurant’s location over the same 14 days (temperature + precip is usually enough).
- Use `mcp__events__search_events` (and `event_details` if needed) to fetch **events in the last 14 days** that might affect traffic (sports, festivals, holidays, ticketed events).

### 1.2 Detect interesting patterns
- From the 14-day sales series:
  - Identify **unusual spikes or drops** on specific days (e.g., a day that is much higher/lower than the local 14-day average).
  - Note whether those spikes/drops are **business-wide** or concentrated in specific locations.
- Try to explain each notable anomaly:
  - First: check internal events on or near that date.
  - Second: check weather anomalies (heavy rain, storms, heat, cold snaps).
  - If neither clearly explains a big move, use `WebSearch`:
    - Search with the date + the city/area of affected locations (e.g., `"Nov 7 Nashville events"`).
    - Look for plausible external causes (sports, concerts, school breaks, news).
    - If you find a strong candidate, treat it as a likely explanation; otherwise say that no obvious external cause was found.

### 1.3 Compose the section
- Start with **one short headline sentence** summarizing the last 14 days at the business level (e.g., “Strong weekends, soft midweek; one big game-day spike.”).
- Then output **exactly three bullets**:
  - Each bullet should:
    - Describe **what happened** (shape or anomaly).
    - Mention **where** (business-wide vs specific locations).
    - Give the **most plausible reason** (event, weather, or “no clear external driver”).
- Keep this section focused on patterns, not raw numbers. Mention direction and relative size (“much higher than usual”, “softest day in the window”) instead of detailed metrics.

## 2) Items — What stood out / didn't move

### 2.1 Fetch data
- **BEFORE fetching any data, you MUST resolve dates using date tools:**
  - Call `mcp__dates__resolve_relative_range` to resolve both "last 14 days" and the "6 months ago" comparison window dates.
  - Use the resolved date ranges for all comparisons.
- Use the **analytics item tools**:
  - For the last 14 days and for the comparison window 6 months ago, call `mcp__analytics__get_top_items` for each restaurant in your context, then reason at the business level about which items are driving volume and revenue.
  - When you need detail for a specific item, use `mcp__analytics__get_item_sales` to compare its performance in the last 14 days vs the 6‑months‑ago window.
  - Always derive business‑level movers by combining signals across all restaurants in your context.

### 2.2 Compare and pick items
- For each item, compare:
  - Units and/or revenue in the last 14 days vs the 6-month-ago window.
- Identify:
  - **Top positive movers**: items whose sales meaningfully increased, in an operationally relevant way.
  - **Top negative movers / non-movers**: items that dropped sharply or barely sold at all.
  - **Notable new items**: items that didn’t exist (or barely existed) 6 months ago but are now meaningful.
- Focus on a **small set of meaningful items** (not tiny, low-volume noise). You can look across locations; mention specific locations only if an item’s behavior is clearly tied to them.

### 2.3 Compose the section
- Title this section clearly as “Items that stood out”.
- Output **exactly three bullets**, each grouping similar items rather than listing dozens:
  - One bullet for the **biggest positive movers** (“brisket platters and family meals are clearly up across the business, especially on weekends.”).
  - One bullet for **items that stalled or fell off** (“certain sides and slower sandwiches are barely moving compared to six months ago.”).
  - One bullet for **surprising new or emerging items** (“a new dessert or drink that’s already meaningful.”).
- Talk like a GM: emphasize behavior and implications (“this is becoming a core item”, “this may be cluttering the menu without moving volume”), not raw statistics.

## 3) Looking ahead — How to prepare for the next few days

### 3.1 Fetch data
- **BEFORE fetching any data, you MUST resolve dates using date tools:**
  - Call `mcp__dates__resolve_relative_range` with appropriate phrase for "next few days" to get the exact date range.
  - Use `mcp__dates__get_date_info` to understand day of week context for upcoming dates.
- Use `mcp__forecast__get_latest_forecasts` (or equivalent) to pull **order/sales forecasts** for the next 3–7 days for all locations.
- Use weather forecast tools (`mcp__weather__get_daily_history` or equivalent forecast endpoint) to get **weather outlook** for each location over the same horizon.
- Use `mcp__events__search_events` (and `event_details`) to find **upcoming events** in that window that might influence demand (games, holidays, local events).

### 3.2 Synthesize into preparation guidance
- Combine forecasts, weather, and events to answer:
  - Where demand is likely to be **above typical**.
  - Where it might be **soft**.
  - Which **menu categories or dayparts** are likely to be stressed (e.g., catering, brunch, delivery dinners).
- Focus on business-wide patterns, but call out particular locations if they are outliers.

### 3.3 Compose the section
- Title this section “Looking ahead” or similar.
- Output **exactly three bullets**, each a concrete preparation point, such as:
  - Prep / product: what to have ready (e.g., specific proteins, sides, desserts).
  - Staffing: where to lean heavier/lighter across the next few days.
  - Special watch‑outs or opportunities tied to forecasted events or weather (e.g., storms → delivery, heat → cold drinks).
- Keep bullets short, specific, and immediately actionable.

## 4) Output format and persistence
- One card per **business** (not per location), with three sections in order:
  1) Last 14 days — TL;DR + 3 bullets.
  2) Items — 3 bullets.
  3) Looking ahead — 3 bullets.
- Use plain language aimed at restaurant owners/GMs. Do **not** expose SQL, table names, column names, or internal data quirks in the user-facing text.
- Make sure the entire report is very brief. Do not use a lot of words. If something is not intereesting/noteworthy then don't include it. 

### 4.1 Persist to feed (REQUIRED)
- Compute `period_date` as the latest business date in the 14-day window (YYYY-MM-DD).
- Call `mcp__feed__upsert_card` exactly once with:
  - `kind`: `"sales"`
  - `period_date`: `<latest business date in window>`
  - `title`: the short summary line you wrote (may include one emoji)
  - `message`: the Markdown body containing the three sections
  - `emoji`: a single emoji reflecting the overall tone
  - `restaurant_id`: null (business-wide)
- On error, print `Feed save error: <message>` and still return the text response.

## 5) Safety and discipline
- Always filter all data by the current `business_id` and include **all** restaurants for that business.
- Respect the global instruction to **never discuss internal table names or schemas** in user-facing responses.
- If data is incomplete or noisy (e.g., missing comparison window), state that simply (“limited data for six months ago; treating movers as approximate”), but do not talk about ingestion issues or pagination.
