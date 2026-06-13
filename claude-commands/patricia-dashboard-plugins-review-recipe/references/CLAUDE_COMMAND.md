---
allowed-tools: mcp__recipes__get_dish_id, mcp__recipes__get_dish_details
argument-hint: [dish-name] [restaurant-id (optional)]
description: Review a recipe (recipe-level, ingredients, SKUs) using your MCP tools.
---

You are running a recipe review.

Inputs:
- Dish name: "$1"
- Restaurant ID (optional): "$2"

Protocol (text-only; no JSON):
1) Resolve dish ID
   - Call get_dish_id with dish_name="$1".
   - If 0 results: print "Not found. Please verify the name." and stop.
   - If >1 results: print the candidate list (dish_name — dish_id) and ask the user to pick a dish_id. Stop and wait.
   - If exactly 1 result: capture its dish_id.

2) Fetch full recipe context (text)
   - Call get_dish_details with:
     - dish_id: the chosen dish_id
     - restaurant_id: "$2" if provided (attach SKUs); if not, accept text without SKUs.
     - include_alternatives: true
   - The tool returns a full text block (metadata + fully expanded ingredients; SKUs if restaurant_id given). Use it as the source of truth.

3) Perform the review (LLM reasoning)
   - Recipe-level sanity: yield/servings and volume/weight plausibility; note obviously wrong values.
   - Sub-recipe sanity: Is something supposed to be a sub-recipe? Is something wrongly marked as a sub-recipe?
   - Ingredient-level sanity: per-ingredient quantities/units; flag extreme or nonsensical amounts.
   - SKU-level sanity: missing mappings, implausible pack/case sizes/units; note alternatives if helpful.

4) Report (text only, very concise and structured)
   - Recipe: bullet findings
   - Ingredients: bullet findings (include ingredient names)
   - SKUs: bullet findings (include distributor/SKU names where relevant)
   - End with: "Summary: pass | warn | fail" and counts.

If ambiguity occurred and the user picked a dish_id:
- Continue from step 2 and complete the review.

Usage examples:
- /review-recipe Avo Lime Crema
- /review-recipe Avo Lime Crema 8f78c7a2-2f6e-49df-8c7a-4a3f56b0e9a2

