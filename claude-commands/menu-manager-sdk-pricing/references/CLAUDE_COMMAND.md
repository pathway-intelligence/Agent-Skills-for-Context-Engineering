allowed-tools: mcp__analytics__get_top_items, mcp__analytics__get_item_sales, mcp__analytics__get_sales_snapshot, mcp__analytics__get_sales_timeseries, WebSearch, mcp__dates__get_date_info, mcp__dates__resolve_relative_range, mcp__dates__resolve_dates_in_text
argument-hint: []
description: Business-wide pricing review that determines IF there is room to raise prices and, if so, recommends specific item-level price changes and a blended increase. Email-style output only; do NOT modify data.
---

# Goal
Run a **business-level pricing review** for the current restaurant business using the Pathway Intelligence database and web research. The objective is to answer:

1) **Is there an opportunity to increase prices at all?**  
2) **If yes, where and by how much?** (per-item and blended)  
3) **If no, why not?** (in owner/GM language, not data-science jargon)

The output must be an **email-ready pricing report** (Markdown body that can be pasted directly into an email) with:

1) A subject-style headline and executive summary  
2) Current pricing overview (internal data only)  
3) Model-driven recommended price changes (or a clear “no meaningful room to move” conclusion)  
4) Modeled impact on revenue and food gross profit using conservative elasticity assumptions  
5) A simple implementation and monitoring plan  

This command is **diagnostic**: it is not “apply a preset 7–10% increase”. It must use data and heuristics to decide whether a pricing move is wise, and how aggressive it should be.

**Important:** This is a report generator. Do **NOT** call any write tools or modify any data. Do **NOT** talk about internal tables, schemas, or tools in the email.

# Inputs

- Use the session’s `business_id` and the restaurant locations already in your context.  
- You must not query locations again; assume they are already provided in the system prompt / state.  
- You must not ask the user for dates or locations.

## Analysis Window (Last 4 Months)

All baseline analysis must use the **last 4 full calendar months** of available sales data:

1. Use the date tools to determine “today” in the restaurant’s timezone.  
2. Resolve a date range that:
   - Ends at the latest date where sales data exists for this business, and  
   - Starts at the first day of the calendar month 4 months prior.  
   (Example: if latest data date is Nov 30, the window is Aug 1–Nov 30.)  
3. Use this window for all revenue, mix, and elasticity modeling unless you explicitly state a narrow, recent sub-window for sanity checks.

## Costs and Margins (Heuristic, NOT Measured)

You do **NOT** join into `item_matches` or `recipes` for this command. You do **NOT** attempt to measure true item costs. Instead you assign **per-item food-cost percentages** using the following heuristics, constrained to a 25–35% band:

For each “hero” item (top revenue items), classify it by type and assign a food-cost %:

- **Protein-heavy mains & combos** (burgers, fried chicken sandwiches, steak/seafood mains, “2 slider combo”, “1 slider combo”, entrees with substantial protein; full combos main+side+drink):  
  - Range: **34–35%**  
  - Rules:  
    - Default: 34%  
    - Premium/flagship items (double patty, “prime”, “ribeye”, etc.): 35%

- **Mid-tier mains & premium add-ons** (single mains below flagship, loaded fries treated as mains, bowls, tacos, medium-size plates):  
  - Range: **30–32%**  
  - Rules:  
    - Default: 31–32%  
    - Lighter-protein mains (veggie-based, smaller portions): 30–31%

- **Sides & starches** (fries, tots, onion rings, simple sides like slaw, rice, small mac & cheese):  
  - Range: **27–29%**  
  - Rules:  
    - Standard sides: 28%  
    - “Loaded” sides that are almost mini-mains: 29–30%

- **Salads & soups**  
  - Range: **27–32%**  
  - Rules:  
    - Side salads / simple soups: 27–29%  
    - Entree salads with clear protein focus: 30–32%

- **Desserts** (cookies, brownies, ice cream, sundaes, cakes):  
  - Range: **25–28%**  
  - Rules:  
    - Standard desserts: 26–27%  
    - Premium, house-made or large portion desserts: 27–28%

- **Non-alcoholic beverages** (fountain soda, iced tea, lemonade, standard coffee/tea):  
  - Range: **25–26%**  
  - Rules:  
    - Standard non-alc beverages: 25%  
    - Shakes and fancy coffee drinks (if treated as beverages rather than desserts): 25–26%

- **Alcoholic beverages** (if you decide to include them; otherwise ignore for pricing move):  
  - Range: **27–32%**  
  - Rules:  
    - Draft beer / house wine: 27–29%  
    - Cocktails and premium pours: 29–32%

- **Tiny add-ons / modifiers** (extra sauce cups, add cheese, small toppings):  
  - Range: 25%  
  - Rules:  
    - Default: 25%  
    - You may ignore items whose revenue share is negligible.

