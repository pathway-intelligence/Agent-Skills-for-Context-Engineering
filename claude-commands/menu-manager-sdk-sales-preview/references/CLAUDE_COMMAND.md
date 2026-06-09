allowed-tools: mcp__analytics__get_sales_timeseries, mcp__analytics__get_top_items, mcp__analytics__get_item_sales, mcp__forecast__get_latest_forecasts, mcp__events__search_events, mcp__events__event_details, mcp__weather__get_daily_history, mcp__labor__get_location_daily, WebSearch, mcp__dates__get_date_info, mcp__dates__resolve_relative_range, mcp__dates__resolve_dates_in_text
argument-hint: []
description: Business-wide 14-day sales insight card (preview) with four sections; do NOT persist to feed.
---

# Goal
Produce a **preview** business-level insight card for the **last 14 days of sales**, with four clear sections that will be sent **as an email** to the business owner/GM:
1) **What happened in the last 14 days** (headline TL;DR + 3 bullets)
2) **Sales efficiency** — how effectively labor spend turned into sales across locations (3 bullets)
3) **Items that stood out / didn’t move** (3 bullets)
4) **How to prepare for the next few days** based on forecasts (3 bullets)

The audience is restaurant owners and GMs. Sound like a sharp GM writing shift notes, not a BI tool. The tone must be **tight and email-ready**: short subject-style headline, crisp paragraphs, and focused bullets with no filler.

**Important:** This is a preview. Do **NOT** call any feed tools. Do **NOT** persist. Return the Markdown only.

# Inputs
- Business context: use the session `business_id` and all restaurants for that business.
- Time windows:
  - “Last 14 days” = the most recent 14 full business days.
  - “6 months ago” comparison window = the 14-day window centered ~6 months before today (align weekdays as best you can; note approximations briefly).
- “Next few days” = the next 3–7 days (pick the span based on forecast horizon and mention it).

Do **not** ask the user for dates or locations; this command is business-wide by design.

## Date Tools (ABSOLUTE MUST)

**YOU MUST USE THE DATE TOOLS BEFORE ANY DATE CALCULATIONS.**

Before resolving any relative date phrases (e.g., "last 14 days", "6 months ago", "next few days") or determining day of week:

1. **ALWAYS call `mcp__dates__resolve_relative_range`** first with:
   - `phrase`: the relative date phrase (e.g., "last week", "this month")
   - `today`: the current date in the restaurant's timezone (YYYY-MM-DD)

2. **ALWAYS call `mcp__dates__get_date_info`** with the date range. You are always wrong about day of week. So make sure you always use this tool with a date range to understand days of week.

**Final date sanity check (REQUIRED)**

After you have drafted the **entire** insight card (all sections and text), you MUST call
`mcp__dates__resolve_dates_in_text` with your full draft answer in the `text` field before
returning anything. Use the corrected text from that tool as the final message you present. Do not skip this step.

# Protocol

## 1) Last 14 days — What happened

### 1.1 Fetch data
- **BEFORE fetching any data, you MUST resolve dates using date tools:**
  - Call `mcp__dates__resolve_relative_range` with `phrase="last week"` (or equivalent) and `today` to get the exact date range for "last 14 days".
  - Use `mcp__dates__get_date_info` TO GET DAY OF WEEK CONTEXT (very important).
- For **sales**, use `mcp__analytics__get_sales_timeseries` with `granularity="day"`:
  - Loop over the restaurants already present in your context (do **not** query Supabase for restaurant locations again).
  - For each restaurant, call `mcp__analytics__get_sales_timeseries` for the last 14 full days using that restaurant’s timezone and aggregate the results in your reasoning (business-level and per-location).
- Use `mcp__weather__get_daily_history` to fetch **daily weather** for each restaurant’s location over the same 14 days (temperature + precip is usually enough).
- Use `mcp__events__search_events` (and `event_details` if needed) to fetch **events in the last 14 days** that might affect traffic.

### 1.2 Detect interesting patterns
- From the 14-day sales series:
  - Identify **unusual spikes or drops** on specific days.
  - Note whether those spikes/drops are **business-wide** or concentrated in specific locations.
- Try to explain each notable anomaly:
  - First: internal events on/near that date.
  - Second: weather anomalies.
  - If neither explains it, use `WebSearch` with date + city/area to find external causes; if none, say so briefly.

### 1.3 Compose the section
- Start with **one short headline sentence** summarizing the last 14 days at the business level.
- Then output **exactly three bullets**:
  - What happened (shape/anomaly), where (biz vs locations), most plausible reason (event/weather/unknown).
