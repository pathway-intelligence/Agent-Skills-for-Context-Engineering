---
allowed-tools: 
argument-hint: [restaurant-id] [dish-id-1] [dish-id-2] [...]
description: Batch SKU suggestions for multiple dishes by invoking /review-sku per dish (no auto-linking).
---

# Goal
For many dish_ids at one restaurant, run the /review-sku workflow for each and print a compact, per-dish result.

# Inputs
- Restaurant ID: "$1"
- Dish IDs: "$2", "$3", ... (one or more)

# Protocol (text-only)
1) Validate "$1" is a UUID; if not, print error and stop.
2) For each dish_id token provided (from "$2" onward):
   - If it does not look like a UUID, print a one-line error and continue to next.
   - Invoke the command: /review-sku <dish_id> "$1"
   - Print a clear separator between dishes (e.g., "---") so the UI can split results.

# Notes
- This command is an orchestrator; it delegates to /review-sku for the core logic.
- Keep output human-readable and consistent; no JSON.

