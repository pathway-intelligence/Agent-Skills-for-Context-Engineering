# Invoice preview layout + Next dev cache rot

Use this when working on Pathway invoice preview panes in `/purchases/review/invoices`, `/issues` issue detail drawers, or `/issues` invoice-resolve/page-attachment drawers.

## First: identify the exact pane
There are multiple invoice preview kitchens and fixes do not transfer automatically:
- `/purchases/review/invoices` main review page: card/form list plus a side preview pane.
- `/issues` `IssueDetailDrawer`: normal persisted SKU issue detail.
- `/issues` `IssueInvoiceResolveDrawer`: virtual/page-attachment invoice resolve flow.

Before patching, match the user's screenshot/URL to the exact component. If they complain about page attachment view, do not stop after changing the normal issue detail drawer.

## Durable `/purchases/review/invoices` layout pattern
The invoice pane must fit one half of the visible page from top to bottom. Avoid sticky sidebars with independent viewport math that overlap page chrome or shove the preview below the form.

Use this shape:
- `main`: bounded viewport column, e.g. `flex h-[calc(100dvh-4rem)] w-full flex-col overflow-hidden p-6`.
- Header/filters: `shrink-0`.
- Two-column wrapper: `grid min-h-0 flex-1 gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] md:items-stretch md:overflow-hidden`.
- Left section: `flex min-h-0 min-w-0 flex-col`; only the card list scrolls internally (`h-full overflow-y-auto`).
- Right aside: `hidden min-h-0 min-w-0 md:block` with `InvoicePreviewPane` set to fill (`h-full max-h-full`, `bodyClassName="min-h-0 flex-1"`, `frameClassName="!h-full !min-h-0"`).
- Use `md` rather than only `lg` if the user expects a half-page pane on laptop widths.

## HTML/email attachments are not PDF attachments
`body.html` email attachments often contain fixed-width email tables/images. Even a correctly sized React pane can look broken if the served HTML creates horizontal overflow inside the iframe.

Serve HTML attachments through `createInvoiceAttachmentResponse` with injected fit CSS even when there are no highlight terms:
- viewport meta
- `box-sizing:border-box`
- `html,body{max-width:100%;overflow-x:hidden}`
- `img,svg,canvas,video,iframe,table,pre,blockquote{max-width:100%}`
- `pre,code{white-space:pre-wrap;word-break:break-word}`
- `p,div,span,a,td,th,li{overflow-wrap:anywhere}`

Pin it with a utility regression test that a wide `body.html` response receives the pane-fit style and preserves the original invoice body.

## Verification sequence
1. Run targeted lint for changed files.
2. Run targeted utility tests for attachment response changes.
3. Run `npm run build`. If a same-worktree `next dev` server is running and the build hangs or pollutes `.next`, kill only that same-worktree dev process first.
4. Restart the same-worktree dev server cleanly and `curl` the exact route for HTTP 200.

## Cache rot symptom after build/dev mixing
Symptom:
`ENOENT: no such file or directory, open '.../.next/server/app/<route>/page/app-build-manifest.json'`

Treat this as Next/Turbopack cache rot, not proof the route is broken:
1. Kill only the affected same-worktree `next dev`/`next-server` processes.
2. `rm -rf my-app/.next` from the worktree app directory.
3. Restart dev on the intended port.
4. Verify the named route with curl before reporting back.

If the user asks "is it running somewhere?", check actual listening ports and process cwd/command. Do not answer from memory; multiple Pathway worktrees often have several Next servers alive at once.