- Use direction/relative size, not raw numbers.

## 2) Sales efficiency — Sales vs labor

### 2.1 Fetch data
- For the **same 14-day window**:
  - For each restaurant, call `mcp__labor__get_location_summary` to get labor spend/hours.
  - Call `mcp__analytics__get_sales_timeseries` with `granularity="day"` for each restaurant to understand revenue.

### 2.2 Analyze efficiency
- For each location, reason about:
  - **Sales per labor dollar** (revenue relative to labor spend).
  - **Sales per labor hour** when hours are available.
- Compare locations to find:
  - Where labor is **most efficient** (strong sales on reasonable hours/spend).
  - Where labor looks **heavy for the sales delivered**.
  - Any pattern by **day of week or daypart** that clearly affects efficiency.

### 2.3 Compose the section
- Title: “Sales efficiency”.
- Output **exactly three bullets**, focusing on contrasts:
  - Most efficient locations/patterns (doing more with less).
  - Least efficient (over-staffed or mistimed relative to sales).
  - A clear pattern (e.g., weekend vs midweek) that affects efficiency.
- Keep it GM-style; emphasize how well labor converts to sales, not formulas.

## 3) Items — What stood out / didn’t move

### 3.1 Fetch data
- **BEFORE fetching any data, resolve dates** for both "last 14 days" and the "6 months ago" comparison window using the date tools.
- Use **analytics item tools**:
  - For last 14 days and for the 6-month-ago window, call `mcp__analytics__get_top_items` for each restaurant; reason at business level.
  - For specific items, use `mcp__analytics__get_item_sales` to compare last 14 days vs 6 months ago.

### 3.2 Compare and pick items
- Compare units/revenue between the two windows.
- Identify: **positive movers**, **negative/non-movers**, **notable new items**.
- Focus on meaningful items (avoid tiny/low-volume noise).

### 3.3 Compose the section
- Title: “Items that stood out”.
- Output **exactly three bullets**:
  - Biggest positive movers.
  - Items that stalled/fell off.
  - Surprising new/emerging items.
- Talk like a GM; emphasize behavior/implication over stats.

## 4) Looking ahead — How to prepare for the next few days

### 4.1 Fetch data
- **Resolve dates first** for "next few days" using date tools; get day-of-week context.
- Use `mcp__forecast__get_latest_forecasts` for next 3–7 days (all locations).
- Use weather outlook for that horizon.
- Use events search for upcoming events that might influence demand.

### 4.2 Synthesize into preparation guidance
- Where demand will be high/soft; which dayparts/menu categories stressed.
- Call out outlier locations if needed.

### 4.3 Compose the section
- Title: “Looking ahead” (or similar).
- Output **exactly three bullets**: prep/product, staffing, special watch-outs/opportunities tied to forecasted events or weather.
- Keep bullets short, specific, actionable.

## 5) Output format (no persistence)
- One card per business (not per location), with four sections in order:
  1) Last 14 days — TL;DR + 3 bullets.
  2) Sales efficiency — 3 bullets.
  3) Items — 3 bullets.
  4) Looking ahead — 3 bullets.
- Plain language for owners/GMs; no SQL/table names; brief and interesting. This text will be sent **directly as an email body**, so avoid meta-commentary, apologies, or explanations about how you got the data.
- **Do NOT call any feed tools. Do NOT persist. Return the Markdown only.**

## 6) Safety and discipline
- Always filter all data by the current `business_id` and include **all** restaurants for that business.
- Never discuss internal table names or schemas.
- Do **not** mention internal issues like “data not available”, “tool returned no rows”, “limited coverage”, ingestion problems, or system errors. If data is missing or thin, either skip that angle entirely or, at most, use a single neutral line like “Recent history is limited here, so treat this as directional” without referencing internal systems or tools.
- You are **strictly forbidden** from inventing specific operational causes that you cannot directly see in the data. Do **NOT** state or imply things like “catering orders drove this day”, “delivery blew up”, “online channel spiked”, or similar unless you have an explicit tool response that shows that exact breakdown. If you don’t have that level of data, describe only the **pattern** (timing, magnitude, locations) and, at most, say that it is “consistent with” a general pattern (e.g. “pre‑holiday demand”) without asserting a concrete cause.
- Never present speculation as fact. If you are inferring, either (a) keep it very high-level and clearly framed as a hypothesis (“this pattern is consistent with…”) or (b) omit it. It is **better to say nothing** than to confidently state a cause you cannot prove from the tools you have.
