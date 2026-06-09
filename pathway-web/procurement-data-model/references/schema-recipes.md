# Recipes & Ingredients Schema

## recipes

Recipe definitions. Each row represents **one ingredient in a recipe**, not the entire recipe.

### Important Notes

- Rows are grouped by `dish_id` - all rows with same `dish_id` form one recipe
- `IsSubRecipe = true` means this is a sub-recipe used as an ingredient in other recipes
- `is_active` can be used to filter active recipes
- Links to both `ingredient_id` (for the ingredient) and `sku_id` (for costing)

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | uuid | NO | Row primary key |
| `dish_id` | uuid | NO | Groups rows into a single recipe |
| `dish_name` | text | NO | Recipe/dish name |
| `business_id` | uuid | NO | Business scope |
| `servings` | numeric | NO | Number of servings this recipe makes |
| `ingredient_id` | uuid | NO | FK to ingredients |
| `ingredient_name` | text | YES | Ingredient name |
| `recipe_quantity` | numeric | NO | Quantity used in recipe |
| `recipe_unit` | text | NO | Unit for recipe quantity |
| `ingredient_quantity` | numeric | YES | Alternative quantity field |
| `ingredient_unit` | text | YES | Alternative unit field |
| `volume_quantity` | double | YES | Volume measurement |
| `volume_unit` | text | YES | Volume unit |
| `weight_quantity` | double | YES | Weight measurement |
| `weight_unit` | text | YES | Weight unit |
| `sku_id` | bigint | YES | FK to canonical_sku for costing |
| `sku_pack_unit` | text | YES | Pack unit from linked SKU |
| `cost_per_pack_unit` | numeric | YES | Cost per pack unit |
| `conversion_factor` | numeric | YES | Conversion factor for unit math |
| `ingredient_total_cost` | numeric | YES | Calculated total cost for this ingredient |
| `cost_null_reason` | text | YES | Why cost might be null |
| `cost_source` | text | YES | Where cost came from |
| `IsFullRecipe` | boolean | YES | Is this a full recipe (default: true) |
| `IsSubRecipe` | boolean | NO | Is this a sub-recipe (default: false) |
| `full_recipe_id` | uuid | YES | If sub-recipe, FK to parent recipe |
| `sub_recipe_yield_unit` | text | YES | Yield unit for sub-recipes |
| `sub_recipe_cost_nulls` | jsonb | YES | Tracks null costs in sub-recipes |
| `recipe_group` | text | YES | Grouping for related recipes |
| `is_commissary` | boolean | YES | Made at commissary kitchen |
| `is_active` | boolean | YES | Whether recipe is active |
| `shelf_life_days` | integer | YES | How long recipe keeps |
| `min_batch_size` | integer | YES | Minimum batch size |
| `max_batch_size` | integer | YES | Maximum batch size |
| `recipe_group_min_distinct` | integer | YES | Min distinct items in group |
| `recipe_group_max_distinct` | integer | YES | Max distinct items in group |
| `production_days` | ARRAY | YES | Days this is produced |
| `price` | numeric | YES | Sale price |
| `Ingredient_note` | text | YES | Notes about ingredient |
| `Recipe_note` | text | YES | Notes about recipe |
| `created_at` | timestamptz | YES | Created timestamp |
| `updated_at` | timestamptz | YES | Updated timestamp |

### Key Relationships

- `ingredient_id` → `ingredients.ingredient_id`
- `sku_id` → `canonical_sku.id`
- `full_recipe_id` → `recipes.dish_id` (for sub-recipes)

---

## ingredients

Master ingredient list.

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `ingredient_id` | uuid | NO | Primary key |
| `ingredient_name` | varchar | NO | Ingredient name |
| `category` | text | YES | Category |
| `subcategory` | text | YES | Subcategory |
| `base_category` | text | YES | Base category |
| `base_unit` | text | YES | Standard unit for this ingredient |
| `primary_variety` | text | YES | Primary variety/type |
| `secondary_variety` | text | YES | Secondary variety |
| `brand` | varchar | YES | Brand name |
| `attributes` | text | YES | JSON attributes (default: '{}') |
| `perishable` | boolean | YES | Whether ingredient is perishable |
| `source_ingredient_name` | varchar | YES | Original name from source |
| `is_base_ingredient` | boolean | YES | Is this a base ingredient (default: true) |
| `base_ingredient_id` | uuid | YES | FK to parent base ingredient |
| `created_at` | timestamptz | YES | Created timestamp |
| `updated_at` | timestamptz | YES | Updated timestamp |

### Key Relationships

- `base_ingredient_id` → `ingredients.ingredient_id` (self-reference for variants)
- Referenced by `recipes.ingredient_id`
- Referenced by `restaurant_distributors_sku.ingredient_id`
- Referenced by `ingredient_unit_conversions.ingredient_id`

---

## ingredient_unit_conversions

Unit conversion factors per ingredient. Enables converting between different units.

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `conversion_id` | uuid | NO | Primary key |
| `ingredient_id` | uuid | NO | FK to ingredients |
| `ingredient_name` | text | YES | Ingredient name |
| `from_unit` | text | NO | Source unit |
| `to_unit` | text | NO | Target unit |
| `conversion_factor` | numeric | NO | Multiply by this to convert |
| `notes` | text | YES | Conversion notes |
| `created_at` | timestamptz | YES | Created timestamp |
| `updated_at` | timestamptz | YES | Updated timestamp |

### Usage

To convert X `from_unit` to `to_unit`:
```
result = X * conversion_factor
```

### Key Relationships

- `ingredient_id` → `ingredients.ingredient_id`
