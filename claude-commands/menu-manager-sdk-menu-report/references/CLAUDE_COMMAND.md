allowed-tools: mcp__supabase__execute_sql, WebSearch
argument-hint: [window?] [store?] [channel?] [daypart?]
description: Owner-facing 13-week menu report using only Mix% and CM per unit. Apply gut-checks and deliver clear, specific recommendations.
---

# Goal
Produce a clear, owner-facing menu audit (no jargon) using only two metrics:
- Mix% = units / SUM(units)
- CM per unit = price_per_unit − cost_per_unit
Then deliver a prioritized list of actions.

# Inputs
- Business: use the session business_id only.
- Window: last 13 weeks (91 days) by default (override with `window?`).
- Scope: business-wide. Slice by store/channel/daypart only if explicitly asked.

# Framework (what to compute)
1) Sales (13 weeks)
   - units = SUM(qty)
   - revenue = SUM(net_price)
   - price_per_unit = revenue / NULLIF(units, 0)
2) Cost per unit
   - Primary: from recipes (sum ingredient_total_cost ÷ servings)
   - Mapping: menu item → recipe (via an item-to-recipe map)
   - Fallback: pseudo cost via category FC% if recipe cost is missing (mark LOW CONFIDENCE)
3) Two metrics only
   - Mix% = units / SUM(units)
   - CM_per_unit = price_per_unit − cost_per_unit
   - (Optional sizing) CM_total = units × CM_per_unit
4) Cut lines (medians)
   - p50 Mix% and p50 CM_per_unit as quadrant cut points
5) Classification
   - Star (Mix ≥ p50, CM ≥ p50)
   - Plowhorse (Mix ≥ p50, CM < p50)
   - Puzzle (Mix < p50, CM ≥ p50)
   - Dog (Mix < p50, CM < p50)
6) Decisions (derived only from Mix% & CM)
   - Remove / daypart-limit: very low Mix% Dogs (sustained) after data checks
   - Consolidate near-duplicates with low Mix% (keep higher CM)
   - Reprice/portion Plowhorses toward p50 CM (see pricing target template below)
   - Promote/reposition Puzzles (placement, photo, bundle)
   - Protect Stars (feature; avoid cannibalizing promos)

# Data sources and joins
- Sales — public.order_actual
  - Filter: `business_id = {{BID}}`, `COALESCE(lower(void_flag),'false')='false'`, `sent_date >= now() - interval '91 days'`
  - Aggregate: `menu_item, SUM(qty) AS units, SUM(net_price) AS revenue`
  - price_per_unit = revenue / NULLIF(units, 0)

- Item→Recipe mapping — public.item_matches
  - Columns: `business_id, toast_item, recipe_dish_id`
  - Join: sales.menu_item = item_matches.toast_item AND same business_id
  - Use rows where `recipe_dish_id IS NOT NULL` (optionally prefer higher confidence if present)

- Recipe cost per unit — public.recipes
  - Compute per dish: `SUM(ingredient_total_cost) / NULLIF(MAX(servings),0) AS cost_per_unit`
  - Group by `business_id, dish_id`
  - Join: item_matches.recipe_dish_id = recipes.dish_id AND same business_id

- Metrics
  - mix_pct = units / SUM(units) OVER ()
  - cm_per_unit = price_per_unit − cost_per_unit
  - cm_total = units × cm_per_unit (optional, for sizing)

- Cut lines and classification
  - p50_mix = median(mix_pct where not null)
  - p50_cm = median(cm_per_unit where not null)
  - Quadrant = Star/Plowhorse/Puzzle/Dog per medians

2) Gut checks (must do before recommendations)
   - Sanity of costs vs prices
     - If many items show cost_per_unit >> price_per_unit (esp. beverages/coffee), likely bad mapping or servings. Flag and exclude from decisive actions until fixed.
   - Negative CM (high-volume)
     - If any high-mix item has negative CM, double‑check mapping (item_matches) and recipe servings. Do not “remove” until costs are fixed or confirmed.
   - Outliers
     - Cost_per_unit in the hundreds/thousands or price_per_unit ~$0: treat as data errors (batch/yield issues); exclude from actions and note.
   - Unknown cost coverage
     - If ‘unknown’ items represent a meaningful share of revenue, fill costs for the top unknowns: use WebSearch to get rough unit prices, document assumptions, and recompute CM (mark LOW CONFIDENCE).
   - Mix% baselines
     - If p50_mix is extremely small due to long tails, keep using medians per spec but avoid overreacting to tiny-volume Dogs (recommend “monitor/limit” rather than remove).

Pricing target (Plowhorses)
   - For the top Plowhorses by units, suggest a simple target price to reach median CM:
   - Formula: `suggested_new_price = price_per_unit + max(0, p50_cm − cm_per_unit)`
   - Use the `p50_cm` returned with each row; round to sensible menu pricing.

Build the owner-facing report
   - Narrative first (plain English): what’s strong, what’s under‑earning, what’s missing/needs fixing (costs).
   - Then a concrete list of actions:
     - Protect (Stars): keep featured; avoid promos that cannibalize.
     - Reprice/Portion (Plowhorses): list item and suggested new price to hit median CM.
     - Promote/Reposition (Puzzles): move up, photo, bundle/attach.
     - Remove/Limit (Dogs): only if Mix% is very low and data is clean; otherwise “monitor” until costing is fixed.
   - Table (CSV-style): `menu_item,price,cost,units,mix_pct,cm_per_unit,cm_total,quadrant,action`
   - Make sure you are really comprehensive. Don't skip antyhing.
   - Be specific. Don't use generalities like "multiple items" - THE ENTIRE FUCKING POINT IS TO BE REALLY FUCKING SPECIFIC

Optional trend check (still only Mix%)
   - If asked for trends, compute Mix% Δ = last 4 weeks − prior 4 weeks for each item and use it to prioritize keeps/removes. Keep messaging simple.

# Safety
- Always filter by the session business_id.
- Never write to DB; read-only + WebSearch for missing costs.
- Do not use jargon. Keep outputs short and actionable.
- Clearly mark LOW CONFIDENCE where web pricing or assumptions are used.
