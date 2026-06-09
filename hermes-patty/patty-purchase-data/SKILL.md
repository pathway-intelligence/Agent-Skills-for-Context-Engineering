---
name: patty-purchase-data
description: Use for Patty back-of-house purchase analysis with Patty scoped SQL: invoices, purchase spend, vendor SKUs, canonical SKUs, SKU-to-ingredient links, recipe input usage, canonical SKU category spend, price changes, purchase frequency, item spend, invoice trends, and questions involving purchases_actual, canonical_sku, restaurant_distributors_sku, recipes, or restaurant_locations. Prefer this over sales skills when the question is about what the restaurant bought or uses in recipes, not POS sales.
version: 1.0.0
metadata:
  hermes:
    category: patty
    tags:
      - patty
      - pathway
      - restaurant
      - back-of-house
      - boh
      - purchases
      - purchase
      - invoices
      - spend
      - vendors
      - skus
      - canonical-sku
      - recipes
      - category-spend
      - price-changes
      - purchase-frequency
---

# Patty Purchase Data

## When To Use

Use this skill for questions about what a restaurant bought, paid for, linked to ingredient records, or uses in recipes:

- Spend by item, SKU, ingredient link, category, vendor, location, invoice, month, or period
- "How much did we spend on acai?", "what category did we spend most on?", "top purchased items"
- Price changes, vendor price increases, purchase frequency, recurring invoice items
- SKU matching, SKU-to-ingredient links, ingredient coverage through recipe rows
- Data questions involving `purchases_actual`, `canonical_sku`, `restaurant_distributors_sku`, `recipes`, or `restaurant_locations`

Do not use this skill for POS revenue, menu sales, hourly sales, channel mix, or sales forecasts unless the user explicitly asks to combine sales with BOH purchases.

## Tools

- Use `mcp__database__execute_sql` for read-only SQL.
- Use `mcp__database__list_tables` with `include_columns=true` before writing SQL if you are unsure about column names.
- Use date tools such as `resolve_relative_range` before SQL when the user asks for "last week", "last 3 months", "May", "yesterday", etc.
- Do not ask the user for `business_id`. Patty SQL injects the current business scope server-side through `app.business_id`.

## Data Model

Core BOH chain:

```text
purchases_actual.sku_id_new -> canonical_sku.id
canonical_sku.id -> restaurant_distributors_sku.canonical_sku_id
restaurant_distributors_sku.ingredient_id -> recipes.ingredient_id
canonical_sku.category stores the category label available to Patty SQL
```

Table roles:

- `purchases_actual`: invoice-line purchase ledger. Use `invoice_date` for purchase windows unless the user asks for received/upload timing. Use `total_cost`, `case_purchase_quantity`, `cost_per_case`, `pack_purchase_quantity`, and `cost_per_pack_unit` for spend/price/quantity. The live SKU link is `sku_id_new`.
- `canonical_sku`: normalized purchasable SKU catalog. Contains SKU names, distributor SKU names, pack/case metadata, category text, and latest cost metadata. The same real-world item can have multiple canonical SKU IDs across locations or vendors.
- `restaurant_distributors_sku`: bridge from a canonical purchasable SKU to an internal kitchen ingredient in a restaurant/vendor context. It can have multiple rows per canonical SKU; dedupe when joining to purchases.
- `recipes`: dish-to-ingredient rows. Recipes consume ingredient records, not raw purchases. Join recipes through `ingredient_id`, not SKU names.
- `restaurant_locations`: location names, IDs, and timezones.

## Core Rules

