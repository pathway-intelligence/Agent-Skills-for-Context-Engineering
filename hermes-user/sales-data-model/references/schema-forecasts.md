# Forecasts Schema

## Forecast Flow

```
order_actual (historical sales)
    ↓ (ML pipeline)
raw_forecasts (ML model output)
    ↓ (cleanup/processing)
weekly_forecasts (cleaned version)
```

---

## raw_forecasts

Direct output from ML forecasting model. Contains raw predictions with ratios.

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | integer | NO | Primary key |
| `restaurant_id` | varchar | NO | Restaurant identifier |
| `location` | varchar | NO | Location name |
| `item_name` | varchar | NO | Item being forecasted |
| `forecast_generated_date` | date | NO | When forecast was generated |
| `day_1_forecast` | integer | NO | Day 1 predicted quantity (default: 0) |
| `day_2_forecast` | integer | NO | Day 2 predicted quantity (default: 0) |
| `day_3_forecast` | integer | NO | Day 3 predicted quantity (default: 0) |
| `day_4_forecast` | integer | NO | Day 4 predicted quantity (default: 0) |
| `day_5_forecast` | integer | NO | Day 5 predicted quantity (default: 0) |
| `day_6_forecast` | integer | NO | Day 6 predicted quantity (default: 0) |
| `day_7_forecast` | integer | NO | Day 7 predicted quantity (default: 0) |
| `ratios` | jsonb | YES | Forecast ratios/breakdown |
| `model_version` | varchar | YES | Model version (default: modifier_v1.0) |
| `created_at` | timestamp | YES | Created |

### Notes

- This is the raw ML model output
- `ratios` contains breakdown/modifier-level forecasts
- Use `weekly_forecasts` for cleaned/processed data

---

## weekly_forecasts

Cleaned and processed forecasts ready for consumption.

### Columns

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | integer | NO | Primary key |
| `restaurant_id` | uuid | YES | Restaurant scope |
| `location` | text | NO | Location name |
| `item_name` | text | NO | Item being forecasted |
| `forecast_generated_date` | date | NO | When forecast was generated |
| `day_1_forecast` | integer | NO | Day 1 predicted quantity (default: 0) |
| `day_2_forecast` | integer | NO | Day 2 predicted quantity (default: 0) |
| `day_3_forecast` | integer | NO | Day 3 predicted quantity (default: 0) |
| `day_4_forecast` | integer | NO | Day 4 predicted quantity (default: 0) |
| `day_5_forecast` | integer | NO | Day 5 predicted quantity (default: 0) |
| `day_6_forecast` | integer | NO | Day 6 predicted quantity (default: 0) |
| `day_7_forecast` | integer | NO | Day 7 predicted quantity (default: 0) |
| `model_version` | text | NO | Model version (default: v1.0) |
| `created_at` | timestamp | YES | Created |

### Usage

- Use this table for forecast display and downstream calculations
- 7-day rolling forecast from `forecast_generated_date`
- Day 1 = forecast_generated_date, Day 2 = forecast_generated_date + 1, etc.

---

## v_sales_daily_item (View)

Aggregated daily sales by menu item. Useful for historical analysis and forecast validation.

### Columns

| Column | Type | Description |
|--------|------|-------------|
| `business_id` | uuid | Business scope |
| `restaurant_id` | uuid | Restaurant scope |
| `date` | date | Sales date |
| `menu_item` | text | Menu item name |
| `total_revenue` | numeric | Total revenue for item on date |
| `total_qty` | numeric | Total quantity sold |

---

## v_sales_daily_location (View)

Aggregated daily sales by location. Useful for location-level reporting.

### Columns

| Column | Type | Description |
|--------|------|-------------|
| `business_id` | uuid | Business scope |
| `restaurant_id` | uuid | Restaurant scope |
| `date` | date | Sales date |
| `total_revenue` | numeric | Total revenue for location on date |
| `total_qty` | numeric | Total quantity sold |
