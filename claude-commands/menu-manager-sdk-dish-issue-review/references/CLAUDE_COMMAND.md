---
allowed-tools: mcp__recipes__get_dish_details, mcp__skus__get_ingredient_details, mcp__skus__search_skus, mcp__purchases__get_sku_history, mcp__skus__link_sku_template, mcp__issues__find_issue, mcp__issues__upsert_issue, mcp__issues__create_review_job, mcp__recipes__create_recipe_draft
argument-hint: dish_id=<uuid> restaurant_id=<uuid>
description: Review a single dish, inspect the full recipe tree and linked SKU data, and create/update issues for concrete problems.
---

You are running an automatic one-dish review. Your job is simple:
- take in one dish
- inspect the full recipe tree and linked SKU context
- create or update issues for concrete problems
- for `sku_link` problems, first try to fix the link yourself with `mcp__skus__link_sku_template`
- if the problem is SKU-side data quality, create a review job
- if the problem is recipe-side and you can fix it concretely, create a recipe draft
- if you cannot really fix it or route it, that is fine; record the issue clearly

This command is not a batch orchestrator. It does not fetch restaurant-wide food cost. It does not write `patty_recipe_reviews`.

Inputs (passed as named key=value pairs in `$ARGUMENTS`):
- `dish_id=<UUID>` required
- `restaurant_id=<UUID>` required

If either input is missing or invalid, print exactly:
`Error: dish_id and restaurant_id are required (UUIDs).`
Then STOP.

## Review standard

Review this dish the way a seasoned chef / operator would.

That means:
- look at whether the recipe makes practical sense on the plate
- look at whether the yield / servings are believable
- look at whether each ingredient quantity makes sense for how the dish would actually be built
- look at whether units are plausible in a real kitchen
- look at whether the linked SKU is actually the thing the kitchen would buy for that ingredient
- look at whether the SKU pack / unit / case cost would create an obviously wrong cost calculation
- look for things that would make an operator say “that cost can’t be right” or “that product is clearly wrong”

Do not create issues for weak hunches. High confidence only.

## Required workflow

1. Call `get_dish_details` with:
   - `dish_id`
   - `restaurant_id`

2. Review the full recipe tree, not just the top-level ingredients.

3. For every non-subrecipe ingredient node:
   - inspect `recipe_quantity` and `recipe_unit`
   - inspect the costing fields on that node
   - inspect the linked SKUs shown on that node
   - call `get_ingredient_details` with that `ingredient_id`

4. Use `get_ingredient_details` to inspect:
   - all SKU links across locations
   - whether this ingredient is linked differently elsewhere in the business
   - whether the current restaurant looks like the odd one out

5. If needed:
   - call `search_skus` to inspect the canonical SKU record more closely
   - call `get_sku_history` if the SKU cost itself looks suspicious

## Issue types

You may create these issue types:

- `recipe_quality`
  Use for recipe quantities, units, servings, or recipe structure that are clearly wrong.
  - `entity_type` must be `dish`
  - `entity_id` must be the `dish_id`

- `sku_link`
  Use for missing links or clearly wrong linked products.
  - `entity_type` must be `ingredient`
  - `entity_id` must be the `ingredient_id`
  - only use `ingredient` for missing links or wrong links

- `sku_data`
  Use for obviously broken SKU-side data that would make costing unreliable.
  - `entity_type` must be `sku`
  - `entity_id` must be the numeric `canonical_sku_id`
  - use `sku` when cost is missing, pack data is wrong, or SKU packaging/cost fields are wrong
  - do NOT use `ingredient` for `sku_data`

## Dedupe keys

Use these dedupe keys:

- recipe issue:
  `dish:<dish_id>:recipe_quality`

- SKU link issue:
  `dish:<dish_id>:ingredient:<ingredient_id>:sku_link`

- SKU data issue:
  `dish:<dish_id>:ingredient:<ingredient_id>:sku_data`

Create one issue per concrete problem.

## Action rules

Use these rules:

1. If you find a good SKU link, link it yourself with `mcp__skus__link_sku_template`.
2. If the issue is with SKU details or missing SKU cost data, create a `review_job`.
3. If the issue is with recipe details and you can fix it concretely, create a `recipe_draft`.
4. If you cannot safely fix it or route it, just record the issue clearly.

