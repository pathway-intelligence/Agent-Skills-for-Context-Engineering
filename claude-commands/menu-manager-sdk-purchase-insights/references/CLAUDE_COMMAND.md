allowed-tools: mcp__purchases__get_purchase_summary, mcp__purchases__get_sku_history, mcp__supabase__execute_sql
argument-hint: [restaurant_id]
description: Generate 3 actionable purchase insights grounded in sales and recipe data.
---

# Goal
Produce exactly 3 concise, actionable insights about a restaurant's purchasing patterns.
Insights must be grounded in actual consumption (sales × recipes) vs what was purchased.

# Inputs
- restaurant_id: Required. The restaurant location to analyze.
- Business: use the session business_id.
- Timeframe: Last 4 weeks.

# Process

## Step 1: Get Purchase Data
Call get_purchase_summary for last 4 weeks to get:
- Total spend
- Top SKUs by spend (with sku_name)
- Spend by distributor

## Step 2: Get Sales + Recipe Data
Query order_actual + recipes to understand theoretical consumption:

```sql
-- Get sales volume by menu item (last 4 weeks)
SELECT
  menu_item,
  SUM(qty) as units_sold,
  SUM(net_price) as revenue
FROM order_actual
WHERE business_id = '{{business_id}}'
  AND restaurant_id = '{{restaurant_id}}'
  AND sent_date >= now() - interval '28 days'
  AND COALESCE(lower(void_flag), 'false') = 'false'
GROUP BY menu_item
ORDER BY units_sold DESC;
```

```sql
-- Get recipe ingredients for top-selling items
SELECT
  r.dish_name,
  r.ingredient_name,
  r.ingredient_quantity,
  r.ingredient_unit,
  r.ingredient_total_cost,
  r.servings
FROM recipes r
JOIN item_matches im ON r.dish_id = im.recipe_dish_id AND r.business_id = im.business_id
WHERE r.business_id = '{{business_id}}'
  AND im.toast_item IN ({{top_menu_items}})
ORDER BY r.dish_name, r.ingredient_total_cost DESC;
```

## Step 3: Connect Purchases to Consumption
For key ingredients (chicken, beef, produce, etc.):
- Theoretical consumption = units_sold × ingredient_quantity_per_serving
- Actual purchased = from purchases_actual
- Variance = (actual - theoretical) / theoretical

Note: Recipe data is ~80-90% accurate. Only flag variances >20% as significant.

## Step 4: Dig Deeper
For top SKUs or anomalies, use get_sku_history to check:
- Price trends (increasing? stable?)
- Volume trends (ordering more? less?)

## Step 5: Generate 3 Insights
Pick the 3 most actionable from these categories:

**Consumption Variance**
- "Purchasing 40% more chicken than recipes suggest - check waste or portions"
- "Purchased $2,000 of X but no matching recipe usage - verify need"

**Price Movement**
- "Chicken Broth up 12% since last month - $X extra spend"
- "Salmon prices dropped 8% - good time to stock up"

**Spend Efficiency**
- "Top 5 SKUs account for 60% of spend - focus negotiation here"
- "Distributor A is 15% cheaper than B for same items"

**Trend Alerts**
- "Beef spend doubled but beef dish sales flat - investigate"
- "Produce purchases down 30% but salad sales up - shortage risk"

# Output Format
Return exactly 3 insights as JSON:

```json
{
  "insights": [
    {
      "title": "Short headline (5-8 words)",
      "description": "One sentence with specific numbers and action",
      "type": "variance | price | efficiency | trend",
      "severity": "info | warning | critical"
    }
  ]
}
```

# Severity
- **critical**: >30% consumption variance, >10% price hike on top SKU
- **warning**: 20-30% variance, 5-10% price change, concerning trend
- **info**: Positive trends, efficiency opportunities, stable metrics

# Rules
- Always ground insights in data (specific $, %, quantities)
- Connect purchases to actual consumption where possible
- Only flag variances >20% given recipe accuracy limitations
- Keep titles under 8 words, descriptions to one sentence
- If data is insufficient for an insight category, skip it and find another
