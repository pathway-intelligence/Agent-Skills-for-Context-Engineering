# Pathway /issues product and SKU & Cost grouping notes

Session learning from `/issues` QA:

## Products are a second data source, not normal `groups`

The visible Products section in `/issues` comes from virtual `purchase_sku_link` issues via `usePurchaseIssues()`, then vendor-grouped in `productVendorGroups`. Those virtual product issues are intentionally kept separate from `mergedIssues` / `groupIssuesByCategory()` so they can render as vendor-batched resolution groups.

Pitfall: category pills built only from `groups` will omit Products even when the Products section is visible. Fix the pill model to include a synthetic Products category option whose count includes `productPurchaseIssues` plus any real product group rows. `All` should count both `mergedIssues` and virtual products. Clicking Products should show the Products section and hide unrelated groups.

The Products section is hand-rolled, not an `IssueGroup`, so it also needs its own open/closed state and header arrow if users expect it to collapse like the other categories.

## SKU & Cost duplicate spam: visual dedupe first

SKU & Cost can contain repeated-looking persisted issues such as:
- same `sku_data` missing-cost card for the same SKU/entity at different ages
- same `sku_link` card for the same ingredient/title
- same conversion problem repeated across stale/recreated rows

Do not jump to bulk resolving or bulk editing costs. Safe first move is visual dedupe only:
- In rows view, group repeated SKU & Cost cards by `issue_type`, `entity_type`, and `entity_id` when present; fall back to normalized title when no entity id exists.
- Render one representative card and a small `N repeats hidden` expander underneath.
- Keep the category/header count honest: count all underlying issues, even if repeats are hidden.
- Expanding should reveal the original cards unchanged so normal open/action/dismiss behavior is preserved.

Avoid applying this blindly to grid view unless the design has a specific cluster card; nested repeat expanders are cleaner in rows view.

## What not to batch

- Do not bulk-edit `sku_data` cost/pack fields. Different SKUs can need different values; one wrong cost is expensive garbage.
- Do not globally apply unit conversions unless the target entity and from/to pair are identical and the server revalidates scope.
- SKU-link true batching can be considered later for duplicate same-ingredient/same-restaurant cases, but the first pass should only reduce visual noise.
