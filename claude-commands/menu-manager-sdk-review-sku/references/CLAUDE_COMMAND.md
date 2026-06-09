---
allowed-tools: mcp__recipes__get_dish_id, mcp__recipes__get_dish_details, mcp__skus__search_business_skus
argument-hint: [dish-name|dish-id] [restaurant-id]
description: Suggest SKUs for unmapped ingredients in a recipe (no auto-linking).
---

# Goal
For the given dish, suggest SKUs for all non-subrecipe ingredients that are not currently mapped. Do NOT make changes; only propose.

# Inputs
- Dish: "$1" (dish-id or name)
- Restaurant ID: "$2" (UUID; required for SKU scope)

# Protocol (text-only)
1) Resolve dish_id
   - If "$1" looks like a UUID, use it directly.
   - Otherwise, call get_dish_id with dish_name="$1".
   - If 0 results: print "Not found. Please verify the name." and STOP.
   - If >1 results: print candidates and STOP (ask user to pick a dish_id).

2) Fetch recipe details (with SKUs)
   - Call get_dish_details with dish_id=<resolved>, restaurant_id="$2", include_alternatives=true, format="json".
   - Identify all ingredients where is_sub_recipe=false and no primary SKU is present.

3) For each unmapped ingredient
   - Build a search query from ingredient_name (optionally include primary/secondary variety if present).
   - Call search_business_skus with query=<name>, restaurant_id="$2", limit=5.
   - Capture the top 2–3 candidate lines (distributor, sku_name, pack info, sku_id/template).

4) Output
   - Text-only grouped report:
     - Header: Dish name + dish_id
     - For each unmapped ingredient: list up to 3 candidate SKUs.
     - Do not perform linking; end with a brief note like "Review candidates above; accept/reject in the UI to link."

# Notes
- Scope is per-business automatically via the tool; passing restaurant_id narrows further.
- Keep the output concise, readable, and deterministic (no JSON).

