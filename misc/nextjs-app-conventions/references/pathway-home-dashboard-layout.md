# Pathway `/home` dashboard layout + inline Patty notes

Session-derived implementation notes for the modular Pathway `/home` dashboard.

## Layout persistence scope

Home dashboard module configs must be business-level, not user-level.

Correct shape:

```sql
create table if not exists public.business_home_layouts (
  business_id uuid primary key references public.restaurant_businesses(business_id) on delete cascade,
  layout jsonb not null,
  updated_at timestamptz not null default now()
);
```

API behavior:
- Resolve scope from `requireUserContext(request)`.
- Prefer `userContext.selectedBusinessId`.
- Fallback only when `businessIds.length === 1`.
- If multiple businesses and no selected business, reject with `400`.
- If selected business is outside allowed `businessIds`, reject with `400` unless a deliberate super-admin path exists.
- Read/write `business_home_layouts` by `business_id`; do not key by `user_id`.

Why: owners/GMs expect the home dashboard arrangement to represent the business/team workspace, not each logged-in user's private config.

## Grid sizing pitfall

Do not globally change home grid rows from:

```js
gridAutoRows: `minmax(${ROW_HEIGHT}px, auto)`
```

to fixed rows just to stop one module from expanding. That makes other cards stop capturing their full module content. Fix overflow locally inside the problematic tile/component instead.

For scrollable chat modules, use local flex constraints:
- parent tile content: `h-full min-h-0`
- scroll region: `min-h-0 flex-1 overflow-y-auto`
- textarea/input: `resize-none overflow-y-auto` with bounded max heights
- if a module must visually match a bento stack, give it explicit `max` sizing in `HOME_MODULE_META` and sanitize GET/PUT layouts so stale persisted sizes do not keep creating dead space

Ask Patty-specific pitfall from the inline chat work:
- Do not make Ask Patty a card-inside-a-card. Let `HomeTile` own the same chrome/padding rhythm as Issues.
- Do not add a Patty-only grid-item height special-case if the product asks it to behave exactly like Issues.
- Keep Ask Patty's default/min height aligned with Issues. In the current `/home` layout that means `w: 2, h: 2` while preserving normal bento extension via `max.h`.
- Keep scroll behavior inside the chat/input pieces: tile content `min-h-0`, conversation region `min-h-0 flex-1 overflow-y-auto`, footer/input `shrink-0`, and textarea `resize-none overflow-y-auto`.

## Inline Ask Patty tile pattern

For `/home` Ask Patty:
- Use the existing Patty chat hook/conversation component rather than building a second chat stack.
- The card itself should not navigate when it contains an active input; disable card-level navigation while keeping a single header action link.
- Place suggestion chips under the chat box if requested; avoid duplicate expand links.
- Expand-to-full-chat should preserve conversation continuity by passing the current `session_id` in the link (e.g. `/patty?session=...`) and having `/patty` select that session on load.

## Verification pattern

After changing this surface, run at least:
- `npm test -- tests/api/home-layout.test.js tests/api/patty-chat.test.js tests/utils/patty-utils.test.js tests/components/ask-patty-tile.test.jsx tests/components/chat-input-box.test.jsx tests/lib/home-modules.test.js`
- `npm run build`
- Restart the visible dev server after `next build`, then smoke `/home` with curl.
