allowed-tools: mcp__recipes__get_dish_id, mcp__recipes__get_dish_details, mcp__reviews__insert_recipe_review
argument-hint: [dish-name]
description: Review a recipe (recipe-level, ingredients, SKUs) using your MCP tools.
---

You are running a recipe review.

Inputs:
- Dish name: "$1"

Protocol (text-only; no JSON):
1) Resolve dish ID
   - Call get_dish_id with dish_name="$1".
   - If 0 results: print "Not found. Please verify the name." and stop.
   - If >1 results: print the candidate list (dish_name — dish_id) and ask the user to pick a dish_id. Stop and wait.
   - If exactly 1 result: capture its dish_id.

2) Fetch full recipe context (text)
   - Call get_dish_details with:
     - dish_id: the chosen dish_id
     - include_alternatives: true
   - The tool returns a full text block (metadata + fully expanded ingredients + SKUs from all restaurants in the business). Use it as the source of truth.

3) Review the recipe — HIGH CONFIDENCE ONLY
   Use your judgment to evaluate the recipe, but ONLY flag issues you are 80%+ confident are actually wrong.
   If something is unusual but could be valid, do NOT flag it. Err on the side of not flagging.

   Evaluate:
   - Recipe-level: yield/servings plausibility
   - Ingredient-level: quantities and units (does this amount make sense for this ingredient and yield?)
   - SKU-level: missing mappings, pack sizes

   Only flag if you're confident it's wrong — not just "unusual" or "worth checking."

4) Report (text only, concise) — ISSUES ONLY
   Only list issues you're highly confident about. Do not list observations or "might be worth checking" items.
   If a section has no high-confidence issues, say "No issues."

   - Recipe: Issues only. Score 1-5 (1 = critical, 5 = no issues).
   - Ingredients: Issues only (include ingredient name). Score 1-5.
   - SKUs: Issues only (include distributor/SKU name). Score 1-5.
   - Summary: pass (all 4-5) | warn (any 2-3) | fail (any 1)

5) Human-in-the-loop confirmation (MANDATORY)
   - Show the FULL report
   - Ask explicitly: "Insert this review into the database? (yes/no)" and WAIT.
   - Only proceed if the user answers yes/confirm.

6) Insert review (text-only fields; integers and text only — no JSON)
   - Call insert_recipe_review with the following arguments:
     - business_id: the current business UUID (from session context)
     - dish_id: the resolved dish UUID from step 1
     - recipe_score: integer 1–5
     - recipe_bullets: text (multi-line; bullets separated by newlines "\n")
     - ingredient_score: integer 1–5
     - ingredient_bullets: text (multi-line; bullets separated by newlines)
     - sku_score: integer 1–5
     - sku_bullets: text (multi-line; bullets separated by newlines)
     - summary: text (final assessment: pass|warn|fail + rationale)
   - On success, echo the tool's text response (e.g., "Saved review id=<uuid> created_at=<ts>").

If ambiguity occurred and the user picked a dish_id:
- Continue from step 2 and complete the review.

Usage examples:
- /review-recipe Avo Lime Crema
