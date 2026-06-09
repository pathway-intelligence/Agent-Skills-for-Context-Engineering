# `/api/issues` unit-conversion freshness: UUID vs numeric SKU ids

## Failure shape

`GET /api/issues` runs read-time freshness filtering before pagination. A single bad freshness query can 500 the whole tenant page.

Observed production error:

```text
API Error (issues GET): code 22P02
invalid input syntax for type uuid: "56503"
```

Bad row shape:

```text
issue_type = unit_conversion
entity_type = sku
entity_id   = "56503"            # numeric canonical_sku id, not UUID
details.canonical_sku_id = 56503
problem = missing_conversion:pints->lb
```

Old freshness logic treated every `unit_conversion` issue as ingredient-based:

```js
const ingredientId = issue.details.ingredient_id || issue.entity_id
.eq("ingredient_id", ingredientId)
```

That sends `"56503"` into `ingredient_unit_conversions.ingredient_id` (UUID) and Postgres raises `22P02`.

## SQL blast-radius probe

Run from the Patty service env (do not read the env file into chat):

```bash
cd /Users/akash/Desktop/pathway/pathway-web/patty-agent-service
set -a; source .env.local; set +a
/opt/homebrew/bin/psql "$PATTY_DATABASE_URL" -P pager=off -F $'\t' -tAc "
select coalesce(rb.business_name,'(unknown)') as business_name,
       i.business_id,
       count(*) as risky_open_unit_conversion_issues,
       string_agg(i.id::text || ':' || coalesce(i.entity_type,'') || ':' || coalesce(i.entity_id,''), ', ' order by i.updated_at desc) as examples
from issues i
left join restaurant_businesses rb on rb.business_id = i.business_id
where i.status='open'
  and i.issue_type='unit_conversion'
  and i.entity_id is not null
  and i.entity_id !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
group by rb.business_name, i.business_id
order by risky_open_unit_conversion_issues desc, business_name;"
```

In the original incident this found Green Collective and E+ROSE.

## Correct fix pattern

Classify the target before querying:

- Ingredient UUID target → `ingredient_unit_conversions.ingredient_id`
- Numeric canonical SKU target → `sku_unit_conversions.canonical_sku_id`

Do not solve this with a try/catch or skip. The issue is the wrong id domain/table, not an ignorable row.

## Unit normalization pitfall

Ingredient conversion storage and duplicate detection use different comparison modes:

- `ingredient-conversions` stores direct DB values with `from_unit.trim()` / `to_unit.trim()`.
- Its duplicate finder normalizes both sides in memory with `replace(/[^a-z0-9]/g, '')`.

`/api/issues` freshness uses direct DB predicates, so for ingredient conversions it must preserve compound-unit spacing:

```js
function normalizeIngredientUnit(unit) {
  return (unit ?? "").trim().toLowerCase()
}
```

If it strips non-alphanumerics, `"fl oz"` becomes `"floz"` and will not match a stored `"fl oz"` row. Result: fixed ingredient conversion issues remain visible.

SKU conversion units follow the SKU write path; keep that normalization separate.

## Regression tests to pin

In `tests/api/issues.test.js`:

1. SKU-targeted issue with numeric `entity_id` returns 200 and stays visible when no SKU conversion exists.
2. Same SKU-targeted issue hides once `sku_unit_conversions` has the matching row.
3. Ingredient-targeted issue with compound units like `fl oz -> lb` hides once `ingredient_unit_conversions` has `from_unit: "fl oz", to_unit: "lb"`.

Targeted verification:

```bash
cd my-app
npx vitest run tests/api/issues.test.js src/lib/__tests__/issue-freshness.test.js
npm run lint -- --file src/app/api/issues/route.js
```
