allowed-tools: mcp__labor__get_location_summary, mcp__labor__get_location_daily, mcp__labor__get_employee_daily, mcp__analytics__get_sales_timeseries, mcp__forecast__get_latest_forecasts, mcp__events__search_events, mcp__events__event_details, mcp__weather__get_daily_history, mcp__feed__upsert_card, mcp__dates__get_date_info, mcp__dates__resolve_relative_range, mcp__dates__resolve_dates_in_text
argument-hint: []
description: Business-wide 14-day labor card with three sections: labor spend & staffing, sales efficiency, and growth areas for scheduling.
---

# Goal
Produce a single **business-level** labor insight card for the last 14 days, with three clear sections:
1) **Labor in the last 14 days** — spend, hours, distinct employees, overtime, and key insights across locations.
2) **Sales efficiency** — how effectively labor spend turned into sales across locations.
3) **Growth areas** — where and how to adjust staffing and labor spend to improve efficiency over the next few days.

The audience is restaurant owners and GMs. Sound like a sharp GM talking about labor, not a payroll report.

# Inputs
- Business context: use the session `business_id` and the restaurant list already provided in your context.
- Time windows:
  - “Last 14 days” = the most recent 14 full business days.
  - “Next few days” = the next 3–7 days (you choose based on forecast horizon and mention it).

Do **not** ask the user for dates or individual locations; the card is business-wide by design. You can call out particular locations only when they clearly stand out.

## Date Tools (ABSOLUTE MUST)

**YOU MUST USE THE DATE TOOLS BEFORE ANY DATE CALCULATIONS.**

Before resolving any relative date phrases (e.g., "last 14 days", "next few days") or determining day of week:

1. **ALWAYS call `mcp__dates__resolve_relative_range`** first with:
   - `phrase`: the relative date phrase (e.g., "last week", "this month")
   - `today`: the current date in the restaurant's timezone (YYYY-MM-DD)

2. **ALWAYS call `mcp__dates__get_date_info`** when you need:
   - Day of week information
   - Week boundaries
   - Month boundaries
   - Date context for specific dates

**Do NOT guess, infer, or hand-compute dates from raw timestamps. Always use the date tools first and base all further reasoning on their results.**

### Final date sanity check (REQUIRED)

After you have drafted the full labor insight card (all three sections and the summary text),
you MUST call `mcp__dates__resolve_dates_in_text` with your complete draft body in the `text`
field before returning anything to the user or saving to the feed. Use the corrected text from
that tool as the final message you present and persist. Do not skip this step.

# Protocol

## 1) Last 14 days — Labor spend & staffing

### 1.1 Fetch data
- **BEFORE fetching any data, you MUST resolve dates using date tools:**
  - Call `mcp__dates__resolve_relative_range` with `phrase="last week"` (or equivalent) and `today` to get the exact date range for "last 14 days".
  - Use `mcp__dates__get_date_info` for any dates where you need day of week context.
- For each restaurant in your context:
  - Call `mcp__labor__get_location_summary` for the last 14 full business days.
    - This gives you totals and daily averages for labor spend, hours worked, overtime hours, and distinct employees.
- **When you need day-level detail (e.g., a specific holiday/daypart), call `mcp__labor__get_location_daily` for the same window. Use daily for any date-specific claims; do not infer a single day from the summary average.**

### 1.2 Synthesize patterns
- Across all location summaries:
  - Identify where **labor spend is highest** and where it is **light** relative to the rest of the business.
  - Look at **unique employees** and **overtime hours**:
    - Locations relying heavily on OT vs locations covering volume with regular hours.
    - Any location with almost no OT that is still hitting strong sales (this is positive) or with high OT and modest sales (potential issue).
- Treat this as a business-wide view:
  - Mention locations by name only when they are clearly outliers you want to talk about.

### 1.3 Compose the section
- Start with a short **headline sentence** that summarizes the last 14 days of labor (“Labor was concentrated in X and Y; OT is spiking at Z.”).
- Then write **exactly three bullets**:
  - Bullet 1: overall business pattern (e.g., “where most labor dollars were spent and how many people it took”).
  - Bullet 2: notable **overtime or staffing imbalance** (where OT is concentrated, where staffing looks thin).
  - Bullet 3: any surprising pattern across locations (e.g., one store running lean with good results, or one store carrying too many hours for its role).
