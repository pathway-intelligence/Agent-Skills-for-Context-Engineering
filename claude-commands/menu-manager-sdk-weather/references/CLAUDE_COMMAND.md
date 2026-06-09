allowed-tools: mcp__analytics__get_sales_timeseries, mcp__labor__get_location_daily, mcp__weather__get_daily_history, mcp__weather__get_hourly_forecast, mcp__dates__get_date_info, mcp__dates__resolve_relative_range, Bash, Read, Write, mcp__dates__resolve_dates_in_text
argument-hint: [window_days?]
description: Analyze how daily weather correlates with sales and labor over the last ~6 months using a Python script in the agent workspace.
---

# Goal
Use the **sales analytics tools**, **labor tools**, **weather tools**, and a Python script **inside your Claude workspace** to understand how **daily weather** (temperature, precipitation) relates to **sales and labor** for this business over roughly the last 6 months.

You are not allowed to talk directly to databases or Weatherbit from your Python script. All external data must come from the MCP tools listed above. The Python script runs only on local files in your workspace.

The final report should:
- Bottom line upfront: first sentence should always be the final conclusion. The first section should not have a title. 
- Highlight where **weather clearly drives demand** (e.g., hot days = more sales, rainy days = softer traffic).
- Show how **labor tracks (or fails to track)** those patterns.
- Use plain language descriptions of correlation strength (e.g., “strong positive relationship”, “no clear relationship”) instead of stats jargon.
- Be grounded in actual calculations from the Python script you author and run via Bash.
- If any location has very little data, assume it is a test location and ignore it (East Nashville, Edleys for example)
- IF THERE IS NO LABOR DATA, DO NOT FUCKING MENTION IT. 
- Be soft with the language when recommending things. Do not say shit like "cut this or cut that". You must say "consider doing this.."



# Inputs
- Business ID: use the session `business_id` from state. Do **not** ask the user for it.
- Restaurants: use the restaurant list already in state (do **not** query for more).
- If any location has very little data, assume it is a test location and ignore it (East Nashville, Edleys for example)
- Window: optional `$1` integer number of days (e.g., `180`). If not provided or invalid, default to 180 (≈ last 6 months).

Do **not** ask the user for dates or locations; derive everything from the business context and tools.

# Protocol (high level)

1) **Resolve business, restaurants, and window**
   - Take `business_id` and the restaurant list from conversation state. If either is missing, reply “Missing business context.” and STOP.
   - Resolve `window_days`:
     - If `$1` is a positive integer, use it.
     - Otherwise default to `180`.
   - Use the date tools (`mcp__dates__resolve_relative_range`, `mcp__dates__get_date_info`) to resolve the exact calendar start and end dates for “last {{window_days}} days” in the business’ local timezone, so you have concrete `start_date` and `end_date` (YYYY-MM-DD) for each restaurant.

2) **Fetch daily sales via analytics tools**
   - For each restaurant in state:
     - Choose an output filename such as `weather_sales_<restaurant_id>.json`.
     - Call `mcp__analytics__get_sales_timeseries` with:
       - `restaurant_id`: the restaurant UUID from state.
       - `start_date` / `end_date`: the resolved start/end for this window (in local date form, e.g., `2025-06-01`).
       - `granularity`: `"day"`.
       - `top_n`: keep small (e.g., 3–5) to limit human-readable output.
       - `output_file`: the filename you chose (e.g., `weather_sales_<restaurant_id>.json`).
   - The tool will write a compact JSON array of daily sales records into your Claude workspace directory (under the path given in `MENU_MANAGER_WORKSPACE_DIR`). You do **not** need to parse the human-readable text; the Python script will read these JSON files directly.

3) **Fetch daily labor via labor tools**
   - For each restaurant in state:
     - Choose an output filename such as `weather_labor_<restaurant_id>.json`.
     - Call `mcp__labor__get_location_daily` with:
       - `restaurant_id`: the restaurant UUID.
       - `start_date` / `end_date`: same window as sales.
       - `output_file`: the filename you chose (e.g., `weather_labor_<restaurant_id>.json`).
   - The tool will write a compact JSON array of daily labor records into your Claude workspace directory. Again, you do **not** need to parse the returned text; the Python script will consume these JSON files.

4) **Fetch daily weather via Weather tools**
   - For each restaurant in state, determine its approximate coordinates (lat/lon). If those are not available in state, you may:
     - Reuse any coordinates already seen in other tools, or
     - If absolutely necessary, use a sensible shared lat/lon representative of the business’ main city (but make it clear in your report).
   - For each restaurant (or shared coordinate set), for the same `start_date`/`end_date` window:
     - Choose an output filename such as `weather_daily_<restaurant_id>.json` (or a shared filename if using a single coordinate).
     - Use `mcp__weather__get_daily_history` with:
       - `lat` / `lon`: the coordinates for this restaurant (or shared location).
       - `start_date` / `end_date`: same window as sales/labor.
       - `restaurant_id`: the restaurant UUID (or empty if shared).
       - `output_file`: the filename you chose (e.g., `weather_daily_<restaurant_id>.json`).
   - The tool will write a compact JSON array of daily weather records (date, temp, precip, etc.) into your Claude workspace directory. The Python script will read these JSON files; you do not need to parse the textual summary.

