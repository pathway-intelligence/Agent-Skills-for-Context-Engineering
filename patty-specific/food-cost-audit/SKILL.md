---
name: food-cost-audit
description: >
  Systematic audit of theoretical food costs for a restaurant. Finds the highest-impact
  cost issues by analyzing top-selling dishes, their recipe costs, ingredient-level cost
  calculations, SKU linkings, and conversion factors. Guides the user through fixing
  issues by adjusting SKU links, editing SKUs, or modifying recipes.
---

# Food Cost Audit

## Use when

- User says "audit my food costs", "fix my recipe costs", "why are my costs wrong"
- User asks about theoretical food cost issues or inaccurate dish costs
- User wants to systematically find and fix cost problems across their menu
- User asks about a specific dish cost: "why is my burger cost so high", "check the cost on the Caesar salad"

## Two Modes

### Full audit (default)
User wants a broad sweep across their menu. Start from theoretical food cost output, identify what looks fishy, then follow all phases below.

### Single dish audit
User names a specific dish. Still call `get_theoretical_food_cost` for the date range first so you can see the dish's actual theoretical cost, modifier impact, warnings, and whether there are unmapped items around it. Then go to Phase 2 for that dish and continue Phase 3-5 focused on it only.

## Prerequisites

Before starting, you need:
1. **Restaurant ID** — ask the user which restaurant to audit
2. For full audit: **Date range** — default to last week if not specified
3. For single dish: **Dish name** — the user will provide it

## Audit Flow

### Phase 1: Start from theoretical food cost (do this first for BOTH modes)

1. Call `mcp__food_cost__get_theoretical_food_cost` with:
   - `restaurant_id`
   - `start_date`
   - `end_date`
   - `format="json"`
2. Use this payload as the source of truth for scoping the audit. It gives you:
   - `summary` — total theoretical cost %, total sales, unmapped revenue, modifier coverage
   - `by_dish` — per-dish qty sold, revenue, theoretical cost, modifier impact, warnings
   - `unmapped_items` — POS items generating revenue without recipe attribution
3. Before looking at recipe details, decide what seems fishy.

### What counts as "fishy"

Prioritize dishes and issues in this order:

**CRITICAL scope signals:**
- `summary.unmapped_items_revenue` is material — revenue is flowing through unmapped POS items
- A dish has `has_warning = true`
- A dish has high revenue but very low or zero theoretical cost
- A dish has high theoretical cost with low revenue or obviously bad cost %

**HIGH scope signals:**
- A dish has large `modifier_cost_impact` (positive or negative)
- A dish is among the top dishes by theoretical cost and also sells frequently
- A dish has suspicious cost per unit relative to selling price

**MEDIUM scope signals:**
- Modifier coverage shows unmatched or incomplete modifiers
- A dish has meaningful sales but no modifier data when you would expect modifiers

### Phase 1A: Pick audit targets from the theoretical food cost payload

For **full audit**:
1. Rank dishes from `by_dish` by a combination of:
   - highest revenue
   - highest theoretical cost
   - warnings
   - largest absolute modifier impact
   - suspicious cost % (`theoretical_cost / revenue`)
2. Pick the top 5-10 dishes that look most suspicious, not just the best sellers
3. If the theoretical food cost output looks clean but you still need broader coverage, use `mcp__analytics__get_top_items` as a secondary check to catch any high-volume dishes that deserve review

For **single dish**:
1. Find that dish in `by_dish`
2. Note its qty sold, revenue, theoretical cost, modifier impact, warnings, and linked POS items
3. Use that to frame the audit before drilling into recipe details

### Phase 2: Get full recipe details for each dish

For each target dish selected from Phase 1:

1. Call `mcp__recipes__get_dish_id` with the dish name to resolve the dish_id
2. Call `mcp__recipes__get_dish_details` with dish_id AND restaurant_id

The `get_dish_details` response is markdown containing per-ingredient:
- Recipe quantity and unit
- Full cost calculation chain: `cost_per_pack_unit / sku_pack_unit * conversion_factor * recipe_quantity = ingredient_total_cost`
- Which SKU is the **costing SKU** (used by the cost computation system)
- Which SKU is the **preferred SKU** (set by the user)
- Whether costing SKU and preferred SKU match or diverge
- Any `cost_null_reason` indicating why cost is missing
- Alternative SKUs available with their costs
- Sub-recipe details with yield and nested ingredients