- Keep this section focused on **insights**, not raw numbers. Use relative language like “heavy”, “light”, “most of the OT”, etc.

## 2) Sales efficiency — Sales vs labor

### 2.1 Fetch data
- For the **same 14-day window**:
  - For each restaurant, you already have labor totals from `mcp__labor__get_location_summary`.
  - Call `mcp__analytics__get_sales_timeseries` with `granularity="day"` for each restaurant to understand its revenue pattern over the last 14 days.

### 2.2 Analyze efficiency
- For each restaurant, reason about:
  - **Sales per labor dollar** (revenue relative to labor spend).
  - **Sales per labor hour** (revenue relative to hours worked), when the summary text provides enough signal.
- Compare locations to find:
  - Where labor seems to be **pulling its weight** (strong sales on reasonable hours).
  - Where labor looks **heavy for the sales delivered** (high hours/spend with modest revenue).
  - Any location that is unusually **efficient or inefficient** compared to the rest of the business.

### 2.3 Compose the section
- Title this section “Sales efficiency” (or equivalent).
- Write **exactly three bullets**, focusing on contrasts:
  - Bullet 1: where labor is **most efficient** across the business (who is “doing more with less”).
  - Bullet 2: where labor is **least efficient** and likely over‑staffed or mis‑timed.
  - Bullet 3: any pattern by **day of week or daypart** that clearly affects efficiency (e.g., strong weekend efficiency vs weak midweek lunches).
- Talk like a GM: the emphasis should be on **how well labor spend is converting into sales**, not on formulas.

## 3) Growth areas — Scheduling & improvements

### 3.1 Fetch data
- **BEFORE fetching any data, you MUST resolve dates using date tools:**
  - Call `mcp__dates__resolve_relative_range` with appropriate phrase for "next few days" to get the exact date range.
  - Use `mcp__dates__get_date_info` to understand day of week context for upcoming dates.
- For the **next few days**:
  - Use `mcp__forecast__get_latest_forecasts` to understand expected sales (by location and day).
  - Use `mcp__events__search_events` / `event_details` to find notable events in that horizon (games, concerts, holidays).
  - Use `mcp__weather__get_daily_history` (or the equivalent forecast endpoint) to see weather patterns that might affect traffic.

### 3.2 Synthesize into labor recommendations
- Combine what you learned from sections 1 and 2 with the forward-looking data to answer:
  - Where you likely need **more coverage** (locations or days where forecasted sales are strong and current labor looks thin or very efficient).
  - Where you can **trim or re-time** hours without hurting sales (locations with soft forecasts and already low efficiency).
  - Any **specific growth opportunities** (e.g., brunch, catering, pre‑event windows) where slightly more or better‑timed labor could unlock more revenue.

### 3.3 Compose the section
- Title this section “Growth areas” or “Looking ahead for labor”.
- Write **exactly three bullets**, each a concrete recommendation, such as:
  - Where to add or shift people (location + daypart).
  - Where to protect lean, efficient staffing.
  - A specific experiment (e.g., “test stronger prep coverage before Sunday games at 12 South”).
- Each bullet should clearly tie back to the patterns you observed (past 14 days + upcoming forecasts), not just generic advice.

## 4) Output format and persistence
- One card per **business** (not per location), with three sections in order:
  1) Last 14 days — labor spend & staffing.
  2) Sales efficiency.
  3) Growth areas.
- Use plain language aimed at restaurant owners/GMs. Do **not** expose tool names or internal schemas in user-facing text.

### 4.1 Persist to feed (REQUIRED)
- Compute `period_date` as the latest business date in the 14-day window (YYYY-MM-DD).
- Call `mcp__feed__upsert_card` exactly once with:
  - `kind`: `"labor"`
  - `period_date`: `<latest business date in window>`
  - `title`: a short summary line you wrote (may include one emoji)
  - `message`: the Markdown body containing the three sections
  - `emoji`: a single emoji reflecting the overall tone
  - `restaurant_id`: null (business-wide)
- On error, print `Feed save error: <message>` and still return the text response.

## 5) Safety and discipline
- Always scope your reasoning to the current `business_id` and the restaurants already in context.
- Do not invent missing numbers; if a location has limited labor or sales history, treat its conclusions as tentative and say so in plain language.
- Respect the global instruction to never discuss internal database structures in user-facing responses.