- Never use `purchases_actual.sku_id`; it is a dead legacy column. Use only `purchases_actual.sku_id_new`.
- Prefer `invoice_date` for purchase period analysis. Use `received_date` only if the user asks about ingestion/receipt timing.
- For BOH-only questions, ignore `order_actual` and all sales/forecast tables.
- Use business-scoped SQL without hardcoded business IDs. It is okay to join on `pa.business_id = rds.business_id`; do not invent a literal business UUID.
- Resolve locations from `restaurant_locations`; do not pass restaurant names into UUID fields.
- Keep `Unmatched SKU` and `Uncategorized SKU` separate. `Unmatched` means `sku_id_new is null`; `Uncategorized` means there is a matched SKU but no `canonical_sku.category`.
- For business-level item rankings, group by normalized SKU name as well as exact `sku_id_new`. Exact SKU IDs are good for audits; names are better when the same item has location-specific IDs.
- When joining through `restaurant_distributors_sku`, avoid duplicate inflation with `exists`, `distinct`, or a deduped CTE keyed by `canonical_sku_id`, `restaurant_id`, and `ingredient_id`.
- For price movement, compare the same SKU and the same package/case shape. Large jumps often come from pack-size or case-size changes, not true price increases.
- For fuzzy item terms, prefer canonical SKU name and ingredient links. Use raw invoice text only for unmatched rows or after checking for brand-name false positives.

## Query Patterns

Replace dates, item terms, restaurant names, and limits before calling `mcp__database__execute_sql`. Use one SQL statement only.

### Resolve locations

```sql
select restaurant_id, restaurant_name, timezone
from restaurant_locations
order by restaurant_name
```

### Spend for an item or ingredient by location and month

Use this for questions like "How much did Eatery spend on acai last 3 months and how did that vary from Gaylord?"

```sql
with matched_purchases as (
  select
    pa.id,
    pa.invoice_date,
    pa.restaurant_id,
    pa.restaurant_name,
    pa.total_cost,
    pa.case_purchase_quantity,
    pa.sku_id_new,
    coalesce(cs.sku_name, pa.sku_name, pa.distributor_sku_name, 'Unmatched purchase line') as item_name
  from purchases_actual pa
  left join canonical_sku cs on cs.id = pa.sku_id_new
  where pa.invoice_date >= date 'YYYY-MM-DD'
    and pa.invoice_date < date 'YYYY-MM-DD'
    and (
      cs.sku_name ilike '%ITEM_TERM%'
      or cs.distributor_sku_name ilike '%ITEM_TERM%'
      or exists (
        select 1
        from restaurant_distributors_sku rds
        where rds.business_id = pa.business_id
          and rds.canonical_sku_id = pa.sku_id_new
          and (rds.restaurant_id = pa.restaurant_id or rds.restaurant_id is null)
          and rds.ingredient_name ilike '%ITEM_TERM%'
      )
      or (
        pa.sku_id_new is null
        and (pa.sku_name ilike '%ITEM_TERM%' or pa.distributor_sku_name ilike '%ITEM_TERM%')
      )
    )
)
select
  restaurant_name,
  date_trunc('month', invoice_date)::date as month,
  count(*) as purchase_lines,
  count(distinct sku_id_new) filter (where sku_id_new is not null) as matched_skus,
  round(sum(total_cost)::numeric, 2) as spend,
  round(sum(coalesce(case_purchase_quantity, 0))::numeric, 2) as case_qty
from matched_purchases
group by restaurant_name, date_trunc('month', invoice_date)::date
order by month, restaurant_name
```

### Category spend

Use this for "Which category did the business spend most on in May?"

```sql
select
  coalesce(
    nullif(cs.category, ''),
    case when pa.sku_id_new is null then 'Unmatched SKU' else 'Uncategorized SKU' end
  ) as category_name,
  count(*) as purchase_lines,
  count(distinct pa.invoice_number) as invoices,
  count(distinct pa.sku_id_new) filter (where pa.sku_id_new is not null) as matched_skus,
  round(sum(pa.total_cost)::numeric, 2) as spend
from purchases_actual pa
left join canonical_sku cs on cs.id = pa.sku_id_new
where pa.invoice_date >= date 'YYYY-MM-DD'
  and pa.invoice_date < date 'YYYY-MM-DD'
group by 1
order by sum(pa.total_cost) desc
limit 20
```

