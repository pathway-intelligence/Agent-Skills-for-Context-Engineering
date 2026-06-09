# Supabase Query Patterns for Report Gen

## Environment Setup

Credentials are in `~/Desktop/pathway/pathway-web/my-app/.env.local`. Values are wrapped in
double-quotes — always strip them:

```python
env = {}
with open(".env.local") as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            env[k] = v.strip('"').strip("'")

url = env["NEXT_PUBLIC_SUPABASE_URL"]
key = env["SUPABASE_SERVICE_KEY"]
```

## Lookup: restaurant locations by name

```
GET /rest/v1/restaurant_locations
  ?restaurant_name=ilike.*<name>*
  &select=restaurant_id,restaurant_name,business_id,timezone
  &active_status=eq.true
```

Returns list of all matching active locations with their `restaurant_id` and `business_id`.

## Daily revenue by location: v_sales_daily_location

**Column name for date: `date` (NOT `business_date`)**

```
GET /rest/v1/v_sales_daily_location
  ?restaurant_id=eq.<rid>
  &date=eq.2026-05-31
```

Returns: `business_id`, `restaurant_id`, `date`, `total_revenue`, `total_qty`

⚠️ Filter by `restaurant_id`, NOT `business_id` — business_id-scoped queries time out.
Loop per location and aggregate in Python.

## Daily revenue by item: v_sales_daily_item

```
GET /rest/v1/v_sales_daily_item
  ?restaurant_id=eq.<rid>
  &date=eq.2026-05-31
  &menu_item=neq.
```

Returns: `business_id`, `restaurant_id`, `date`, `menu_item`, `total_revenue`, `total_qty`

Filter `menu_item=neq.` to skip blank item rows.

## Python loop pattern for multi-location aggregation

```python
import json, urllib.request, ssl, time
from collections import defaultdict

ctx = ssl.create_default_context()
headers = {"apikey": key, "Authorization": f"Bearer {key}"}

results = []
for rid, name in location_list:
    req = urllib.request.Request(
        f"{url}/rest/v1/v_sales_daily_location?restaurant_id=eq.{rid}&date=eq.{date}",
        headers=headers
    )
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        data = json.loads(r.read())
        results.append({"name": name, "revenue": data[0]["total_revenue"] if data else 0})
    time.sleep(0.3)  # avoid rate limiting
```

## Known timeouts

- `order_actual` direct queries with full business scope → always time out
- `v_sales_daily_location?business_id=eq.<id>` → times out even for moderate networks
- Per-restaurant_id view queries → fast (<5s each)
