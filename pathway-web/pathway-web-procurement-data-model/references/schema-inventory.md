# Inventory Schema

## inventory_sessions

Groups inventory counts into sessions. A session represents a single inventory counting event.

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `inventory_session_id` | uuid | NO | Primary key |
| `restaurant_id` | uuid | YES | Which restaurant this inventory is for |
| `created_by` | uuid | YES | User who created the session |
| `created_at` | timestamptz | YES | When session was created |
| `name` | text | YES | Session name/label |
| `status` | text | NO | Session status (e.g., draft, completed) |

### Key Relationships

- `restaurant_id` → restaurants table
- `created_by` → users table
- One session has many `inventory_snapshots`

---

## inventory_snapshots

Individual inventory line items within a session. Each row represents one item counted.

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `snapshot_id` | uuid | NO | Primary key |
| `inventory_session_id` | uuid | YES | FK to inventory_sessions |
| `order_guide_session_id` | uuid | YES | FK to order_guide_sessions (if linked) |
| `ingredient_id` | uuid | YES | FK to ingredients |
| `ingredient_name` | text | NO | Ingredient name |
| `on_hand_quantity` | numeric | NO | Current quantity on hand |
| `on_hand_unit` | text | NO | Unit of measure for on-hand quantity |
| `total_required` | numeric | YES | Total quantity required |
| `amount_to_order` | numeric | YES | Calculated amount to order |
| `distributor_id` | uuid | YES | Associated distributor |
| `user_id` | uuid | YES | User who entered this snapshot |
| `canonical_sku_id` | bigint | YES | FK to canonical_sku |
| `match_metadata` | jsonb | YES | Metadata about SKU matching |
| `created_at` | timestamptz | YES | Created timestamp |
| `updated_at` | timestamptz | YES | Updated timestamp |

### Key Relationships

- `inventory_session_id` → `inventory_sessions.inventory_session_id`
- `ingredient_id` → `ingredients.ingredient_id`
- `canonical_sku_id` → `canonical_sku.id`
- `order_guide_session_id` → `order_guide_sessions` (if applicable)

### Notes

- Links to both `ingredient_id` and `canonical_sku_id` for flexibility
- `match_metadata` contains JSON about how the SKU match was determined
- `amount_to_order` = `total_required` - `on_hand_quantity` (typically)
