# Pathway `/home` module configuration notes

Use this when extending the modular `/home` dashboard beyond basic layout.

## Current durable infrastructure

The home dashboard has business-level layout persistence:

- Table: `business_home_layouts`
  - `business_id` primary key, references `restaurant_businesses(business_id)`
  - `layout jsonb not null`
  - `updated_at timestamptz`
- API: `/api/home-layout`
  - resolves the active business from `requireUserContext`
  - prefers `selectedBusinessId`
  - falls back only when the user has exactly one business
  - rejects ambiguous or out-of-scope business selections
  - reads/writes with service role and sanitizes at the API boundary
- Client: `useHomeLayout()`
  - loads layout on mount
  - debounced saves on reorder/resize/add/remove/reset
  - falls back to in-memory when the table/API is unavailable
- Catalog: `src/lib/home-modules.js`
  - source of truth for allowed module IDs
  - default/min/max sizing constraints
  - `sanitizeItems()` / `sanitizeLayout()` drop unknown IDs and clamp invalid sizes

This supports business-wide shared configuration for:

- enabled modules
- module order
- module width/height

## Important sizing pitfall

Do not solve a tile's visual dead space by clamping `max.h` to its default height unless the product explicitly wants the tile non-resizable. For Ask Patty, the current correct pattern is:

- reuse the same `HomeTile` shell rhythm as Issues; no nested card chrome and no Patty-only grid height special-case
- default/min height aligned with Issues (`h: 2`) while width remains wide enough for chat (`w: 2`)
- max height still allows bento extension (e.g. `TILE_MAX_H`)
- tile/chat internals use `min-h-0`, `overflow-hidden`/`overflow-y-auto`, and shrink-safe input/footer containment

That prevents runaway content/deadzone while preserving user resizing.

## When richer business configs are needed

The current table is enough for layout. It is not yet a full per-module config system for things like:

- Sales tile metric choice (`net_sales` vs `gross_sales`)
- module-specific prompt sets
- per-business labels or thresholds
- feature flags for modules
- audit/history/rollback of config changes

Two viable approaches:

### Simple near-term extension

Embed a `config` object per layout item:

```json
{
  "v": 2,
  "items": [
    {
      "id": "ask-patty",
      "w": 2,
      "h": 4,
      "config": { "promptSet": "operator-default" }
    }
  ]
}
```

If doing this, update `sanitizeItems()` to validate/strip config keys per module instead of passing arbitrary JSON through.

### More durable config table

For serious module configuration, add a separate table:

```sql
create table public.business_home_module_configs (
  business_id uuid not null references public.restaurant_businesses(business_id) on delete cascade,
  module_id text not null,
  config jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now(),
  primary key (business_id, module_id)
);
```

Keep layout (`enabled/order/w/h`) separate from module behavior (`config`). This avoids turning the layout blob into an untyped junk drawer.

## Implementation rule

When extending config, keep `src/lib/home-modules.js` as the allow-list/schema boundary. The server route and client should share the same module catalog and sanitization behavior so stale or invalid saved configs cannot silently break `/home`.
