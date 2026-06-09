# SKU Schema

## canonical_sku

Master SKU table. Source of truth for SKU definitions and costs.

### Cost Columns

Three sources of costs exist. **Priority: latest → legacy → llm**

| Cost Source | Columns | How Populated |
|-------------|---------|---------------|
| Latest | `cost_per_case_latest`, `cost_per_pack_unit_latest`, `last_purchase_id_latest`, `last_purchased_at_latest` | Purchases pipeline - updated with each new purchase |
| Legacy | `cost_per_case_legacy`, `cost_per_pack_unit_legacy`, `cost_per_case_unit_legacy`, `last_purchased_legacy` | Initial onboarding from restaurant's existing system |
| LLM | `llm_cost_per_case`, `llm_cost_per_pack_unit`, `llm_cost_source`, `llm_cost_reason` | AI-generated estimates (rarely used) |

### All Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | bigint | NO | Primary key, auto-increment |
| `business_id` | uuid | YES | Business scope |
| `restaurant_id` | uuid | YES | Restaurant scope |
| `distributor_id` | uuid | YES | Associated distributor |
| `sku_name` | text | YES | Canonical SKU name |
| `distributor_name` | text | YES | Distributor name |
| `distributor_sku_name` | text | YES | SKU name as distributor calls it |
| `original_sku_id_from_distributor` | text | YES | SKU ID in distributor's system |
| `packs_per_case` | real | YES | Number of packs in a case |
| `pack_size` | real | YES | Size of each pack |
| `pack_unit` | text | YES | Unit of measure (e.g., "lb", "oz", "each") |
| `category` | text | YES | Product category |
| `subcategory` | text | YES | Product subcategory |
| `purchase_match_type` | text | YES | How this SKU was matched to purchases |
| `cost_per_case_legacy` | numeric | YES | Legacy cost per case |
| `cost_per_pack_unit_legacy` | numeric | YES | Legacy cost per pack unit |
| `cost_per_case_unit_legacy` | numeric | YES | Legacy cost per case unit |
| `last_purchased_legacy` | timestamptz | YES | Last purchase date (legacy) |
| `last_purchase_id_latest` | integer | YES | FK to most recent purchase |
| `last_purchased_at_latest` | timestamptz | YES | Most recent purchase date |
| `cost_per_case_latest` | numeric | YES | Latest cost per case |
| `cost_per_pack_unit_latest` | numeric | YES | Latest cost per pack unit |
| `llm_cost_per_case` | numeric | YES | AI-estimated cost per case |
| `llm_cost_per_pack_unit` | numeric | YES | AI-estimated cost per pack unit |
| `llm_cost_source` | text | YES | Source of LLM estimate |
| `llm_cost_reason` | text | YES | Reasoning for LLM estimate |
| `created_at` | timestamptz | YES | Record creation timestamp |
| `updated_at` | timestamptz | YES | Last update timestamp |

---

## restaurant_distributors_sku

**This is a LINKING TABLE.** It links SKUs to ingredients.

Primary purpose: Enable theoretical recipe cost calculations by connecting a `canonical_sku` to an `ingredient`.

### Important Notes

- `is_preferred` flag exists but should NOT be used as a default filter
- This table enables theoretical costing (SKU → ingredient → recipe)
- Contains its own cost columns (mirrored from canonical_sku for convenience)

### All Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | bigint | NO | Primary key |
| `canonical_sku_id` | bigint | NO | FK to canonical_sku.id |
| `business_id` | uuid | YES | Business scope |
| `restaurant_id` | uuid | YES | Restaurant scope |
| `distributor_id` | uuid | YES | Distributor |
| `ingredient_id` | uuid | YES | **FK to ingredients.ingredient_id** - the key link |
| `sku_name` | text | YES | SKU name |
| `restaurant_name` | text | YES | Restaurant name |
| `distributor_name` | text | YES | Distributor name |
| `distributor_sku_name` | text | YES | Distributor's SKU name |
| `ingredient_name` | text | YES | Linked ingredient name |
| `original_sku_id_from_distributor` | text | YES | Distributor's SKU ID |
| `packs_per_case` | real | YES | Packs per case |
| `pack_size` | real | YES | Pack size |
| `pack_unit` | text | YES | Pack unit |
| `category` | text | YES | Category |
| `subcategory` | text | YES | Subcategory |
| `match_method` | text | YES | How SKU-ingredient match was made |
| `confidence_score` | text | YES | Confidence in the match |
| `is_preferred` | boolean | NO | Whether this is preferred SKU for ingredient (default: false) |
| `purchase_match_type` | text | YES | Purchase matching method |
| `cost_per_case_legacy` | numeric | YES | Legacy cost |
| `cost_per_pack_unit_legacy` | numeric | YES | Legacy cost per pack unit |
| `cost_per_case_unit_legacy` | numeric | YES | Legacy cost per case unit |
| `last_purchased_legacy` | timestamptz | YES | Legacy last purchase date |
| `last_purchase_id_latest` | integer | YES | Latest purchase ID |
| `last_purchased_at_latest` | timestamptz | YES | Latest purchase date |
| `cost_per_case_latest` | numeric | YES | Latest cost per case |
| `cost_per_pack_unit_latest` | numeric | YES | Latest cost per pack unit |
| `llm_cost_per_case` | numeric | YES | LLM cost estimate |
| `llm_cost_per_pack_unit` | numeric | YES | LLM cost per pack unit |
| `llm_cost_source` | text | YES | LLM cost source |
| `llm_cost_reason` | text | YES | LLM cost reasoning |
| `created_at` | timestamptz | YES | Created timestamp |
| `updated_at` | timestamptz | YES | Updated timestamp |

### Key Relationships

- `canonical_sku_id` → `canonical_sku.id` (required)
- `ingredient_id` → `ingredients.ingredient_id` (the key link for recipe costing)