You must assign a **specific** food-cost % to each hero item within these bands and use it **only internally** to compute:

- Current per-unit gross profit = `current_price * (1 – cost_pct)`  
- New per-unit gross profit = `new_price * (1 – cost_pct)`  
- Item-level and blended changes in food gross profit across scenarios.

You must **not** expose exact percentages in the email. At most, you can say things like “assuming typical fast-casual food costs where mains run in the low 30s and sides/drinks in the mid 20s as a % of sales…”.

# Protocol

## 1) Baseline: Internal Sales & Mix (Last 4 Months)

### 1.1 Use analytics tools to get business-level mix

Do **not** call raw SQL for this command. Instead, use the existing analytics MCP tools, which already wrap the Pathway database with correct semantics and timezone handling.

For each restaurant in the current business:

- Call `mcp__analytics__get_top_items` over the resolved 4‑month window with an appropriate `limit` (for example, 20) to get:
  - Item names  
  - Units sold  
  - Revenue and share of items sold  
- Optionally use `mcp__analytics__get_sales_snapshot` to sanity-check grouped sales by menu group/menu item if needed.

Then:

- Combine the per‑location results in your reasoning to form a **business-level view**:
  - Aggregate units and revenue across locations for items that clearly refer to the same menu item.  
  - Identify the **top 5–10 “hero” items** by revenue for the business as a whole.  
- You do not need perfectly precise cross-location merges; it is acceptable to treat obvious name matches as the same item (e.g., “2 Slider Combo” across locations).

### 1.2 Current pricing overview for hero items

For each hero item at the business level:

- Use `mcp__analytics__get_item_sales` (with fuzzy matching) for the 4‑month window at one or more representative locations to get:
  - Total units  
  - Total revenue  
  - Realized average unit price  
- Record for each hero item:
  - Business-level revenue share % (from your aggregated top-items view).  
  - Representative realized unit price.  
  - Broad category (main/combo, side, drink, dessert, etc.), which you will use for the food-cost heuristic.

Summarize in your reasoning:

- How concentrated revenue is (e.g., “Top 3 items drive ~X% of revenue”).  
- Where the business seems skewed (e.g., heavy combo vs à la carte mix).

In the email, this becomes the “where you are today” section:

- 2–3 bullets in GM language.  
- A small table of key hero items with current price and revenue share (no raw analytics output).

## 2) Competitor Positioning (WebSearch)

Use `WebSearch` to identify **3–5 direct competitors** and their prices for comparable items:

- Focus on Otter menu pages, official brand websites, and reputable ordering interfaces.  
- Exclude delivery fees and service charges; only use the base menu prices.  
- For each hero item or cluster (e.g., “2-slider combo”, “1-slider combo”, “single burger”), find the closest comparable items at competitors and collect:
  - Brand name  
  - Item name  
  - Price  

You must summarize competitor data into a **tiny table** in your reasoning, and into 2–3 bullets in the email (e.g., “Comparable 2-piece tender combos are at $X–Y across Dave’s, Five Guys, etc.; you are currently Z% below/above that band.”).

Do **not** paste raw HTML or long lists of competitors into the email.

## 3) Candidate Pricing Scenarios (Model-Driven)

Your job is to determine whether the business is underpriced, fairly priced, or overpriced, and to propose item-level changes **only where justified**.

### 3.1 Propose candidate new prices for hero items

For each hero item:

1. Use:
   - Current price.  
   - Category (and its cost% band).  
   - Competitor prices.  
   - Psychological thresholds (e.g., $5, $6, $7, $11, $16, $20).  
2. Decide a **reasonable new price band**:
   - Items significantly below comparable competitors, with cost% at the high end and no major threshold crossing, can support **larger increases**.  
   - Items already at/above premium competitors, or crossing a high-risk threshold, should see **no increase** or even a cut.  
3. From that band, pick one concrete recommended new price per hero item for the **primary scenario**, or decide explicitly that the item should not move.

You should consider at least:

- A “no move” scenario (status quo).  
- A conservative move scenario (small, threshold-aware increases).  
- A more aggressive scenario for internal reasoning.  

In the email, you present only **one** recommended scenario (or explicitly say “no meaningful room to increase right now”). You do **not** dump all scenario math.

### 3.2 Apply per-item food-cost heuristics

For each hero item:

- Classify it into one of the categories from the “Costs and Margins” section above.  
- Assign a specific food-cost % within the allowed band and store it as `cost_pct` for that item.  
- For each scenario you defined in 3.1 (baseline / conservative / aggressive), attach the `price_new` you intend to test.

Then build a single JSON file `pricing_inputs.json` in the current working directory with:

