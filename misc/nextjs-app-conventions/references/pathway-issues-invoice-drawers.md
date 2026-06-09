# Pathway `/issues` invoice preview drawers

Session lesson: `/issues` has multiple invoice-related drawer/link paths. If the user says the attached invoice pane is missing, first identify which one is open. Do not patch `/purchases/review/invoices` for an `/issues` complaint unless the user explicitly names that route.

## 1. Normal persisted issue detail drawer

Component:
- `src/components/issues/issue-detail-drawer.jsx`

Opening path:
- `IssuesHub` sets `selectedIssueId`, then renders `IssueDetailDrawer`.
- The drawer fetches `/api/issues/{id}`.

Invoice evidence source:
- API route: `src/app/api/issues/[id]/route.js`
- `attachCitedInvoice()` recovers `result_payload.prefetch_metadata.invoice_storage_path` by matching `prefetch_metadata.invoice_number` to `purchases_actual.invoice_number` within business scope.
- Client target builder reads `linked.review_job.result_payload.prefetch_metadata.invoice_storage_path` and uses `buildInvoiceLink(null, path)`.

UI shape:
- Desktop: attached side pane inside `SheetContent`.
- Small screens: inline `InvoicePreviewPane`.
- Preview visibility should reset per issue; do not persist hidden state in `sessionStorage`.

## 2. Virtual invoice / page-attachment resolve drawer

Component:
- `src/components/issues/issue-invoice-resolve-drawer.jsx`

Opening path:
- Virtual purchase/invoice issues bypass `IssueDetailDrawer` because they have no `/api/issues` row.
- `IssuesHub` sets `invoiceDrawerJob`, then renders `IssueInvoiceResolveDrawer`.

Invoice evidence source:
- The drawer receives the pipeline review `job` directly.
- Build the preview target from `job.id`:
  `/api/pipeline-review/jobs/${job.id}/attachment-url`
- Add conservative `highlight=` params from available job/email fields if useful.

## UI shape:
- Replace link-only `InvoiceCard` with attached `InvoicePreviewPane`.
- Desktop: right-side attached preview pane in the same Sheet.
- Small screens: inline preview above the resolve form.
- Keep the text/form and invoice evidence side-by-side on desktop. If the user asks for “txt and invoice side by side,” do NOT stack the preview below the form; make the left content column fixed-ish and let the preview take the remaining width.
- The full Sheet can be made horizontally resizable with a small left-edge drag handle wrapper around `SheetContent`: store a pixel width in state, compute width as `window.innerWidth - event.clientX`, clamp to a min width and max `vw`, temporarily set `document.body.style.cursor = "ew-resize"` and `userSelect = "none"`, and clean up pointer listeners on pointerup/unmount. Keep the default `sm:max-w-6xl` when the user says “like what it was before,” then only override width after the user drags.
- Moving the primary Submit higher in the invoice resolve drawer means put it inside the scrollable form block directly after the date field, not in the Sheet footer. Leave destructive/secondary actions like “Dismiss sender” in the footer.

## 3. Virtual unmatched-product / SKU resolve drawer

Component:
- `src/components/PurchaseSkuDrawer.jsx`

Opening path:
- Virtual `purchase_sku_link` issues bypass `IssueDetailDrawer`.
- `IssuesHub` sets `skuDrawerPurchase`, then renders `PurchaseSkuDrawer`.

Invoice evidence source:
- The purchase object may carry `job_id` and/or `invoice_storage_path`.
- Build the preview URL the same way the old "View invoice" link did:
  - preferred: `/api/pipeline-review/jobs/${purchase.job_id}/attachment-url`
  - fallback: `/api/purchases/invoice-url?path=${encodeURIComponent(purchase.invoice_storage_path)}`
- Preserve highlight query params from distributor item name, item code, and line cost.

UI shape:
- Any surface that says "View invoice" should show that invoice attached in the side panel by default, not only as a new-tab link.
- HTML, PDF, JSON, TXT, and image attachments should all go through `InvoicePreviewPane`; the server route normalizes rendering via `createInvoiceAttachmentResponse`.
- For `/issues`, keep the overall Sheet width stable unless explicitly asked. If resizing is requested, put the horizontal dragger BETWEEN the left text/form pane and right invoice pane, not on the outer Sheet edge.

## Debug checklist when the user says “I don’t see it”

1. Determine drawer path:
   - Normal persisted issue? `IssueDetailDrawer`.
   - Page attachment / virtual invoice resolve? `IssueInvoiceResolveDrawer`.
   - Unmatched product / SKU linking with `View invoice`? `PurchaseSkuDrawer`.
2. Confirm the route/component under test is the one being served by the active dev server/worktree/port.
3. If normal issue drawer: verify `/api/issues/{id}` returns `linked_artifacts.review_job.result_payload.prefetch_metadata.invoice_storage_path`.
4. If invoice resolve drawer: verify the `job` passed to the drawer has `id`, then iframe URL should be `/api/pipeline-review/jobs/{id}/attachment-url`.
5. If SKU resolve drawer: verify the purchase row has `job_id` or `invoice_storage_path`, then attach the same URL that powered the old `View invoice` link into `InvoicePreviewPane` by default.
6. Run targeted lint for the drawer component, then full `npm run build` for frontend PRs.
