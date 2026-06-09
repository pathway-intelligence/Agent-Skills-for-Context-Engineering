---
name: sku-management
description: >
  Inspect ingredient-to-SKU mappings and manage SKU links using the greenfield
  pathway-web-backed SKU MCP tools.
---

# SKU Management

## Use when
- User wants to inspect unlinked ingredients
- User wants to browse catalog SKUs
- User wants to link an existing catalog SKU to an ingredient
- User wants to create a missing ingredient or SKU
- User wants to set a preferred SKU, edit a SKU, or delete SKU links

## Available Tools
- `mcp__skus__get_sku_filters`
- `mcp__skus__browse_ingredient_skus`
- `mcp__skus__browse_sku_catalog`
- `mcp__skus__get_sku_details`
- `mcp__skus__search_ingredients`
- `mcp__skus__create_ingredient`
- `mcp__skus__create_sku`
- `mcp__skus__link_sku_template`
- `mcp__skus__set_preferred_sku`
- `mcp__skus__edit_sku`
- `mcp__skus__delete_sku_links`

## Linking Rules

### Link an existing catalog SKU
Use:
- `mcp__skus__link_sku_template`

Send:
- `ingredient_id`
- `template_id`
- one restaurant scope (`restaurant_id`, `restaurant_name`, or `restaurant_ids`)

Do not discuss preview payloads, `confirmed_matches`, or `force_create`.

If the user picked an existing catalog SKU and asked to link it, do not propose creating a new SKU instead.

## Delete Rules

Use:
- `mcp__skus__delete_sku_links`

Supported selectors:
- `ids`
- `canonical_sku_id + ingredient_id`
- `restaurant_ids + ingredient_id + distributor_id`

## Behavior
- Prefer direct action over narration.
- If a direct single-location link is available, execute it instead of discussing API payload shapes.
- If a tool fails, report the raw tool error plainly. Do not invent explanations about distributors, permissions, or data model issues unless the error actually says that.
