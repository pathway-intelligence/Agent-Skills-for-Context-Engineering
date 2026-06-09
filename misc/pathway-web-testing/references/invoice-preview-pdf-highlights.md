# Invoice preview PDF.js highlights — troubleshooting pattern

Use this when a Pathway invoice preview is anchored to the shared PDF.js viewer but expected highlights do not appear.

## Symptom
- The inline pane loads the invoice inside the Pathway PDF.js viewer, not Chrome's native PDF viewer.
- No yellow/orange highlight boxes appear.
- The console may be clean; this can be a data/URL/matcher issue rather than a renderer failure.

## Debug order
1. Confirm the pane sends highlight params.
   - The backend routes support `highlight=` query params:
     - `/api/pipeline-review/jobs/:jobId/attachment-url?highlight=...`
     - `/api/purchases/invoice-url?...&highlight=...`
   - If the iframe `src` is just `/api/pipeline-review/jobs/<id>/attachment-url`, PDF.js receives `terms: []` and there is nothing to mark.

2. Inspect the page's highlight-term builder, not just the shared pane.
   - `InvoicePreviewPane` only renders `previewTarget.url`; it does not invent evidence anchors.
   - `/issues` has a dedicated builder that appends `highlight=` from Patty/result payload.
   - `/purchases/review/invoices` needs its own builder. Good heuristic anchors for that queue are:
     - row-specific values first: `resolved_distributor_name`, `distributor_name`, `parsed_vendor_name` if populated
     - resolved/current restaurant display name
     - invoice date in multiple formats (`YYYY-MM-DD`, `MM/DD/YYYY`, `M/D/YYYY`, `MM/DD/YY`, `M/D/YY`)
     - then known existing restaurant names from the loaded restaurant/location list. This matters because unresolved restaurant rows may have no selected restaurant yet, while the invoice may contain `Bill to`/`Ship to` text like `Green Collective Eatery`.
    - then known existing distributor/vendor names from the loaded `/api/distributors` picker list. This matters because unresolved distributor rows may have no resolved distributor field yet, while the invoice PDF may still contain one of the business's already-known vendor names.
   - Add alias terms, not just canonical names. Example: DB vendor `Proctor Mechanical & Refrigeration` may appear on the invoice only as `proctormech.inc@gmail.com`. Useful aliases include: stripped legal suffixes (`Inc`, `LLC`, etc.), the name before `&`/`and`, common truncations (`Mechanical` → `Mech`, `Refrigeration` → `Refrig`), and sender-email local-part variants (`proctormech.inc`, `proctormech inc`, `proctormechinc`, `proctormech`).
   - Add restaurant aliases too. Stored names like `Green Collective Eatery`, `Green Collective - Gaylord 2.0`, or `Green Collective - Commissary` may appear on an invoice as a legal billing name like `THE GREEN COLLECTIVE II LLC`. Generate a base alias by stripping leading `The`, legal suffixes (`LLC`, `Inc`, etc.), roman numerals (`II`), generic venue words (`Eatery`, `Restaurant`, `Kitchen`, `Commissary`, etc.), and location suffixes after dash separators. The durable anchor is often just `Green Collective`.

3. Check whether the row actually has anchors.
   - Rows are often in review because the target field is missing: unresolved restaurant means no restaurant name; unresolved distributor means no resolved distributor. Do not expect a highlight for missing data unless another known field (vendor/date) exists.
   - `parsed_vendor_name` may be intentionally null in the jobs API because run state is not available to Next.js.

4. Verify the invoice text contains the term.
   - Download the PDF from storage and run `pdftotext` when available.
   - Example useful check: a queued EP Distribution PDF extracted text contained `EP Distribution` and `5/28/2026`, so the absence of marks was not a data problem.

5. If terms exist and the iframe URL includes them, fix the PDF text-layer matcher.
   - pdf.js splits text into spans unpredictably and spacing/punctuation may differ (`EP Distribution`, `EPDistribution`, `EP   Distribution`).
   - Do not rely on exact regex matches over raw concatenated span text.
   - Normalize both the terms and page text before matching: lowercase and strip non-alphanumerics, then map normalized match offsets back to the original text-layer spans for styling.

