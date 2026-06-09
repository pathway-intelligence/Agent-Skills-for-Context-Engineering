allowed-tools: WebSearch, mcp__recipes__get_dish_id, mcp__recipes__get_dish_details
argument-hint: [dish_id?] [dish_name?] [restaurant_id?] [yield?]
description: Approximate recipe cost by fetching the full recipe tree, doing quick web lookups for ingredient prices, normalizing units, and computing per-ingredient and total cost.
---

# Goal
Estimate cost for a recipe (including sub‑recipes) using quick, approximate web pricing. Return a clear per‑ingredient breakdown and totals.

# Inputs
- Business context: use the session business_id (for resolving dishes).
- One of: `dish_id` or `dish_name` (and `restaurant_id` if needed to disambiguate).
- Yield (optional): portions/batch to cost against; default to the recipe’s base yield.

# Protocol (text‑only output)
1) Resolve dish
   - If `dish_id` provided, use it. Otherwise, resolve via `mcp__recipes__get_dish_id` (prefer the provided `restaurant_id` when set).
   - On ambiguity, ask the user to clarify before proceeding.

2) Fetch recipe tree (expand sub‑recipes)
   - Call `mcp__recipes__get_dish_details` for the root dish.
   - Recursively expand any sub‑recipes referenced by the recipe into leaf ingredients.
   - Build a flat list: `[{ ingredient_name, quantity, unit }]` at the target yield. If yield differs from base, scale quantities proportionally.
   - Avoid cycles: track visited recipe IDs.

3) Price lookup (approximate)
   - For each leaf ingredient, construct a short search query:
     - `"<ingredient_name> price per <unit>"` (e.g., lb, kg, oz, L, each)
   - Use `WebSearch` to fetch 2–3 recent results. Extract:
     - Observed price and pack size (e.g., $X for Y lb). Compute unit price (e.g., $/lb).
     - Take a robust median across results. If pack size unclear, prefer common commodity sizes and note uncertainty.
   - If only volume pricing is found but the recipe quantity is mass (or vice‑versa):
     - Prefer a same‑dimension price. If unavailable, convert using a reasonable assumption (water 1 g/ml; oil ~0.92 g/ml; flour ~0.53 g/ml). Mark the conversion as approximate.

4) Unit normalization and costing
   - Convert recipe quantity to the pricing unit (mass → g/kg/lb/oz; volume → ml/L/gal; each → each).
   - Compute `cost_i = required_qty_converted × unit_price`.
   - Collect `[{ ingredient, qty, unit, unit_price_basis, unit_price, cost }]` and sum `total_cost`.
   - If yield known, compute `cost_per_portion = total_cost / yield`.

5) Compose output (owner‑friendly)
   - Title (≤ 80 chars) + one emoji, e.g., `Approx Recipe Cost: $X total 🧮`.
   - Summary (≤ 3 lines): total cost, cost per portion (if available), note that pricing is approximate.
   - Table (compact): `Ingredient | Qty (unit) | Unit price (approx) | Cost`.
   - Notes: list any assumptions (density conversions, ambiguous brands/sizes).

# Safety
- Do not purchase or add to carts; this is estimation only.
- Do not store credentials or PII. WebSearch for public pricing only.
- Flag low‑confidence conversions explicitly. Avoid over‑precision (money 2 decimals).

