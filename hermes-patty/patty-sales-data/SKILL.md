---
name: patty-sales-data
description: Use for any Patty restaurant sales, revenue, orders, POS, Toast, Square, Otter, menu, menu item, top seller, item performance, trend, timeseries, daypart, hourly sales, sales by hour, weekday sales, category mix, channel mix, delivery sales, forecast, demand, prep demand, order_actual, weekly_forecasts, raw_forecasts, hourly_forecasts, v_sales_daily_item, v_sales_daily_location, item_matches, recipe linking, dish sales, or food-cost-from-sales question.
version: 1.0.0
metadata:
  hermes:
    category: patty
    tags:
      - patty
      - pathway
      - restaurant
      - restaurants
      - sales
      - sale
      - revenue
      - orders
      - order
      - order_actual
      - pos
      - toast
      - square
      - otter
      - menu
      - menu-items
      - item-sales
      - top-sellers
      - best-sellers
      - item-performance
      - trends
      - timeseries
      - hourly
      - daypart
      - weekday
      - category-mix
      - channel-mix
      - delivery
      - forecasts
      - forecast
      - demand
      - prep
      - food-cost
      - item-matches
      - dishes
      - recipes
---

# Patty Sales Data

## When To Use

Use this skill broadly for any question that touches restaurant sales or sales-derived work:

- Sales, revenue, checks, orders, transactions, units sold, item counts, or totals
- Top sellers, best sellers, worst sellers, menu item performance, dish sales, item trends
- POS data from Toast, Square, Otter, delivery channels, order sources, dine-in, pickup, DoorDash, Uber Eats, or third-party delivery
- Hourly sales, sales by hour, daypart analysis, peak hours, slow hours, weekday trends, daily/weekly/monthly sales trends
- Sales category mix, menu group mix, channel mix, delivery mix
- Forecasts, demand, prep demand, prep quantities, weekly forecasts, hourly forecasts
- Database/table questions involving `order_actual`, `weekly_forecasts`, `raw_forecasts`, `hourly_forecasts`, `v_sales_daily_item`, `v_sales_daily_location`, `item_matches`, `dishes`, or recipes linked from sales items
- Food cost questions that need sales as the denominator or need menu-item-to-recipe matching

## Core Rules

- Use Patty MCP tools for restaurant sales data before raw SQL.
- Do not ask the user for a business ID.
- Do not invent business IDs, restaurant IDs, menu items, dates, sales numbers, forecasts, or trends.
- Use the `patty_context_id` required by Patty MCP tools when one is available. Native Patty deployments may ignore this field because scope is fixed by deployment.
- Sales and forecast answers are restaurant-scoped. Pick a `restaurant_id` from the restaurants available in the Patty context. If the user asks for all locations, query each allowed restaurant and combine the results.
- Do not use `business_id` as the sales query/access gate. Some rows and internal RLS paths contain `business_id`, but the operational sales skill should reason from allowed restaurants and `restaurant_id`.
- `item_matches.business_id` is only for mapping already-scoped POS menu items to recipes. It is not the sales access gate.
- For relative dates like "yesterday", "last week", "this month", or "last 30 days", resolve the date range in the restaurant timezone before calling sales tools.

## Tool Mapping

Use these Patty MCP tools:

| User asks | Tool |
| --- | --- |
| "How were sales yesterday?" / "sales last week" | `get_sales_snapshot` |
| "Top sellers" / "best-selling items" / "what sold most" | `get_top_items` or `get_sales_snapshot` |
| "Sales by item" / "menu item breakdown" | `get_sales_by_item` |
| "How did [item] sell?" | `get_item_sales` |
| "Trend over time" / "daily sales" / "weekly sales" / "compare periods" | `get_sales_timeseries` |
| "Hourly sales" / "sales by hour" / "peak hours" / "slow hours" / "daypart" | `get_hourly_sales` |
| "Best day of week" / "weekday sales" | `get_day_of_week_sales` |
| "Category mix" / "sales by category" | `get_sales_by_category` |
| "Channel mix" / "delivery vs dine-in" / "sales by source" | `get_sales_by_source` |

## Hourly Sales Pattern

Hourly sales come from `order_actual` through `get_hourly_sales`.

The correct pattern is:

- Require a scoped `restaurant_id`, `start_date`, and `end_date`.
- Use the restaurant timezone.
- Convert local date bounds into UTC bounds.
- Filter `order_actual.sent_date` with those UTC bounds.
- Exclude voided rows.
- Convert `sent_date` back into restaurant local time before bucketing into hours 0-23.
- Sum `net_price` for revenue and count distinct `order_id` for orders.

Do not group raw UTC hours unless the requested restaurant timezone is UTC.

## Forecast Tables

- `weekly_forecasts`: cleaned seven-day forecast rows by `restaurant_id`, `forecast_generated_date`, and item.
- `raw_forecasts`: direct model output by restaurant/location/item with seven day columns and ratio details.
- `hourly_forecasts`: hour-level forecast rows by `restaurant_id`, `target_date`, `target_hour`, `item_name`, `forecast_qty`, and `timezone`.

For forecasts, keep the same restaurant-scoped rule: use allowed `restaurant_id`s from Patty context, not a user-provided business ID.
