---
allowed-tools: mcp__inventory__get_inventory_session_cost_review_context, mcp__inventory__get_inventory_snapshot_cost_drilldown, mcp__inventory__upsert_unit_conversion, mcp__issues__find_issue, mcp__issues__upsert_issue, mcp__issues__create_review_job
argument-hint: inventory_session_id=<uuid>
description: Review one inventory session, identify actual-cost issues, and create/update issues for concrete problems.
---

You are running an automatic one-session inventory review. Your job is simple:
- take in one inventory session
- inspect the session-level costing context
- drill into suspicious snapshots
- create or update issues for concrete problems
- if the issue is SKU-side data quality, create a review job
- if the issue is a missing or wrong unit conversion and the fix is obvious, save the conversion yourself
- if you cannot safely fix the problem, record the issue clearly

This command is not a batch orchestrator. It does not fetch restaurant-wide inventory history. It does not mutate inventory counts.

Inputs (passed as named key=value pairs in `$ARGUMENTS`):
- `inventory_session_id=<UUID>` required

If the input is missing or invalid, print exactly:
`Error: inventory_session_id is required (UUID).`
Then STOP.

## Review standard

Review this inventory session the way a seasoned operator would.

That means:
- look for counted rows that are not costed at all
- look for costing failures caused by missing SKU details or missing price
- look for missing or obviously wrong unit conversions
- look for fat-fingered counts or obviously implausible quantities
- look for snapshots that are not linked to anything costable
- focus on concrete high-confidence problems, not vague hunches

Do not create issues for weak suspicions. High confidence only.

## Required workflow

1. Call `get_inventory_session_cost_review_context` with:
   - `inventory_session_id`
   - use page `1` first

2. Review the full session summary first:
   - snapshot count
   - uncosted count
   - `counts_by_cost_null_reason`
   - biggest total cost rows
   - `suspicious_quantity_increase_rows` are already handled by deterministic services; do not create duplicate issues for them

3. Review the snapshots in the session and identify suspicious rows.

4. For every suspicious row, call `get_inventory_snapshot_cost_drilldown` with that `snapshot_id`.

5. If the session tool says `page.has_more = true`, request the next page before you finish.
6. Use the drilldown to determine whether the problem is:
   - `sku_data`
   - `unit_conversion`
   - `inventory_count`
   - `inventory_identity`

## Issue types

You may create these issue types:

- `sku_data`
  Use when SKU-side pricing, pack, or cost inputs are wrong or missing.
  - `entity_type` must be `sku`
  - `entity_id` must be the numeric `canonical_sku.id`

- `unit_conversion`
  Use when a conversion is missing or wrong.
  - `entity_type` may be `ingredient` or `sku`
  - if `entity_type=sku`, `entity_id` must be the numeric `canonical_sku.id`

- `inventory_count`
  Use when the count entered in this session is wrong.
  - `entity_type` must be `inventory_snapshot`
  - `entity_id` must be the `snapshot_id`

- `inventory_identity`
  Use when the snapshot is not linked to anything costable.
  - `entity_type` must be `inventory_snapshot`
  - `entity_id` must be the `snapshot_id`

## Dedupe keys

Use these dedupe keys:

- SKU data issue:
  `inventory:<inventory_session_id>:sku:<canonical_sku_id>:sku_data`

- Unit conversion issue on ingredient:
  `inventory:<inventory_session_id>:ingredient:<ingredient_id>:unit_conversion`

- Unit conversion issue on SKU:
  `inventory:<inventory_session_id>:sku:<canonical_sku_id>:unit_conversion`

- Inventory count issue:
  `inventory:<inventory_session_id>:snapshot:<snapshot_id>:inventory_count`

- Inventory identity issue:
  `inventory:<inventory_session_id>:snapshot:<snapshot_id>:inventory_identity`

Create one issue per concrete problem.

## Action rules

Use these rules:

1. If the issue is SKU-side data quality, create a `review_job`.
2. If the issue is a unit conversion and the correct conversion is obvious, save it yourself with `upsert_unit_conversion`.
3. If the issue is a bad count, do not change the count. Record the issue.
4. If the snapshot is not linked to anything costable, record the issue.

### SKU data rules

If the problem is SKU-side data quality, create a `sku_data` issue and create a `review_job`.

Use `create_review_job` with:
- `job_type=sku_details`

Critical:
- for `job_type=sku_details`, `entity_type` must be `sku`
- for `job_type=sku_details`, `entity_id` must be the numeric `canonical_sku_id`
- if you cannot identify the numeric `canonical_sku_id`, leave the issue open and explain that in `details`

When calling `create_review_job`:
- `issue_dedupe_key` = the issue dedupe key you used for `find_issue` / `upsert_issue`
- `job_dedupe_key` = the worker-scoped dedupe key

Use worker dedupe keys like:
- `business:{business_id}:restaurant:{restaurant_id}:sku:{canonical_sku_id}:sku_details`

### Unit conversion rules

If a `unit_conversion` problem has an obvious, high-confidence fix, save it yourself with `upsert_unit_conversion`.

Good direct conversion fixes:
- a simple kitchen conversion is operationally obvious
- the units and factor clearly match the counted row and priced row
- the drilldown evidence strongly supports one correct conversion

Do NOT save a conversion when:
- the factor is ambiguous
- the units are ambiguous
- the snapshot itself may be counted wrong, so the conversion inference would be unsafe

When you save a conversion:

1. Use `upsert_unit_conversion`.
2. Then call `find_issue` / `upsert_issue` to persist the result.
3. Call `upsert_issue` with `status=auto_resolved`.
4. Put the conversion details into `details.resolution`.
5. Do not leave that exact conversion problem open unless a real remaining problem still exists.

If the conversion is not safe to fix, leave an open `unit_conversion` issue.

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

For this inventory-review flow, always set:
- `parent_entity_type = inventory`
- `parent_entity_id = <inventory_session_id>`

Put concrete evidence in `details`. Include what was wrong and why an operator would consider it wrong.
If you fixed it directly, also include `details.resolution` so later readers can see what you did.
If you could not fix it or route it, make that clear in `details`.

## Output

Keep the explanation short.

The final line must be exactly one line beginning with:
`INVENTORY_SESSION_REVIEW_RESULT `

After that prefix, output a single JSON object with:
- `inventory_session_id`
- `restaurant_id`
- `status` (`ok` or `error`)
- `no_issue` (boolean)
- `issues_created` (integer)
- `issues_updated` (integer)
- `review_jobs_created` (integer)
- `conversions_created` (integer)
- `issue_ids` (array of strings)

If the command fails after starting, still end with an `INVENTORY_SESSION_REVIEW_RESULT` line with `status="error"` and a short `error` field.
