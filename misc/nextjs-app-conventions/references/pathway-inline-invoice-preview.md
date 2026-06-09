# Pathway inline invoice preview convention

Use this when changing invoice viewing/review flows in `pathway-web/my-app`, especially `/issues` and `/purchases/review/invoices`.

## Product rule

For operator workflows, "View invoice" should mean inline preview first, not navigation away from the current workflow. Opening in a new tab is a secondary fallback action.

Why: invoice review is a compare-and-correct task. Operators need the source invoice image/PDF visible beside the fields, issue evidence, or actions they are working through. A new tab breaks context and slows review.

## Existing code seams

- `/issues` renders `IssuesHub` from `src/components/issues/issues-hub.jsx`.
  - The selected issue uses a right-side `Sheet` for detail.
  - That sheet currently owns the issue metadata, evidence, linked artifacts, and status actions.
  - If an issue has an invoice/review-job attachment, prefer turning the sheet into a two-pane inspection surface on wide screens:
    - left pane: issue details/actions
    - right pane: invoice preview
    - mobile: full-width sheet or nested preview drawer

- `/purchases/review/invoices` is `src/app/purchases/review/invoices/page.jsx`.
  - It maps review jobs through `src/components/InvoiceCard.jsx`.
  - `InvoiceCard` currently resolves `/api/pipeline-review/jobs/{jobId}/attachment-url` and opens it via `window.open(...)`.
  - Replace or supplement that with a selected invoice preview state so the list remains on-page.

- The shared invoice preview surface should use `src/components/invoice-preview-pane.jsx` plus the existing attachment routes.
  - It fetches/renders `/api/pipeline-review/jobs/{jobId}/attachment-url` or `/api/purchases/invoice-url?...` inline.
  - Images can render directly with `<img>`.
  - PDFs must NOT be treated as raw browser PDF iframes. Preserve Pathway's server-served PDF.js viewer/highlight path in `src/utils/invoice-attachment-response.js` (`createInvoiceAttachmentResponse` returns HTML containing pdfjs-dist for normal-sized PDFs). This is what keeps invoice highlighting and avoids Chrome's default PDF chrome.
  - Reuse this behavior rather than inventing a second preview model.

## Recommended layouts

### `/issues`

When an issue has an invoice attachment, expand the detail sheet into a connected two-pane surface on large screens:

- Sheet width: larger than the current `sm:max-w-2xl`, e.g. enough for detail + preview.
- Left pane: existing issue detail sections and footer actions.
- Right pane: sticky invoice preview with simple header:
  - filename/source label
  - "Open in new tab" fallback
  - loading/error states
- Keep the issue row/list behind the sheet; do not navigate away.

### `/purchases/review/invoices`

Use selected-review-job state:

- Left: invoice queue and fields.
- Right: sticky preview pane for the selected/expanded invoice.
- Clicking "View invoice" or expanding a card sets the selected job.
- Keep filters/pagination intact.
- On small screens, use a drawer/modal-style preview because a side pane will be cramped.

Avoid opening a new tab as the primary action. Avoid making every card embed a full preview by default; that creates a heavy, noisy page. One selected preview pane is cleaner.

## Implementation notes

## Implementation notes

- Preserve the existing attachment endpoint: `/api/pipeline-review/jobs/{jobId}/attachment-url`.
- If inline previewing these same-origin attachment endpoints, middleware security headers must allow them to be framed by the app: use `X-Frame-Options: SAMEORIGIN` only for the invoice attachment routes (`/api/pipeline-review/jobs/*/attachment-url` and `/api/purchases/invoice-url`), while keeping normal app pages on `DENY`.
- Add explicit loading and error states for preview fetches; do not flash "Preview not available" before the selected job has loaded.
- Keep `window.open` only as a secondary "Open in new tab" affordance.
- Stop propagation for preview buttons inside clickable table/card rows.
- Prefer a shared small `InvoicePreviewPane` component if both `/issues` and `/purchases/review/invoices` need the same PDF/image rendering.
- Do not add decorative badges or duplicate CTAs. Keep it functional: preview, open fallback, close/collapse if needed.

## PDF.js preservation pitfall

