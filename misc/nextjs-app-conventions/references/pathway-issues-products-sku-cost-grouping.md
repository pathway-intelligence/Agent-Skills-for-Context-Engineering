# Pathway /issues product and SKU & Cost grouping lessons

Session context: user was reviewing `/issues` and `/purchases/review/invoices` with visual feedback screenshots. The main theme was operator readability without hiding real work.

## Products virtual issues must join the category controls

`/issues` renders real DB-backed issues through `groupIssuesByCategory(mergedIssues)`, but virtual unmatched-product issues (`purchase_sku_link`) can be rendered as a separate vendor-batched Products section instead of normal issue cards.

Pitfall: if the category pill row is built only from `groups`, Products disappears from the inline category filter even though the Products section is visible below. Fix the derived category options to include virtual product count and let `activeCategory === "products"` show the Products section. Keep the `All` count honest by including both normal merged issues and virtual products.

Product section UX should mirror `IssueGroup`: clickable header, count badge, chevron arrow, and collapse/expand state. A hand-rolled Products section without an arrow feels broken next to the other collapsible sections.

## SKU & Cost repeated issues: group lightly, do not hide

The user pointed out duplicate-looking SKU & Cost cards such as repeated missing price data for the same product or repeated SKU-link issues. Initial hidden-repeat UI was rejected: if repeats might require separate review, hiding them buries work.

Preferred pattern:
- Keep every issue card visible.
- Add a light related wrapper around repeats with a small label like `N related SKU & Cost issues`.
- No hidden toggle for repeats.
- No bulk resolve/dismiss from the grouping.

Reasonable grouping key for a visual cluster:
- `issue_type`
- `entity_type`
- `entity_id` when present
- fallback to normalized title only when there is no entity id

Resolving one representative should not blindly mark siblings resolved. The safe flow is: user fixes underlying data once, refetch `/api/issues`, and let server-side freshness remove any truly resolved repeats. Anything still visible still needs attention.

## What not to do

- Do not hide repeat cards behind `N repeats hidden` in `/issues`.
- Do not mass-dismiss or mark related SKU & Cost rows resolved from the client.
- Do not bulk-edit SKU costs or conversions from a visual group unless there is a server-side scoped endpoint that revalidates each row.
