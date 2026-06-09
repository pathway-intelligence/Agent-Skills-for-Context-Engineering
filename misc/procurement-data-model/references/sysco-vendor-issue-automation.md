# Sysco Vendor Issue Automation Notes

Use this when triaging or automating procurement/vendor issues that mention Sysco, vendor SKUs, missing prices, preferred SKU links, or unit/cost problems.

## Durable findings

- Sysco Shop public/guest access is not enough for price extraction. Guest mode can open `https://shop.sysco.com/app/discover`, but product search redirects back to login. Any automation that needs current Sysco price, pack size, or catalog item detail must use an authenticated Sysco Browserbase/browser session.
- Do not treat `cost_per_case_latest > 0` as proof that a Sysco `sku_data` issue is resolved. Price discrepancy, negative cost, impossible cost, or cross-location contradiction issues require validation against authenticated vendor price or trusted purchase history before auto-resolving.
- A large class of Sysco-related issues can be resolved without Browserbase: stale issues and preferred-link issues in `restaurant_distributors_sku`.

## Recommended classifier lanes

1. `db_only_candidate`
   - `sku_link`: issue says no preferred SKU, `restaurant_distributors_sku` already has exactly one safe Sysco link for that ingredient/location, and no preferred link exists.
     - Candidate action: set that link `is_preferred=true`, append resolution details, mark issue `auto_resolved`.
   - `sku_link`: a preferred link already exists now.
     - Candidate action: mark issue `auto_resolved` as stale.
   - `sku_data`: issue complained about missing cost, and the SKU now has positive latest cost data, with no discrepancy/negative/impossible-cost language.
     - Candidate action: mark stale/auto-resolved.

2. `browserbase_required`
   - `sku_data`: canonical SKU distributor is Sysco / SYSCO NASHVILLE LLC and cost fields are missing or insufficient.
   - Candidate action: authenticated Browserbase session -> search `original_sku_id_from_distributor` first, then `sku_name` -> extract current case price, pack size, packs per case, product/item ID -> update `canonical_sku` -> mark issue `auto_resolved` with evidence.

3. `browserbase_or_purchase_history_required`
   - Issues mentioning price discrepancy, negative cost, impossible cost, or contradictory cross-location prices.
   - Candidate action: validate via authenticated Sysco or trusted purchase history before changing costs/resolving.

4. `needs_human_or_matching`
   - No existing Sysco link for ingredient/location.
   - Candidate action: find/create link, but do not silently pick a product without stronger evidence.

5. `needs_approval_db_write`
   - Issue text proposes creating/linking a SKU from parsed price/count/product text.
   - Candidate action: prepare patch/write plan; approval-gate the DB write.

## Guardrails

- Never auto-pick among multiple Sysco alternatives with materially different names, pack sizes, or costs.
- Prefer a sibling-location preferred SKU only when the issue summary explicitly names it or the product identity is clearly identical.
- Keep dry-run as the default. Add an explicit apply mode for DB writes.
- For Browserbase extraction, store evidence: session ID/live debug URL if available, screenshot path, searched term, extracted product ID, price, pack fields, and timestamp.

## Probe pattern from session

A useful dry-run probe was created in the repo during the session at:

`scripts/probe_sysco_vendor_issue_automation.py`

It classified open Sysco-related issues into the lanes above and printed JSON with counts and top candidates. If adapting this pattern later, keep it read-only by default and only add `--apply-db-only` for the safest DB-only lane after reviewing candidates.