# Invoice preview JSON + wonky PDF row-band lessons

Session-derived details for Pathway inline invoice previews.

## JSON attachments
Problem shape: vendor order JSON (`*.json`, especially MarginEdge-style payloads) can appear blank/useless inside an iframe if the attachment route falls through to raw browser JSON or if nested objects are rendered like scalars.

Durable fix pattern:
- In `createInvoiceAttachmentResponse`, detect JSON by filename and always return HTML.
- Parse valid JSON and render:
  - scalar fields as a compact key/value table,
  - arrays of objects as tables where possible,
  - nested objects as pretty escaped `<pre>` blocks.
- If `JSON.parse` fails, still return HTML: escaped raw text in a wrapping `<pre>`. Do not fall through to raw bytes for `.json` attachments.
- Include viewport/fit CSS so long JSON strings and nested values wrap inside `InvoicePreviewPane`.
- Pin with utility tests for both malformed JSON and nested-object JSON.

## Wonky generated PDFs (Sysco-style)
Problem shape: the selectable pdf.js text layer can be misaligned from the rendered canvas. Styling transparent text spans produces highlights in the wrong visual place and can drift after zoom/re-render.

Durable fix pattern:
- Keep strong anchors only: multi-word product phrases and item codes/date-shaped numeric terms. Reject generic single alphabetic terms like `natural`.
- Sort normalized terms longest-first.
- Derive row-band overlays from `page.getTextContent()` item coordinates, not text-layer span DOM styling.
- Group text items by nearby Y position, normalize the full row text, match the target phrase, and draw a subtle full-width row band (`.pw-row-highlight`) over that row.
- Operators only need the correct row to catch the eye; do not over-optimize for glyph-perfect boxes on cursed PDFs.

## Pane/layout reminders
- Key iframe/img previews by URL (`key={url}`) so changing highlight params remounts the viewer and does not leave stale highlight state.
- If a right invoice pane appears below the writing panel in an `/issues` Sheet, remember shadCN `SheetContent` defaults to `flex-col`; set `sm:flex-row` and `h-full` explicitly.