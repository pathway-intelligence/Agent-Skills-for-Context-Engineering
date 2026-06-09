# Pathway invoice preview pane hardening and layout lessons

Session-derived details for inline invoice preview work across `/purchases/review/invoices`, `/issues`, and purchase SKU drawers.

## shadCN SheetContent two-pane trap

`src/components/ui/sheet.jsx` sets `SheetContent` to `flex flex-col` by default. Adding only `flex` or widening to `sm:max-w-6xl` is NOT enough for desktop side-by-side invoice previews. The invoice pane will stack underneath the issue/form content and look hidden below the card.

For `/issues` drawers that attach an invoice preview, explicitly set the sheet direction and heights:

```jsx
<SheetContent
  side="right"
  className={cn(
    "flex h-full w-full flex-col gap-0 overflow-hidden p-0 sm:flex-row",
    desktopInvoicePreviewVisible ? "sm:max-w-6xl" : "sm:max-w-xl"
  )}
>
  <div className="flex h-full min-w-0 flex-1 flex-col sm:w-[28rem] sm:flex-none">...</div>
  <aside className="hidden h-full min-w-0 flex-1 border-l bg-gray-50/70 p-3 sm:flex sm:flex-col">...</aside>
</SheetContent>
```

## Iframe sandboxing

Invoice attachments can include vendor HTML. Do not embed them in an unsandboxed iframe. Also do not use the dangerous same-origin script combo for same-origin invoice routes:

```jsx
sandbox="allow-scripts allow-popups"
```

Avoid `allow-same-origin allow-scripts` unless there is a very deliberate, reviewed reason; for same-origin invoices it preserves script access to app origin semantics and weakens the isolation the sandbox was meant to add. Pair sandboxing with URL hardening in `InvoicePreviewPane`: only same-origin app routes / safe http(s) URLs should be accepted; reject `javascript:`, `data:`, protocol-relative, and cross-origin preview URLs.

## Wonky PDF text layers: use row bands, not glyph/span highlights

Sysco and similar generated PDFs often have a text layer that is selectable but poorly aligned with the rendered canvas. Styling transparent `textLayer span`s produces boxes in the wrong place, or boxes that drift as zoom re-renders.

Better operator UX for these invoices: use pdf.js text content to group text items by Y coordinate into invoice-line rows, match strong row identity terms against the normalized full row text, and paint a lightweight full-row overlay (`.pw-row-highlight`) across that row. The goal is not pixel-perfect glyph decoration; it is catching the operator's eye on the right line.

Also filter weak anchors before matching:
- discard single alphabetic words like `natural`, `fresh`, `organic`;
- keep multi-word phrases and numeric/item-code/date-shaped anchors;
- sort normalized terms longest-first so full product names beat fragments.

## JSON invoice attachments

JSON attachments should always render as HTML inside the preview pane. If parsing succeeds, show scalar fields plus nested object `<pre>` blocks and array/table sections. If parsing fails, render escaped raw text in an HTML `<pre>` instead of falling through to raw JSON/browser behavior, which can appear blank in an iframe.

## `/issues` virtual purchase/invoice batching

`/purchases/review/invoices` shows a bounded review queue rather than dumping every item at once. Mirror that in `/issues` for the relevant virtual purchase/invoice intake rows only:

- keep real DB-backed issues on their existing server paging / `Load more` flow;
- page virtual purchase/invoice issues client-side at the same small batch size (10);
- reset the virtual page on restaurant scope, search, or view changes;
- use the shared `Pagination` component.

The `usePurchaseIssues` hook already streams expensive unmatched product fetches by vendor batches. The additional `/issues` batching is UI batching of virtual issue cards, not a replacement for that fetch batching.