### Phase 3: Triage — identify issues

For each dish, categorize issues by severity:

**CRITICAL (no cost at all):**
- Ingredient has `NO SKU LINKED` — no SKU exists for this ingredient at this restaurant
- Ingredient has `cost_null_reason: no_sku_linked` or `not_yet_computed`
- Sub-recipe has missing costs cascading to parent

**HIGH (wrong cost):**
- Costing SKU is NOT the preferred SKU — cost is being computed from a non-preferred SKU
- Costing SKU has `cost_per_pack_unit_latest` that differs significantly from `cost_per_pack_unit` used in recipe_costs — price has changed but cost hasn't recomputed
- `conversion_factor` is 1 but recipe_unit and sku_pack_unit are different units (e.g., recipe uses "oz" but SKU is priced per "lb" — conversion should be ~0.0625, not 1)
- Ingredient cost is unrealistically high or low relative to the dish's selling price (e.g., single ingredient > 50% of dish price)
- Theoretical food cost output shows large `modifier_cost_impact` but the recipe/SKU setup does not explain it cleanly
- Theoretical food cost output shows high revenue on a dish with implausibly low theoretical cost

**MEDIUM (suboptimal):**
- Preferred SKU has a lower cost_per_pack_unit than the costing SKU — could reduce cost by switching
- Alternative SKU from a different distributor has significantly better pricing
- SKU cost_per_case_latest is null (no recent purchase price)
- Theoretical food cost output shows unmatched POS items or modifier coverage gaps that point to mapping issues

**LOW (informational):**
- Ingredient has SKUs linked but no preferred set
- Multiple alternative SKUs exist with varying prices

### Phase 4: Present findings to the user

Present a summary organized by dish, sorted by total cost impact:

For each dish:
- Dish name, qty sold, revenue, theoretical cost, cost per serving, estimated dish cost %
- Number of ingredients with issues
- Any warning/modifier/unmapped signals seen in theoretical food cost
- Top issues with their severity

Then ask: "Which dish do you want to dig into first?" or "Should I start fixing the critical issues?"

### Phase 5: Fix issues with the user

For each issue, the fix depends on the type:

**No SKU linked:**
1. Call `mcp__skus__browse_ingredient_skus` with NO restaurant filter (or each other restaurant) to see how this ingredient is linked at OTHER locations. Other locations are the best source of truth — if the same business buys the same ingredient elsewhere, that SKU and price are likely correct for this location too.
2. Call `mcp__skus__browse_sku_catalog` to find candidate SKUs in the catalog for this restaurant
3. Call `mcp__purchases__get_sku_history` to check if the ingredient has been purchased recently (even if unlinked)
4. If a good match exists in step 1, 2, or 3, call `mcp__skus__link_sku_template` to link it
5. If no match exists anywhere, ask the user what they buy and from which distributor. NEVER create a SKU with a made-up price.
6. Only call `mcp__skus__create_sku` after the user provides the actual product details and cost

You MUST complete steps 1, 2, and 3 before proposing any action. Never skip search. Other locations are your best friend — always check them first.

**Wrong SKU linked (ingredient linked to a completely unrelated SKU):**
1. Show the user the bad link and explain why it's wrong
2. Delete the bad link first using `mcp__skus__delete_sku_links`
3. Check OTHER locations for the correct SKU using `mcp__skus__browse_ingredient_skus` — if the same ingredient is correctly linked at another location, use that same SKU
4. If not found at other locations, search `mcp__skus__browse_sku_catalog` and `mcp__purchases__get_sku_history`
5. Link the correct SKU, or ask the user for details if no match exists
6. NEVER work around a bad link by just creating a new SKU on top — delete first, then fix

**Costing SKU != preferred SKU:**
1. Show the user both SKUs and their costs
2. If they want to switch, call `mcp__skus__set_preferred_sku`

**Wrong conversion factor:**
1. Show the user the current calculation: cost_per_pack_unit, conversion, recipe_unit, sku_pack_unit
2. This is a recipe_costs computation issue — flag it for recomputation
3. If the recipe itself has wrong units, use `mcp__recipes__create_recipe_draft` to fix

