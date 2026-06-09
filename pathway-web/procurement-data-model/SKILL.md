---
name: Procurement Data Model
description: This skill should be used when the user mentions "SKU", "canonical SKU", "distributor SKU", "restaurant_distributors_sku", "canonical_sku", "recipe", "recipes", "ingredient", "ingredients", "inventory", "inventory session", "inventory snapshot", "purchases", "purchases_actual", "invoice", "invoices", "cost", "costs", "food cost", "food costs", or any database work involving these procurement tables.
version: 1.0.0
---

# Procurement Data Model

## Mental Model

There are two types of costs in the system:

### Actual Costs
Derived from real purchase transactions.

```
purchases_actual → canonical_sku → inventory_snapshots
```

The only way to calculate actual costs is through the `purchases_actual` table. When a restaurant buys something, that purchase flows through and updates costs on the `canonical_sku` table.

### Theoretical Costs
Derived through ingredient linking for recipe costing.

```
canonical_sku ← restaurant_distributors_sku → ingredients → recipes
```

The `restaurant_distributors_sku` table is a **linking table**. It links a SKU to an ingredient. This link is what enables theoretical recipe cost calculations.

---

## Cost Sources

Costs appear in multiple columns with different sources. **Priority: latest → legacy → llm**

| Cost Type | Source | When Populated |
|-----------|--------|----------------|
| `*_latest` | Purchases pipeline | Ongoing with each purchase |
| `*_legacy` | Initial onboarding | One-time when restaurant is first set up |
| `*_llm` | AI estimate | Rarely used, essentially a guess |

### How Latest Costs Get Populated

1. Restaurant makes a purchase from a distributor
2. Invoice arrives via email
3. Invoice is ingested by the purchases pipeline
4. Line items are inserted into `purchases_actual`
5. Each line item is matched to an existing SKU OR a new SKU is created in `canonical_sku`
6. The `*_latest` cost fields are updated on the matched/created SKU

### How Legacy Costs Get Populated

When a restaurant is first onboarded, costs are imported from their existing system. These populate the `*_legacy` fields and serve as fallback when no purchase data exists yet.

### LLM Costs

AI-generated guesses. Not actively used. Ignore unless specifically relevant.

---

## Table Purposes

| Table | Purpose |
|-------|---------|
| `purchases_actual` | Raw purchase transactions from ingested invoices |
| `canonical_sku` | Master SKU table - the source of truth for SKU definitions and costs |
| `restaurant_distributors_sku` | **Linking table** - connects SKUs to ingredients for recipe costing |
| `inventory_sessions` | Groups inventory counts into sessions |
| `inventory_snapshots` | Individual inventory line items within a session |
| `recipes` | Recipe definitions - links dishes to ingredients with quantities |
| `ingredients` | Master ingredient list |
| `ingredient_unit_conversions` | Unit conversion factors per ingredient |

---

## Key Relationships

```
purchases_actual.sku_id → canonical_sku.id
restaurant_distributors_sku.canonical_sku_id → canonical_sku.id
restaurant_distributors_sku.ingredient_id → ingredients.ingredient_id
recipes.ingredient_id → ingredients.ingredient_id
recipes.sku_id → canonical_sku.id
inventory_snapshots.canonical_sku_id → canonical_sku.id
inventory_snapshots.ingredient_id → ingredients.ingredient_id
ingredient_unit_conversions.ingredient_id → ingredients.ingredient_id
```

---

## Scoping Rules

### business_id
Use for multi-location restaurant groups. Scopes data across all locations owned by a business.

### restaurant_id
Use when data needs to be scoped to a specific location.

**Tables that may need restaurant_id filtering:**
- `purchases_actual`
- `canonical_sku`
- `restaurant_distributors_sku`
- `inventory_sessions`
- `inventory_snapshots`

---

## Important Notes

### restaurant_distributors_sku
- This is a **linking table** - it links SKU ↔ ingredient
- The `is_preferred` flag exists but should NOT be used as a default filter
- Primary purpose: enable theoretical recipe cost calculations by connecting SKUs to ingredients

### canonical_sku
- This is the **master SKU table**
- Contains both legacy and latest costs
- Updated by the purchases pipeline when new purchases come in

### recipes
- Each row represents one ingredient in a recipe (not the whole recipe)
- Rows are grouped by `dish_id`
- `is_active` flag exists for filtering active recipes
- `IsSubRecipe` indicates if this is a sub-recipe used in other recipes

---

## Detailed Schemas

For complete column definitions, see:
- @references/schema-purchases.md
- @references/schema-skus.md
- @references/schema-inventory.md
- @references/schema-recipes.md
