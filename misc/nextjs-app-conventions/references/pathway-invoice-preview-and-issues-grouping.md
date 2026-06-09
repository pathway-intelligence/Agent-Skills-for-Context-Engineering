# Pathway invoice preview and `/issues` virtual product grouping notes

Session-derived lessons from inline invoice preview work.

## PDF invoice highlights: prefer row bands for wonky vendor PDFs

For Sysco-style generated PDFs and similar vendor invoices, the visible canvas and pdf.js text-layer spans can drift or fragment badly. Do not chase pixel-perfect glyph highlights in those files. The useful operator affordance is a clear row-level cue.

Preferred pattern:
- Use pdf.js text content to find matching rows/line bands.
- Group text items by Y-position into invoice rows.
- Match strong row identity anchors against the full normalized row text.
- Paint a lightweight full-row overlay (`.pw-row-highlight`) over the rendered canvas.
- Keep highlight styling subtle enough not to hide text.

Avoid:
- Styling individual transparent `.textLayer span` nodes as the primary highlight mechanism.
- Single-word generic anchors such as `natural`; they match wrong rows before the intended item.
- Price-only anchors; repeated prices light up unrelated rows.

Strong anchors:
- Full distributor item description.
- Distributor item code.
- Multi-token phrases.
- Numeric/item-code/date-shaped terms only when they are specific enough.

## iframe previews: sandbox safely

Invoice HTML/JSON/PDF viewer documents are served through same-origin app routes, so the iframe must not grant the embedded document same-origin script access.

Use a sandbox such as:

```jsx
<iframe sandbox="allow-scripts allow-popups" ... />
```

Do NOT combine `allow-scripts` with `allow-same-origin` for same-origin invoice attachments. That re-creates the dangerous same-origin script context and defeats the point of sandboxing.

Also validate preview URLs in the React preview component:
- Allow same-origin app routes / relative routes.
- Reject `javascript:`, `data:`, protocol-relative external URLs, and cross-origin URLs.

## `/issues` vs purchase review surfaces

Do not confuse these surfaces:
- `/purchases/review/invoices`: invoice metadata review queue with selected invoice preview pane.
- `/purchases/review/products`: unmatched product/SKU resolution grouped by vendor, then unique SKU decision cards.
- `/issues`: mixed issue worklist with real persisted issues plus virtual purchase/invoice issues.

When the user says to copy “batching” from `/purchases/review/products`, they usually mean the grouped resolution workflow, not pagination. Mirror the product review structure:
- Products section.
- Vendor buckets.
- Expand a vendor to show unique SKU/product resolution cards.
- Each card represents one cascade decision and opens `PurchaseSkuDrawer` using the latest/sample purchase.
- Expanded cards can show underlying purchase rows with invoice number, date, and attachment link.

Do not flatten product virtual issues into normal issue cards when the user wants the product review grouping behavior. Leave invoice-review virtual issues as normal invoice issue cards unless the user asks for their grouping too.

## Verification checklist

For changes in this area:
- Run targeted lint for touched files.
- Smoke `/issues` and the relevant purchase review route.
- If changing invoice attachment rendering, run invoice attachment response tests.
- Verify the active dev server/worktree/port is the one the user is viewing; stale hidden Next processes can make correct changes invisible.