## Durable fix shape
- Small PDFs should always render via the Pathway PDF.js HTML viewer, even with zero highlights, so inline previews do not fall back to native browser PDF chrome.
- Large PDFs may still fall back to raw `application/pdf` byte streaming to avoid base64-inlining huge files.
- The highlighter should tolerate PDF text-layer fragmentation by normalizing matches. But for Sysco-style / similar wonky generated PDFs, do NOT style individual transparent text-layer spans as the final highlight: their selectable text positions can drift relative to the rendered canvas and the highlight will appear on the wrong visual row or move during zoom. Prefer row-band highlighting: use `page.getTextContent()` items directly, transform each item with `pdfjsLib.Util.transform(viewport.transform, item.transform)`, group items into invoice-line bands by nearby Y coordinate, match the normalized full line against strong terms, and paint a lightweight `.pw-row-highlight` overlay across that row. This is more useful to operators (“which row?”) and more stable under zoom than glyph/span decoration.
- Be ruthless about weak anchors. Single alphabetic words like `natural`, `fresh`, `organic`, `case`, or short vendor fragments are garbage for line-item PDFs; they match unrelated rows before the intended row. Keep multi-word item phrases and numeric/item-code/date-shaped anchors, sort terms longest-first, and ignore single alphabetic words unless there is no better UI intent. If a row should highlight `PACKER AVOCADO HASS FRESH #2`, a term like `natural` must never be allowed to win.
- When appending known restaurant/vendor lists, keep row-specific anchors first, then all restaurant names, then vendor aliases. Verify `serializeHighlightTerms()` does not silently cap the list too low; a cap like 10 terms will discard most vendor names and make the UI look broken even though the page built params.
- If an iframe/image preview URL changes while the same React component instance stays mounted, key the `<iframe>`/`<img>` by `url` so stale PDF viewer state/highlights do not remain while switching selected rows.
- The preview pane itself needs a real scroll viewport. Avoid `min-h-[65vh]` on the iframe/frame in sticky sidebars: min-height lets the pane grow/clamp offscreen. Use a fixed viewport-relative height (`h-[90vh]` for a shared default where appropriate, or a page-specific `h-[calc(100vh-5rem)]` / larger), `min-h-0`, and let the iframe/PDF document scroll internally so the operator can reach the whole invoice. If the user complains the pane/window is tiny, do not nibble with small 5–10vh tweaks — make a decisive layout change.
- For `/purchases/review/invoices`, do NOT use a `fixed`/high-z preview overlay that sits outside normal page flow. It can overlap the app shell and fight the route layout. Prefer a real desktop 50/50 grid: left queue in `minmax(0,1fr)`, right preview in `minmax(0,1fr)`, `min-w-0` on both columns, sticky right pane with `h-[calc(100vh-3rem)]`, and iframe frame overrides like `!h-full !min-h-0`. This keeps the PDF completely inside one half top-to-bottom.
- Wide/landscape PDFs need PDF.js fit-to-pane scaling, not just a bigger iframe or horizontal scroll. In `pdfHighlightViewer`, compute `baseViewport = page.getViewport({ scale: 1 })`, `availableWidth = root.clientWidth - padding`, `scale = Math.min(1.5, availableWidth / baseViewport.width)`, then render with that scale. Also set the served viewer document to `overflow-x:hidden` and `#pw-pdf{box-sizing:border-box;width:100%;...}` so wide invoices shrink to the pane. If horizontal overflow is hidden, left-align rendered pages (`align-items:flex-start` / `align-self:flex-start`) rather than centering them; centering a nearly-fit page makes one side disappear even when the opposite side looks fine. Pin this with a utility test that the rendered viewer HTML contains the fit-width expression and no horizontal overflow.
- Add/keep unit tests for the server response contract:
  - no highlight terms still returns PDF.js HTML for small PDFs
  - unsafe terms are dropped but PDF.js still loads
  - large PDFs stream raw bytes

## What not to claim
- Do not tell the user "highlights are broken" just because the viewer has no marks. First distinguish:
  - no `highlight=` params
  - empty/stale data anchors
  - text not present in PDF extraction
  - brittle text-layer matcher
- Do not call a browser/native PDF fallback acceptable for the inline invoice review pane unless the PDF exceeds the inline cap.
