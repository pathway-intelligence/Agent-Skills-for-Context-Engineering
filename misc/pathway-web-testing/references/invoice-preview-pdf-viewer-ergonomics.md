# Invoice preview PDF viewer ergonomics

Durable lessons from Pathway inline invoice preview debugging.

## Native browser PDF viewer vs Pathway PDF.js viewer

The browser/native PDF viewer has built-in zoom, pan, and toolbar controls, but it is effectively a black box for app-level text highlighting. If the workflow needs highlighted invoice evidence, keep the Pathway PDF.js viewer. If highlights are not required, native PDF is simpler and has better built-in controls.

## Zoom and pan rules for the custom PDF.js viewer

When adding zoom to the custom viewer:

- Treat `100%` as fit-to-pane, not raw PDF scale.
- Compute `fitScale = min(maxFitScale, availableWidth / baseViewport.width)` and render at `fitScale * zoom`.
- Re-render the canvas and text layer together on zoom changes. Do not CSS-transform the canvas only; that breaks text-layer/highlight alignment.
- Put zoom controls in a `position: fixed` toolbar inside the iframe viewport. Sticky controls scroll away or get lost when the PDF content becomes wider/taller than the iframe.
- Let the document become horizontally scrollable when zoomed beyond fit. Use a PDF root like `width:max-content; min-width:100%` so the left edge remains reachable. Centering a wide flex child inside a 100%-wide root can shove the left edge into negative/unreachable space.

## Highlight anchor quality

PDF text layers are noisy and row text can be split across many spans. For normal PDFs, concatenating normalized spans for a page and highlighting spans overlapping a match can work, but for Sysco-style/generated invoices the visible canvas and selectable text layer may be too misaligned for span styling. In those cases, prefer a full-row overlay band: use `page.getTextContent()` items, transform item coordinates through `pdfjsLib.Util.transform(viewport.transform, item.transform)`, group items into line rows by Y position, match strong normalized terms against the full row text, then draw a lightweight absolutely-positioned `.pw-row-highlight` across the row. The product goal is catching the operator's eye on the right invoice line, not perfect character-level highlighting.

The input terms must still be strong:

- Prefer full item-description phrases and item codes.
- Sort normalized terms longest-first so exact item phrases win over smaller fragments.
- Reject single alphabetic words such as `natural`, `fresh`, `organic`, `repro`, etc. They match unrelated invoice rows before the intended row.
- Keep numeric/item-code-shaped single tokens only when they are sufficiently specific.
- Avoid price-only anchors unless paired with row identity. Repeated prices light up the wrong line.

Concrete failure shape: an intended `PACKER AVOCADO HASS FRESH #2` highlight landed on `AZAR PEANUT BUTTER NATURAL...` because a weak single-word anchor (`natural`) matched first. The fix was not just lighter styling; it was filtering weak anchors and using the full item phrase/code.

## Highlight styling

Heavy borders hide PDF glyphs. Use translucent background and a very subtle 1px translucent ring. Keep pulse animations subtle too; otherwise the animation itself obscures the evidence.

## React iframe remounting

When switching selected invoice rows, key the iframe/img by URL (`key={url}`) so the browser fully remounts the embedded viewer. Otherwise stale scroll/highlight state can appear to stick across row changes.

## Verification

Minimum verification after changing this viewer:

- Targeted lint for `src/utils/invoice-attachment-response.js` and any changed React preview component.
- `npx vitest run tests/utils/invoice-attachment-response.test.js`.
- Smoke the exact route/view the user named; `/purchases/review/invoices`, `/issues` detail drawer, and `/issues` invoice-resolve drawer are different surfaces.