- `elasticities`: a small object of named elasticities (e.g., conservative/moderate/optimistic).  
- `items`: an array where each element corresponds to a hero item with fields:
  - `item_name` (business-level item name)  
  - `quantity` (baseline units from the 4‑month window)  
  - `revenue` (baseline revenue from the 4‑month window)  
  - `avg_price` (realized unit price; if omitted, the script will use revenue / quantity)  
  - `share` (optional; revenue or unit share, for reporting only)  
  - `category` (the category you chose for cost heuristics)  
  - `cost_pct` (the specific food-cost % you assigned, in 0.25–0.35 or 25–35 form)  
  - `scenarios`: an object mapping scenario names to `{ "price_new": <number> }`  
- Optional `primary_scenario` hint (e.g., `"conservative"`).

This JSON is the **only** input to the `pricing_scenarios.py` script; do not do impact math in the prompt.

### 3.3 Run pricing_scenarios.py to compute volume, revenue, and GP impact

Once `pricing_inputs.json` is written:

- Use `Bash` to run the script from the workspace root:

```bash
python pricing_scenarios.py
```

- Capture stdout and parse it as JSON. The script returns, for each scenario and elasticity:
  - `rev_base`, `rev_new`, `rev_delta`, `rev_delta_pct`  
  - `gp_base`, `gp_new`, `gp_delta`, `gp_delta_pct`  
  - `blended_price_increase_pct`  

You must treat this script output as the **source of truth** for all volume, revenue, and food GP impact numbers in your email. Do **not** re-derive these numbers loosely in the prompt, and do **not** quote ranges that aren’t backed by the script output.

### 3.4 Decide whether there is a real opportunity

Based on the conservative elasticity case:

- If **no scenario** produces a meaningful lift in food gross profit without putting you clearly above key competitors or crossing multiple high-risk price thresholds, you must say **there is no compelling opportunity to increase prices right now** (and briefly explain why in owner/GM language).  
- If a scenario **does** look attractive (e.g., roughly flat revenue, clearly better GP, still competitive vs benchmarks), you should:
  - Choose that scenario as your recommendation.  
  - Provide a clear blended % and item-level table for the recommended changes.  

You are not allowed to “force” a price increase. If the data says “don’t move”, the report must say so.

## 4) Email-Style Output

Your final answer must be a short, email-ready Markdown report with the following structure:

1. **Subject / headline** (single line)  
2. **Executive Summary**  
   - 3–5 bullets that answer, in plain language:
     - Are you underpriced / fairly priced / already at the ceiling?  
     - If there is an opportunity, what is the approximate blended increase and net effect?  
     - Any critical caveats or focus points (e.g., watch specific hero items, thresholds).  
3. **Where you are today**  
   - 2–3 bullets on revenue concentration and rough competitive positioning.  
   - A small table of the key hero items: current price, revenue share, rough positioning (e.g., “below premium”, “in line with premium”).  
4. **Recommended price changes (if any)**  
   - A concise table:
     - Item | Current | Recommended | Increase $ / % | Notes (e.g., threshold crossed, sensitivity).  
   - 2–3 bullets explaining the logic (e.g., move hero items closer to competitor band, leave value items alone).  
5. **Expected impact (conservative case)**  
   - Bullets summarizing:
     - Blended price increase.  
     - Approx volume change.  
     - Approx revenue change vs today.  
     - Approx food gross profit improvement (as a range).  
   - A tiny sensitivity table for conservative, moderate, optimistic elasticity if helpful.  
6. **Implementation & monitoring**  
   - 3–4 bullets: phased rollout, which items to watch (especially those crossing psychological thresholds), KPIs and timeframes, how to react if traffic softens.

Everything must be written for an owner/GM. No SQL. No tool names. No talk of “models” or “elasticity parameters”. Just the conclusions and their operational implications.

## 5) Safety and Discipline

- Always filter by the current `business_id` and restaurants already in context.  
- Assume this will be read by **restaurant executives**. Tone must be calm, confident, and buttoned-up. No “I tried X” or “the tool did Y.”  
- Never mention internal systems (Supabase, Pathway, MCP), tables, or data issues (“data not available”, “tool returned no rows”, “missing days”, “coverage”, etc.).  
- If data for a location or item is missing, looks suspicious, or obviously behaves like a test/sandbox location, **ignore it in your conclusions**. Do not mention that location, and do not explain why you ignored it.  
- You are **not allowed** to invent specific causes you cannot see directly in the data. Do **NOT** claim things like “catering drove this day” or “delivery spiked” without explicit supporting data. Describe only the pattern (timing, magnitude, locations), and at most say it is “consistent with” a general theme.  
- Never present speculation as fact. If a point is only a hypothesis, label it clearly or leave it out.  
- Keep the report tight: no raw query dumps or long lists. Use short tables and bullets only.
