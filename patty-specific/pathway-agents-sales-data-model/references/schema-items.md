# Items Schema

## item_matches

**CRITICAL LINKING TABLE** - Connects POS menu items to recipes for food cost calculations.

Without proper item matches, food costs cannot be calculated for sales data.

### How Data Gets Here

1. Scripts run to automatically match POS menu items to recipes
2. Users can manually edit/correct matches via the item_matches route in the app

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | integer | NO | Primary key |
| `business_id` | uuid | NO | Business scope |
| `toast_item` | text | NO | Menu item name from POS (the key to match on) |
| `final_match` | text | YES | Matched recipe/dish name |
| `recipe_dish_id` | uuid | YES | FK to recipes.dish_id / dishes.dish_id |
| `confidence` | numeric | YES | Match confidence score |
| `reasoning` | text | YES | Why this match was made |
| `method` | text | YES | Matching method used |
| `item_type` | text | YES | Type of item |
| `base_item` | text | YES | Base item (for modifiers) |
| `option_group_name` | text | YES | Option group name |
| `menu_group` | text | YES | Menu group from POS |
| `order_count` | integer | YES | Total times this item was ordered |
| `avg_price` | numeric | YES | Average selling price |
| `min_price` | numeric | YES | Minimum price seen |
| `max_price` | numeric | YES | Maximum price seen |
| `first_seen` | timestamptz | YES | First time item appeared |
| `last_seen` | timestamptz | YES | Most recent order |
| `created_at` | timestamptz | YES | Record created |
| `updated_at` | timestamptz | YES | Record updated |

### Key Relationships

- `toast_item` ←→ `order_actual.menu_item` (text matching)
- `recipe_dish_id` → `recipes.dish_id`
- `recipe_dish_id` → `dishes.dish_id`

### Important Notes

- `toast_item` is the POS menu item name - this is what gets matched
- `recipe_dish_id` links to both `recipes` and `dishes` (same dish_id)
- `confidence` and `method` indicate how reliable the match is
- Items without a `recipe_dish_id` are unmatched and won't have food cost calculations

---

## dishes

Summary table for recipes. Contains aggregated cost data per dish.

### Relationship to recipes

- `dishes.dish_id` = `recipes.dish_id`
- `dishes` has one row per dish (summary)
- `recipes` has many rows per dish (one per ingredient)

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `dish_id` | uuid | NO | Primary key (same as recipes.dish_id) |
| `business_id` | uuid | YES | Business scope |
| `restaurant_id` | uuid | YES | Restaurant scope |
| `dish_name` | text | NO | Dish name |
| `category` | text | YES | Dish category |
| `active_status` | boolean | YES | Is dish active (default: true) |
| `latest_price` | numeric | YES | Latest selling price |
| `total_food_cost` | numeric | YES | Total food cost for dish |
| `avg_selling_price_7d` | numeric | YES | 7-day average selling price |
| `food_cost_pct` | numeric | YES | Food cost percentage |
| `cost_updated_at` | timestamptz | YES | When cost was last calculated |
| `needs_cost_review` | boolean | YES | Flag for cost review needed (default: false) |
| `created_at` | timestamptz | YES | Created |
| `updated_at` | timestamptz | YES | Updated |

### Key Calculations

- `food_cost_pct` = `total_food_cost` / selling price
- `total_food_cost` is aggregated from recipe ingredients
- `avg_selling_price_7d` comes from order_actual data

### Key Relationships

- `dish_id` = `recipes.dish_id` (dishes is summary of recipes)
- `dish_id` ← `item_matches.recipe_dish_id`