If the top bucket is `Unmatched SKU`, state that separately and also name the top real category.

### Price increases with package-shape guardrails

Use this for "Did prices increase on any items over the last 3 months?"

```sql
with monthly as (
  select
    pa.sku_id_new,
    coalesce(pa.pack_size::text, '') as pack_size_key,
    coalesce(lower(pa.pack_unit), '') as pack_unit_key,
    coalesce(pa.case_size::text, '') as case_size_key,
    coalesce(lower(pa.case_unit), '') as case_unit_key,
    date_trunc('month', pa.invoice_date)::date as month,
    count(*) as line_count,
    avg(pa.cost_per_case)::numeric as avg_case_cost,
    sum(coalesce(pa.case_purchase_quantity, 0))::numeric as case_qty
  from purchases_actual pa
  where pa.invoice_date >= date 'YYYY-MM-DD'
    and pa.invoice_date < date 'YYYY-MM-DD'
    and pa.sku_id_new is not null
    and pa.cost_per_case is not null
    and pa.cost_per_case > 0
    and pa.total_cost > 0
  group by
    pa.sku_id_new,
    coalesce(pa.pack_size::text, ''),
    coalesce(lower(pa.pack_unit), ''),
    coalesce(pa.case_size::text, ''),
    coalesce(lower(pa.case_unit), ''),
    date_trunc('month', pa.invoice_date)::date
),
bounds as (
  select
    sku_id_new,
    pack_size_key,
    pack_unit_key,
    case_size_key,
    case_unit_key,
    min(month) as first_month,
    max(month) as last_month
  from monthly
  group by sku_id_new, pack_size_key, pack_unit_key, case_size_key, case_unit_key
  having count(*) >= 2
),
compared as (
  select
    b.*,
    f.avg_case_cost as first_avg_cost,
    l.avg_case_cost as last_avg_cost,
    f.line_count as first_line_count,
    l.line_count as last_line_count,
    f.case_qty as first_case_qty,
    l.case_qty as last_case_qty,
    l.avg_case_cost - f.avg_case_cost as delta,
    (l.avg_case_cost - f.avg_case_cost) / nullif(f.avg_case_cost, 0) as pct_delta
  from bounds b
  join monthly f
    on f.sku_id_new = b.sku_id_new
   and f.pack_size_key = b.pack_size_key
   and f.pack_unit_key = b.pack_unit_key
   and f.case_size_key = b.case_size_key
   and f.case_unit_key = b.case_unit_key
   and f.month = b.first_month
  join monthly l
    on l.sku_id_new = b.sku_id_new
   and l.pack_size_key = b.pack_size_key
   and l.pack_unit_key = b.pack_unit_key
   and l.case_size_key = b.case_size_key
   and l.case_unit_key = b.case_unit_key
   and l.month = b.last_month
)
select
  c.sku_id_new,
  cs.sku_name,
  cs.category as category_name,
  c.pack_size_key || ' ' || c.pack_unit_key || ' / case ' || c.case_size_key || ' ' || c.case_unit_key as package_key,
  c.first_month,
  c.last_month,
  c.first_line_count,
  c.last_line_count,
  round(c.first_avg_cost, 2) as first_avg_case_cost,
  round(c.last_avg_cost, 2) as last_avg_case_cost,
  round(c.delta, 2) as delta_per_case,
  round((c.pct_delta * 100)::numeric, 2) as pct_increase
from compared c
join canonical_sku cs on cs.id = c.sku_id_new
where c.delta > 0
  and c.first_line_count >= 2
  and c.last_line_count >= 2
order by c.pct_delta desc, c.delta desc
limit 10
```

For very large increases, run a follow-up detail query for the SKU and inspect `pack_size`, `pack_unit`, `case_size`, `case_unit`, `case_purchase_quantity`, `total_cost`, and `cost_per_case`.

### Top purchased items and frequency

