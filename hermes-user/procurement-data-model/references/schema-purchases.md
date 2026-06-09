# Purchases Schema

## purchases_actual

Raw purchase transactions from ingested invoices. This is the source of truth for actual costs.

### How Data Gets Here

1. Restaurant purchases from distributor
2. Invoice email received
3. Purchases pipeline ingests invoice
4. Line items inserted here
5. SKU matching occurs (existing SKU matched or new one created)
6. Costs updated on `canonical_sku`

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | integer | NO | Primary key, auto-increment |
| `business_id` | uuid | YES | Business scope |
| `restaurant_id` | uuid | YES | Restaurant scope |
| `distributor_id` | uuid | NO | Which distributor this purchase is from |
| `invoice_number` | text | YES | Invoice identifier |
| `invoice_date` | date | NO | Date on the invoice |
| `received_date` | date | YES | When goods were received |
| `vendor_name` | text | YES | Distributor/vendor name |
| `sku_name` | text | YES | SKU name as it appears on invoice |
| `distributor_sku_id` | text | YES | SKU ID from distributor's system |
| `distributor_sku_name` | text | YES | SKU name from distributor's system |
| `pack_unit` | text | YES | Unit of measure for pack (e.g., "lb", "oz") |
| `pack_size` | numeric | NO | Size of each pack |
| `case_unit` | text | YES | Unit of measure for case |
| `case_size` | numeric | NO | Number of packs per case |
| `case_purchase_quantity` | numeric | NO | Number of cases purchased |
| `pack_purchase_quantity` | numeric | NO | Number of packs purchased |
| `total_cost` | numeric | NO | Total cost for this line item |
| `cost_per_case` | numeric | YES | Derived: cost per case |
| `cost_per_case_unit` | numeric | YES | Derived: cost per case unit |
| `cost_per_pack_unit` | numeric | YES | Derived: cost per pack unit |
| `category` | text | YES | Product category |
| `sub_category` | text | YES | Product subcategory |
| `sku_id` | bigint | YES | FK to canonical_sku.id |
| `sku_id_new` | bigint | YES | New SKU ID field |
| `is_split_case` | boolean | YES | Whether this was a split case purchase |
| `invoice_storage_path` | text | YES | Path to stored invoice file |
| `invoice_file_sha256` | text | YES | Hash of invoice file |
| `delivery_address` | text | YES | Where goods were delivered |
| `human_review_done` | boolean | NO | Whether a human has reviewed this record (default: false) |
| `rds_creation_note` | text | YES | Notes from RDS creation process |
| `created_at` | timestamptz | YES | Record creation timestamp |
| `updated_at` | timestamptz | YES | Last update timestamp |

### Key Relationships

- `sku_id` → `canonical_sku.id`
- `distributor_id` → distributors table
- `restaurant_id` → restaurants table
- `business_id` → businesses table

### Common Filters

- Filter by `business_id` for all locations in a business
- Filter by `restaurant_id` for a specific location
- Filter by `distributor_id` for purchases from a specific vendor
- Filter by `invoice_date` for date ranges
- `human_review_done = false` for records needing review
