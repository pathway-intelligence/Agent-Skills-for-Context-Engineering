# /api/issues unit-conversion freshness: SKU ids are not ingredient UUIDs

Session pattern: `/issues` returned 500 with Postgres `22P02 invalid input syntax for type uuid: "56503"` for Green Collective. E+ROSE had the same risky shape.

## Root cause
`GET /api/issues` performs read-time freshness filtering before pagination. The original unit-conversion freshness check assumed every `issue_type: "unit_conversion"` row targeted an ingredient conversion:

```js
const ingredientId = issue?.details?.ingredient_id || issue.entity_id
supabase
  .from("ingredient_unit_conversions")
  .eq("ingredient_id", ingredientId)
```

But production also has SKU-targeted unit-conversion issues:

```txt
issue_type = unit_conversion
entity_type = sku
entity_id = "56503"              // numeric canonical_sku.id, stored as string
details.canonical_sku_id = 56503
details.problem = missing_conversion:pints->lb
```

Sending `"56503"` to `ingredient_unit_conversions.ingredient_id` (UUID) produces `22P02` and 500s the whole `/api/issues` endpoint.

## Correct fix
Do not add a try/catch or skip the row. Classify the conversion target and query the correct table:

- ingredient UUID target → `ingredient_unit_conversions.ingredient_id`
- numeric canonical SKU target → `sku_unit_conversions.canonical_sku_id`

Normalize units consistently with the write path:

- ingredient units: trim/lowercase/remove non-alphanumeric
- SKU units: trim/lowercase

If the matching conversion exists, add the issue id to `unitConversionResolved`; otherwise keep it visible. Bias to “still open” when the target is ambiguous.

## Regression tests to add
Use the existing node Vitest API-route harness (`tests/helpers/mock-supabase.js`, `makeRequest`, `makeAuthHeaders`). Add cases for `GET /api/issues`:

1. SKU-targeted unit-conversion issue with numeric `entity_id` and no matching `sku_unit_conversions` row returns 200 and remains visible.
2. Same issue with matching `sku_unit_conversions` row returns 200 and is hidden from the list.

These tests pin the route boundary where the Postgres UUID crash happened; pure `isIssueResolved` tests alone are not enough because the crash occurs while building freshness context.

## Production probe shape
When investigating whether another business can hit this class, query for open unit-conversion issues with non-UUID entity ids:

```sql
select rb.business_name, i.business_id, count(*)
from issues i
left join restaurant_businesses rb on rb.business_id = i.business_id
where i.status = 'open'
  and i.issue_type = 'unit_conversion'
  and i.entity_id is not null
  and i.entity_id !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
group by rb.business_name, i.business_id
order by count(*) desc, rb.business_name;
```

If rows appear, the fix must be class-level, not tenant-specific.
