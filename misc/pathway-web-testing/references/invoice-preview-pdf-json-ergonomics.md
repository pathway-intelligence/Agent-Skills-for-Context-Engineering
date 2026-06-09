# Invoice preview PDF/JSON ergonomics

Durable lessons from `/purchases/review/invoices` and SKU-resolution invoice panes.

## Sysco / generated PDF highlight strategy
Some vendor PDFs (Sysco-style invoices in particular) have a cursed text layer: selectable text exists, but the transparent pdf.js spans do not align reliably with the rendered canvas. Styling individual spans causes highlights to land on the wrong visual row or drift during zoom.

For these PDFs, prefer an attention cue over fake precision:
1. Use strong row identity anchors only: full item phrase and item code. Avoid single generic alphabetic words (`natural`, `fresh`, etc.) and price-only anchors.
2. Sort anchors longest-first so exact product phrases win over fragments.
3. During pdf.js rendering, use `page.getTextContent()` items to group text into line bands by Y position.
4. Match against the normalized full line text.
5. Paint a lightweight full-row overlay band (`position:absolute` inside the page) instead of styling individual transparent text spans.
6. Pulse/scroll to the first matching row. The goal is to catch the operator's eye, not pixel-perfect glyph decoration.

This is especially useful when the intended product is e.g. `PACKER AVOCADO HASS FRESH #2` but weak terms like `NATURAL` would otherwise highlight unrelated peanut-butter rows.

## PDF zoom/pan controls
If using a custom pdf.js viewer instead of the native browser PDF viewer, keep zoom controls fixed to the iframe viewport, not sticky inside the document flow. A sticky toolbar can disappear when the PDF content becomes wider/taller than the iframe.

For zoomed PDFs:
- Keep the viewer root `width:max-content; min-width:100%` so horizontally zoomed pages can be panned all the way left and right.
- Keep the toolbar `position:fixed; top/right` inside the iframe document so it stays accessible while panning.
- Re-render pages on zoom using `fitScale * zoom`; keep the default at fit-to-pane.

Native browser PDF controls are attractive, but they block custom highlight overlays. Use native only when highlights are not needed.

## JSON invoice attachments
JSON invoice attachments must always render as HTML in the inline preview pane:
- Valid JSON: render scalar fields, nested objects as pretty `<pre>` blocks, and arrays as readable tables when possible.
- Malformed or vendor-wrapped JSON: render escaped raw text inside an HTML `<pre>`.
- Do not fall through to raw `application/json`; browser/iframe behavior can appear blank or useless in the review pane.
- Use pane-fit CSS: `white-space:pre-wrap`, `word-break:break-word`, `overflow-wrap:anywhere`, and no fixed max-width that fights the parent pane.

## Writing/resolve panel legibility
When an invoice preview sits beside a resolution/writing panel, make the target item impossible to miss in the left panel:
- Add a prominent card near the top: `Invoice line to resolve`.
- Show the SKU/item name in large bold text.
- Include item code and pack/case metadata when available.
- Keep vendor/restaurant context secondary below it.

Users do not need perfect highlights; they need a quick visual cue plus a clearly labeled target in the app panel.