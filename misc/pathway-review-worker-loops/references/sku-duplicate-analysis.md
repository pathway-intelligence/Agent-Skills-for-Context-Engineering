# SKU duplicate taxonomy — staging recon findings (June 2026)

Recon run against staging canonical_sku (20,133 rows, 19,529 active) for the
sku-validation-loop grill. Numbers will drift but the taxonomy and traps are durable.

## Duplicate classes found (active SKUs)

Normalization used: lowercase, strip non-alphanumerics to spaces, collapse whitespace.

A. STRICT: same restaurant + same distributor + same normalized name
   → 619 groups / 1,454 rows. Only 81 groups also had identical pack config —
   most "name dupes" disagree on pack data, so one row is usually also WRONG, not
   just redundant.

B. Same restaurant + distributor + same `original_sku_id_from_distributor`,
   names differ → 568 groups / 1,451 rows. Largely disjoint from A. Example:
   vendor sku# 50033665 = "Capt Morgan Spiced 70" AND
   "Captain Morgan Spiced Rum 1/12 1 ltr Bottle 70PF". Strongest ground-truth
   signal: the vendor's own item number.

C. FUZZY near-dupes: SequenceMatcher ratio >= 0.93 on normalized names, same
   rest+dist, names not equal → 773 pairs. Typical variants: "P&D" vs "PD",
   "1.2Mil" vs "1.2ml", trailing punctuation, "BLUEFIN" vs "BLUEFINA" typos.

D. Same name, DIFFERENT distributor, same restaurant → ~400 extra groups
   (e.g. "BEER BOTTLED - BUD LIGHT" from two beverage houses). Usually
   legitimate dual-sourcing — likely OUT of scope as "duplicates".

E. FALSE-POSITIVE TRAP: identical name, genuinely different products —
   "TEQUILA - LUNAZUL BLANCO" as 750ml / 1L / 1.75L rows at one restaurant.
   Conflicting pack config under one name = two products, never auto-merge.
   Beware: fuzzy matching also pairs size-siblings like
   "Cambro CamSquares 4 Qt" vs "... 8 Qt" at 0.99 ratio — a numeric-token
   difference (4 vs 8, 750 vs 1750) should veto or down-weight a match.

## Entanglement (40-group sample of class A)

- Purchases on BOTH rows: 5 groups; one side only: 14; neither: 21.
- 40/40 groups had at least one row with an ingredient link
  (restaurant_distributors_sku), never both rows linked.
- 16/40 groups had inventory_snapshots rows.
- Implication: dedupe = pick survivor + re-point purchases_actual.sku_id,
  restaurant_distributors_sku.canonical_sku_id, inventory_snapshots.canonical_sku_id,
  then deactivate (is_active=false), not delete.

## Recon recipe (re-runnable)

```bash
set -a; source <worktree>/menu-manager-sdk/.env.stagingread; set +a
# Paginated full dump (PostgREST Range header), then offline analysis:
python3 - <<'EOF'
import json, os, urllib.request
url, key = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
rows, start = [], 0
sel = "id,business_id,restaurant_id,distributor_id,sku_name,distributor_sku_name,original_sku_id_from_distributor,packs_per_case,pack_size,pack_unit,is_active,updated_at,cost_per_case_latest"
while True:
    req = urllib.request.Request(f"{url}/rest/v1/canonical_sku?select={sel}&order=id",
        headers={"apikey": key, "Authorization": f"Bearer {key}", "Range": f"{start}-{start+999}"})
    batch = json.load(urllib.request.urlopen(req))
    rows += batch
    if len(batch) < 1000: break
    start += 1000
json.dump(rows, open("/tmp/all_skus.json","w")); print(len(rows))
EOF
```

Then group with `(restaurant_id, distributor_id, normalized_name)` /
`(restaurant_id, distributor_id, original_sku_id_from_distributor)` and fuzzy-pair
within buckets (difflib SequenceMatcher, skip pairs with len diff > 10 for speed;
buckets > ~600 rows need blocking or rapidfuzz).

Data oddities seen: 1 row with null business/restaurant, 4 null distributor_id,
13 empty sku_name, rows with pack 0/lb/0.