5) **Run the existing Python bucket/delta script in the workspace**
   - A script named `weather_analysis.py` is already copied into your Claude workspace `cwd` at session start. **Do not overwrite this script** unless it is clearly missing or broken.
   - Your default behavior should be:
     - Assume `weather_analysis.py` exists in the current directory.
     - Use `Bash` to run it (see step 6 below).
   - Only if `python weather_analysis.py` fails with a “file not found” type error should you consider creating a new script with `Write`, following the same structure and behavior described here.
   - What the script does (no correlations):
     1. Reads the local files you just wrote (`weather_sales_*.json`, `weather_labor_*.json`, `weather_daily_*.json`).
     2. Joins by `(restaurant_id, date)` to get daily rows with revenue, labor, temp, precip, and derived `sales_per_labor`.
     3. Builds **day-of-week baselines** per restaurant:
        - For each DOW (Mon–Sun): average revenue and average sales-per-labor (where defined).
     4. For each restaurant, compares weather **buckets vs the DOW baseline**:
        - Precip buckets: `dry` (precip <= 0) vs `wet` (precip > 0).
        - Temp buckets: `cold` (<50°F), `mild` (50–80°F), `hot` (>80°F).
        - Subsets: `all`, `weekday`, `weekend`.
        - For each bucket it reports:
          - `N_days`
          - `avg_revenue`
          - `avg_rev_index` (revenue / baseline for that DOW)
          - `pct_change_vs_baseline` (percentage change vs that DOW baseline)
          - `avg_spl` (sales per labor dollar, where defined)
          - `avg_spl_index` and `pct_change_spl_vs_baseline`
        - If `N_days` is below the script’s `min_bucket_n`, the % deltas and indices are null to indicate “not enough data.”
    5. Prints a **JSON object** to stdout (no narrative). Shape:
        - `meta`:
          - `min_bucket_n`
          - `temp_buckets`: thresholds for cold/mild/hot
          - `precip_buckets`: definitions for dry/wet
          - `total_restaurants`, `total_days`
        - `per_restaurant`:
          - `baselines.dow`: per-DOW `N`, `avg_revenue`, `avg_spl`
          - `precip`: `all`/`weekday`/`weekend` each with `dry` and `wet` bucket stats
          - `temp`: `all`/`weekday`/`weekend` each with `cold`, `mild`, `hot` bucket stats

6) **Run the script via Bash and capture the output**
   - From your current workspace `cwd`, use `Bash` to run the script, for example:

```bash
python weather_analysis.py
```

   - Capture the script’s stdout and treat it as JSON. Do **not** expect Markdown from this script; it only outputs bucketed stats and % deltas in JSON form.
   - If the script fails due to data issues (e.g., not enough files or joined rows), you may adjust how you call the tools and re-run it. Avoid rewriting the script unless there is a clear, correctable code error.

6.5) **Fetch a 7-day forecast for the “Next steps” section**
   - After you have your analysis JSON, call `mcp__weather__get_hourly_forecast` once to fetch a 7-day daily forecast.
   - Use a sensible lat/lon (e.g., the primary/shared coordinates you used for history). Keep `days` at 7 and avoid verbose language; you only need a concise summary for the “Next steps” section.

7) **Turn the script output into the user-facing report**
   - Parse the JSON emitted by `weather_analysis.py` and treat it as the **source of truth** for all numeric claims.
   - If labor data is missing or sparse (SPL fields null), focus on the sales vs weather bucket deltas and note that SPL impacts are unavailable.
   - Base the narrative on `% change vs baseline` and `N_days` in each bucket, e.g., “wet weekends at Sylvan run ~15% below typical weekends (N=22).”
   - Do NOT invent numbers or interpolate; if a bucket’s % deltas are null (insufficient N), say so or skip it.
   - Keep the final message under ~30 lines and structured into short sections and bullets.
   - In the “Next steps” section, include a short 7-day outlook from the forecast call (e.g., any high-heat days, rain days, and a one-line takeaway).

8) **Final date sanity check (REQUIRED)**
   - After you have composed your final report text (based on the script output), you MUST call
     `mcp__dates__resolve_dates_in_text` with your entire draft answer in the `text` field before
     returning anything to the user or saving to the feed.
   - Use the corrected text from that tool as the final message you present (and persist, if you later save it as a card).

# Safety
- Keep date ranges consistent between sales/labor and weather; they should cover the same `window_days`.
- Handle missing or sparse data by skipping locations/buckets with too few joined days; do not fabricate numbers.
- Use **all** valid joined daily rows in the window when computing buckets. Do not arbitrarily sample or throw away days unless they truly lack data (e.g., missing weather or sales).
- Avoid statistical jargon and overconfident causality claims; describe findings as patterns and relationships only, tied to the reported % deltas and N.