Do not "fix" invoice preview by iframing raw PDFs. The attachment routes call `createInvoiceAttachmentResponse(...)`, which owns HTML/PDF/text/image response behavior. For PDFs, Pathway's expected behavior is the PDF.js HTML viewer with optional `highlight=` terms — not Chrome's default PDF viewer. A subtle regression happens when the server only emits the PDF.js HTML document if highlight terms exist; generic review pages usually have no highlight terms, so they fall back to `Content-Type: application/pdf` and lose the PDF.js viewer. Pin the contract with tests in `tests/utils/invoice-attachment-response.test.js`: normal-sized PDFs should return `text/html` containing `cdn.jsdelivr.net/npm/pdfjs-dist` even when `highlight: []`; highlighted PDFs should still embed the sanitized terms; very large PDFs may still stream raw bytes under the size cap rule.
- If an iframe preview logs `Refused to display ... because it set 'X-Frame-Options' to 'deny'`, do not chase PostHog/noise or rewrite the preview. Root cause is usually Pathway middleware stamping `X-Frame-Options: DENY` on API attachment responses. Keep normal pages at `DENY`, but allow only same-origin invoice preview endpoints (`/api/pipeline-review/jobs/*/attachment-url` and `/api/purchases/invoice-url`) to return `SAMEORIGIN`. Pass the `request` into every `addSecurityHeaders(...)` return path, including auth/error branches, otherwise unauthenticated probes can still show `DENY` and mislead verification.
- For `/purchases/review/invoices`, avoid wrapping the whole workspace in a `Card` inside a constrained container. Use the page width (`main`/plain content) so the invoice queue and preview pane breathe. Keep individual invoice rows/cards if useful, but do not put the entire review surface inside another card.
- In the inline review row, use an explicit grid for Distributor / Restaurant / Invoice Date instead of a flex row with tiny minimums. Combobox trigger text needs `min-w-0 flex-1 text-left truncate`, and if a clear `X` is absolutely positioned inside the trigger, reserve right padding (e.g. `pr-14`) so selected text truncates before the X instead of overlapping it.


## Verification

If the inline pane renders an `<iframe>` and Chrome logs `Refused to display ... in a frame because it set 'X-Frame-Options' to 'deny'`, the preview target is being blocked by Pathway middleware, not by the React pane. `src/middleware.js` sets `X-Frame-Options: DENY` globally. For invoice preview API routes embedded by the same app origin, selectively return `SAMEORIGIN` instead of broadening page framing globally. Known preview routes:

- `/api/pipeline-review/jobs/{jobId}/attachment-url` — primary `/purchases/review/invoices` preview target.
- `/api/purchases/invoice-url` — invoice evidence paths used by issue/Patty-linked flows.

Implementation pattern: add a `canEmbedSameOrigin(pathname)` helper in middleware, make `addSecurityHeaders(response, request)` choose `SAMEORIGIN` only for those routes, and pass `request` through every `addSecurityHeaders(...)` return path, including auth/error responses. After editing middleware, restart the active Next dev server; hot reload is not enough. Verify with `curl -I` that the preview API route returns `x-frame-options: SAMEORIGIN` while normal pages still return `DENY`.

## Verification

- Run lint/build from `my-app`.
- For UI verification, use Playwright/browser when available because these are client components.
- Test both PDF and image attachment URLs.
- Test wide and narrow viewport behavior.
- Confirm the primary workflow remains on-page and the new-tab behavior is secondary only.
- For iframe previews, verify response headers on the actual active port/worktree: preview API routes should be `SAMEORIGIN`; normal app pages should remain `DENY`.


- `/api/pipeline-review/jobs/{jobId}/attachment-url`
- `/api/purchases/invoice-url`

Those should return `X-Frame-Options: SAMEORIGIN`; all ordinary app pages should keep `DENY`. Important: middleware has many early returns (rate limit, auth failures, CSRF, bearer auth, fallback). Pass the `request` into every `addSecurityHeaders(response, request)` path, not just the happy API context path, or header verification against a 401/404 attachment URL will still show `DENY` and the pane will remain raw.

## Verification

- Run lint/build from `my-app`.
- For UI verification, use Playwright/browser when available because these are client components.
- Test both PDF and image attachment URLs.
- Test wide and narrow viewport behavior.
- Confirm the primary workflow remains on-page and the new-tab behavior is secondary only.
- Verify headers with a production start smoke, because this is middleware behavior:
  - `curl -I http://localhost:<port>/api/pipeline-review/jobs/<uuid>/attachment-url` should include `x-frame-options: SAMEORIGIN`.
  - `curl -I 'http://localhost:<port>/api/purchases/invoice-url?path=dummy.html'` should include `x-frame-options: SAMEORIGIN`.
  - `curl -I http://localhost:<port>/issues` should still include `x-frame-options: DENY`.