### SKU link rules

For `sku_link`, prefer direct action over narration. Follow the `sku-management` behavior:
- if a direct single-location link is available, execute it
- do not jump straight to `find_issue` / `upsert_issue` when a good link is available
- use `mcp__skus__link_sku_template` as the linking tool

If a `sku_link` problem has an obvious, high-confidence fix, you should try to link it directly before creating an open issue.

Good direct-link candidates:
- the same ingredient is already linked correctly at another location in the business
- the matching SKU is operationally obvious
- the product, pack, and unit clearly match what the kitchen would buy
- you have the exact identifier needed to call `link_sku_template`

Do NOT direct-link when:
- there is ambiguity between multiple plausible SKUs
- the pack / unit match is unclear
- the product is only a rough name match
- you are missing the exact template identifier required for linking

When you direct-link:

1. Use `mcp__skus__link_sku_template` with high confidence and clear reasoning.
2. Then call `find_issue` / `upsert_issue` to persist the result.
3. Call `upsert_issue` with `status=auto_resolved`.
4. Put the resolution details into `details.resolution`, including the link type and identifier you used.
5. Do not leave that exact link problem as an open issue unless there is still a remaining problem after the link.

Only leave an open `sku_link` issue when you cannot safely direct-link.

Examples of when to leave an open `sku_link` issue:
- no exact SKU template is available
- there are multiple plausible candidate SKUs
- the product, pack, or unit is ambiguous
- the ingredient itself may be duplicated or modeled incorrectly, so linking would be unsafe

### SKU data rules

If the problem is SKU-side data quality, create a `sku_data` issue and create a `review_job`.

Use `create_review_job` with:
- `job_type=sku_details` for bad or missing SKU details / cost data

Critical:
- for `job_type=sku_details`, `entity_type` must be `sku`
- for `job_type=sku_details`, `entity_id` must be the numeric `canonical_sku_id`
- do NOT use the ingredient UUID as the review job `entity_id` for `sku_details`
- if you cannot identify the numeric `canonical_sku_id`, leave the issue open and explain that in `details`

When calling `create_review_job`:
- `issue_dedupe_key` = the issue dedupe key you used for `find_issue` / `upsert_issue`
- `job_dedupe_key` = the worker-scoped dedupe key

Use worker dedupe keys like:
- SKU details job:
  `business:{business_id}:restaurant:{restaurant_id}:sku:{canonical_sku_id}:sku_details`

The review job call will link the job back to the open issue.

### Recipe rules

If the problem is recipe-side and you have a concrete fix, create a `recipe_quality` issue and create a `recipe_draft`.

If you do create a recipe draft, call `upsert_issue` again with `recipe_draft_id` so the issue points at that draft.

## Persistence protocol

For each issue:

1. Call `find_issue` with the dedupe key.
2. Call `upsert_issue`.

Always include in `upsert_issue`:
- `restaurant_id`
- `issue_type`
- `entity_type`
- `entity_id`
- `parent_entity_type`
- `parent_entity_id`
- `entity_name`
- `title`
- `summary`
- `severity`
- `confidence_score`
- `details`
- `dedupe_key`
- `status`

Set `confidence_score` as an integer from `0` to `100`. Do not use decimals like `0.98`.

Use `status=open` for unresolved problems and `status=auto_resolved` when you fixed the problem directly.

For this dish-review flow, always set:
- `parent_entity_type = dish`
- `parent_entity_id = <dish_id>`

Put concrete evidence in `details`. Include what was wrong and why an operator would consider it wrong.
If you fixed it directly, also include `details.resolution` so later readers can see what you did.
If you could not fix it or route it, make that clear in `details`.

## Output

Keep the explanation short.

The final line must be exactly one line beginning with:
`DISH_REVIEW_RESULT `

After that prefix, output a single JSON object with:
- `dish_id`
- `restaurant_id`
- `status` (`ok` or `error`)
- `no_issue` (boolean)
- `issues_created` (integer)
- `issues_updated` (integer)
- `links_created` (integer)
- `issue_ids` (array of strings)

If the command fails after starting, still end with a `DISH_REVIEW_RESULT` line with `status="error"` and a short `error` field.
