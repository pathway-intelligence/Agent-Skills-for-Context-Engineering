---
name: Sales Data Model
description: This skill should be used when the user mentions "order", "orders", "order_actual", "sales", "revenue", "transactions", "Toast", "Square", "Otter", "POS", "menu item", "menu items", "item_matches", "item match", "dishes", "dish", "forecast", "forecasts", "weekly_forecasts", "raw_forecasts", or any database work involving sales, orders, or forecasting tables.
version: 1.0.0
---

# Sales Data Model

## Mental Model

### Sales Data Flow

```
POS Systems (Toast, Square, Otter)
    ↓ (cron jobs, daily)
order_actual (raw sales transactions)
    ↓
item_matches (LINKING TABLE: POS menu item → recipe)
    ↓
recipes / dishes (for food cost calculations)
```

Sales data comes from multiple POS systems (Toast, Square, Otter) via cron jobs that run daily. The data lands in `order_actual`.

To calculate food costs, POS menu items must be linked to internal recipes. This is done via `item_matches` - a **critical linking table**.

### Forecast Flow

```
order_actual (historical sales)
    ↓ (ML pipeline)
raw_forecasts (ML model output)
    ↓ (cleanup/processing)
weekly_forecasts (cleaned version for consumption)
```

Sales history feeds into the ML forecasting pipeline. `raw_forecasts` is the direct model output. `weekly_forecasts` is the cleaned/processed version.

---

## Table Purposes

| Table | Purpose |
|-------|---------|
| `order_actual` | Raw sales transactions from POS systems (Toast, Square, Otter) |
| `item_matches` | **LINKING TABLE** - Connects POS menu items to recipes for food cost calculations |
| `dishes` | Summary table for recipes - aggregated cost data per dish |
| `raw_forecasts` | Raw ML model forecast output |
| `weekly_forecasts` | Cleaned/processed forecasts for consumption |
| `v_sales_daily_item` | View: Daily sales aggregated by menu item |
| `v_sales_daily_location` | View: Daily sales aggregated by location |

---

## Critical: item_matches

This is the most important linking table in the sales domain.

**Purpose:** Connect POS menu items (e.g., "Chicken Sandwich" from Toast) to internal recipes for food cost calculations.

**How it gets populated:**
- Scripts run to match items automatically
- Users can manually edit matches via the item_matches route in the app

**Key columns:**
- `toast_item` - The menu item name from POS
- `recipe_dish_id` - FK to `recipes.dish_id`
- `final_match` - The matched recipe name
- `confidence` - Match confidence score
- `method` - How the match was determined

Without proper item matches, food cost calculations cannot be performed.

---

## dishes vs recipes

- `dishes` is a **summary table** for recipes
- Both use the same `dish_id`
- `recipes` contains ingredient-level details (one row per ingredient)
- `dishes` contains aggregated data (total_food_cost, food_cost_pct, etc.)

```
dishes.dish_id = recipes.dish_id
```

---

## Key Relationships

```
order_actual.menu_item ←→ item_matches.toast_item (text matching)
item_matches.recipe_dish_id → recipes.dish_id
item_matches.recipe_dish_id → dishes.dish_id
dishes.dish_id = recipes.dish_id (same ID, dishes is summary)
```

---

## Scoping Rules

### business_id
Use for multi-location restaurant groups. Scopes data across all locations.

### restaurant_id
Use when data needs to be scoped to a specific location.

**Tables with restaurant_id:**
- `order_actual`
- `dishes`
- `weekly_forecasts`
- `raw_forecasts`

---

## Data Sources

`order_actual` receives data from multiple POS systems:

| Source | Notes |
|--------|-------|
| Toast | Common POS system |
| Square | Another POS system |
| Otter | Aggregator platform |

Cron jobs run daily to sync data from each source.

---

## Detailed Schemas

For complete column definitions, see:
- @references/schema-orders.md
- @references/schema-items.md
- @references/schema-forecasts.md
