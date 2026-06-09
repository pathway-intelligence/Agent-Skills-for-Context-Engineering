# Orders Schema

## order_actual

Raw sales transactions from POS systems (Toast, Square, Otter). Populated daily via cron jobs.

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `order_id` | uuid | NO | Order identifier |
| `item_id` | uuid | NO | Line item identifier |
| `business_id` | uuid | YES | Business scope |
| `restaurant_id` | uuid | YES | Restaurant scope |
| `location` | text | YES | Location name |
| `order_number` | numeric | YES | Order number |
| `sent_date` | timestamptz | NO | When order was sent (UTC) |
| `sent_date_local` | timestamptz | YES | When order was sent (local timezone) |
| `business_date` | date | YES | Business date (accounting date) |
| `created_date` | timestamptz | YES | Order creation timestamp |
| `modified_date` | timestamptz | YES | Order modification timestamp |
| `closed_date` | timestamptz | YES | Order close timestamp |
| `menu_item` | text | YES | Menu item name (used for matching) |
| `menu_group` | text | YES | Menu group/category |
| `menu` | text | YES | Which menu this item belongs to |
| `sales_category` | text | YES | Sales category |
| `net_price` | numeric | YES | Net price of item |
| `qty` | numeric | YES | Quantity ordered |
| `void_flag` | text | YES | Whether item was voided (default: "false") |
| `order_source` | text | YES | Where order came from |
| `modifiers` | jsonb | YES | Modifiers applied to item |
| `modifier_option_group_name` | text | YES | Modifier option group |
| `check_discount_total` | numeric | YES | Total check-level discounts |
| `order_total_discount` | numeric | YES | Total order-level discounts |
| `check_discounts` | jsonb | YES | Check discount details |
| `selection_discounts` | jsonb | YES | Selection/item discount details |

### Key Fields for Matching

- `menu_item` - This is the field used to match against `item_matches.toast_item`
- `menu_group` - Useful for categorization and matching context

### Date Fields

- `sent_date` - UTC timestamp, use for precise timing
- `sent_date_local` - Local timezone, use for display
- `business_date` - Accounting date, use for daily aggregations

### Filtering

- Filter by `business_id` for all locations
- Filter by `restaurant_id` for specific location
- Filter by `business_date` for date ranges
- Exclude voided items: `void_flag != 'true'`