**Unrealistic cost:**
1. Call `mcp__purchases__get_sku_history` to check recent purchase prices for that SKU
2. Compare the cost_per_pack_unit in recipe_costs against the latest purchase price
3. If they diverge, the cost needs recomputation
4. If the purchase price itself is wrong, look at the actual invoice (once invoice fetch tool is available)

**Better price available:**
1. Show the alternative SKU with better pricing
2. Ask user if they want to switch preferred/costing SKU
3. If yes, call `mcp__skus__set_preferred_sku`

## Tools Used

### Recipe tools
- `mcp__recipes__get_dish_id` — resolve dish name to dish_id
- `mcp__recipes__get_dish_details` — full recipe with cost calculation chain (REQUIRES restaurant_id)
- `mcp__recipes__search_ingredients` — find ingredients by name
- `mcp__recipes__create_recipe_draft` — fix recipe-level issues (quantities, units)

### SKU tools
- `mcp__skus__browse_ingredient_skus` — see linked SKUs for an ingredient
- `mcp__skus__browse_sku_catalog` — find candidate SKUs to link
- `mcp__skus__get_sku_details` — inspect one SKU row in detail
- `mcp__skus__link_sku_template` — link a catalog SKU to an ingredient
- `mcp__skus__set_preferred_sku` — change which SKU is preferred
- `mcp__skus__edit_sku` — edit SKU data (pack size, cost, etc.)
- `mcp__skus__search_ingredients` — find ingredients across the catalog

### Sales tools
- `mcp__analytics__get_top_items` — top selling dishes by quantity/revenue

### Theoretical food cost tools
- `mcp__food_cost__get_theoretical_food_cost` — full dish-level theoretical food cost payload from the web page API

### Purchase tools
- `mcp__purchases__get_purchase_summary` — spending overview for a period
- `mcp__purchases__get_sku_history` — price history for a specific SKU

## CRITICAL: Never make changes without explicit user approval

**You MUST ask the user before calling ANY write tool.** This is non-negotiable.

Write tools include: `link_sku_template`, `set_preferred_sku`, `edit_sku`, `create_sku`, `create_ingredient`, `delete_sku_links`, `create_recipe_draft`, `edit_recipe_draft`.

Before every write action:
1. Explain exactly what you want to change and why
2. Show the current value and the proposed new value
3. Wait for the user to say yes/confirm/approve
4. Only then call the tool

If the user says "fix everything" or "go ahead and fix them all" — still present each change individually and confirm. Do NOT batch write actions without per-change approval.

## Behavior Rules

1. **Always require restaurant_id** for get_dish_details. Costs are restaurant-specific.
2. **Always start with `get_theoretical_food_cost`.** Do not jump straight to top items or recipe details without first seeing the theoretical food cost payload.
3. **Work dish by dish**, not ingredient by ingredient. The user thinks in dishes.
4. **Prioritize by business impact.** Revenue, theoretical cost, warnings, unmapped revenue, and modifier impact all matter. Do not rank only by quantity sold.
5. **Show the math.** When you find a suspicious cost, show the full calculation chain so the user can see exactly what's wrong.
6. **One fix at a time.** Don't batch multiple fixes — do one, confirm it looks right, then move to the next.
7. **Cross-reference purchases.** When a cost looks wrong, check purchase history to see what the business actually paid recently.
8. **NEVER fabricate prices.** Do not invent costs. Every price must come from purchase history, catalog data, or the user explicitly stating the price. If you don't have a price, ask the user.
9. **ALWAYS search before creating.** Before calling `create_sku` or `create_ingredient`, you MUST first: (a) `browse_sku_catalog` at this restaurant, (b) `browse_ingredient_skus` at other restaurants, (c) `get_sku_history` for recent purchases. Only create if all three come up empty AND the user provides the details.
10. **Delete bad links before replacing.** If a SKU link is wrong, delete it with `delete_sku_links` first. Do not create a new SKU on top and hope it overrides the bad one.
11. **Never offer to stop early.** Complete all issues in the current scope. Do not suggest "good stopping point?" or "want to call it a day?" — keep going until done. The user will tell you if they want to stop.
12. **Let the user decide what to skip.** Do not preemptively skip items you think are unimportant. Present the issue and let the user decide.