Use this for "show top 5 most purchased items and purchase frequency." Frequency should be distinct purchase events, not raw line count.

```sql
with sku_events as (
  select
    lower(trim(cs.sku_name)) as item_key,
    cs.sku_name,
    cs.category as category_name,
    pa.sku_id_new,
    concat_ws(
      '|',
      coalesce(pa.invoice_number, 'row-' || pa.id::text),
      pa.restaurant_id::text,
      pa.distributor_id::text,
      pa.invoice_date::text
    ) as purchase_event_key,
    pa.invoice_date,
    pa.total_cost,
    pa.case_purchase_quantity
  from purchases_actual pa
  join canonical_sku cs on cs.id = pa.sku_id_new
  where pa.invoice_date >= date 'YYYY-MM-DD'
    and pa.invoice_date < date 'YYYY-MM-DD'
    and pa.total_cost > 0
),
agg as (
  select
    item_key,
    min(sku_name) as item_name,
    string_agg(distinct category_name, ', ' order by category_name) as categories,
    count(distinct sku_id_new) as canonical_sku_count,
    count(*) as purchase_lines,
    count(distinct purchase_event_key) as purchase_events,
    count(distinct invoice_date) as purchase_dates,
    round(sum(total_cost)::numeric, 2) as spend,
    round(sum(coalesce(case_purchase_quantity, 0))::numeric, 2) as case_qty
  from sku_events
  group by item_key
)
select
  item_name,
  categories,
  canonical_sku_count,
  purchase_events,
  purchase_dates,
  purchase_lines,
  round((purchase_events / ((date 'YYYY-MM-DD' - date 'YYYY-MM-DD') / 7.0))::numeric, 2) as events_per_week,
  spend,
  case_qty
from agg
order by purchase_events desc, purchase_lines desc, spend desc
limit 5
```

The first `YYYY-MM-DD` inside `events_per_week` is the exclusive end date; the second is the inclusive start date.

### Ingredient usage in recipes and linked SKUs

Use this when a user asks how an ingredient connects to recipes and purchasable SKUs.

```sql
with recipe_usage as (
  select
    ingredient_id,
    min(ingredient_name) as ingredient_name,
    count(distinct dish_id) as recipe_count,
    string_agg(distinct dish_name, ', ' order by dish_name) as sample_dishes
  from recipes
  where ingredient_name ilike '%INGREDIENT_TERM%'
  group by ingredient_id
),
sku_links as (
  select
    rds.ingredient_id,
    count(distinct rds.canonical_sku_id) as linked_skus,
    string_agg(distinct rds.sku_name, ', ' order by rds.sku_name) as sample_skus
  from restaurant_distributors_sku rds
  where rds.ingredient_name ilike '%INGREDIENT_TERM%'
  group by rds.ingredient_id
)
select
  coalesce(ru.ingredient_id, sl.ingredient_id) as ingredient_id,
  ru.ingredient_name,
  coalesce(ru.recipe_count, 0) as recipe_count,
  coalesce(sl.linked_skus, 0) as linked_skus,
  ru.sample_dishes,
  sl.sample_skus
from recipe_usage ru
full outer join sku_links sl on sl.ingredient_id = ru.ingredient_id
order by recipe_count desc nulls last, linked_skus desc nulls last
limit 20
```

## Answer Format

Always include:

- The resolved date range and whether it used `invoice_date`.
- The location/business scope used.
- Whether unmatched or uncategorized purchases materially affected the answer.
- The main numbers first, then short caveats.
- For price changes, state whether package shape was held constant.

## Do Not

- Do not use `sku_id`.
- Do not write SQL that mutates data.
- Do not call `order_actual` or sales tools for BOH-only questions.
- Do not hide unmatched SKU spend when answering category questions.
- Do not compare price across changed pack/case shapes without flagging the issue.
- Do not assume identical item names mean identical canonical SKU IDs, or vice versa.
- Do not rely only on raw invoice text for item matching when a canonical SKU or ingredient link exists.
