# Invoice/email clickthrough debugging

Use this when a Pathway/Patty/Hermes browser task needs to click a vendor email button such as Terrasoul "View your order" and the obvious invoice/PDF route looks broken.

## Root lesson

The hard part is often not Browserbase stealth. It is locating the original clickable artifact.

A production review URL like:

```text
/api/pipeline-review/jobs/<jobId>/attachment-url
```

may be authenticated by the Pathway app. A fresh Browserbase cloud session usually does not inherit the user's Pathway login cookies, so opening that URL directly can return `401 {"error":"Authentication required"}`. That is app auth/session propagation, not vendor bot detection.

Separately, the Supabase `invoice` bucket may contain objects named `*.pdf` with `application/pdf` metadata that are not useful clickable PDFs. Observed cases include:

- actual non-readable scanned PDFs
- JPEG bytes mislabeled as `.pdf`
- raw email/plain-text-ish bodies named `.pdf`
- link text such as "View your order" with the original `href` stripped

## Debugging sequence

1. Start from the Pathway job id, not the downloaded invoice filename.
2. Query `public.jobs` for `id`, `business_id`, `distributor_name`, `manifest_path`, `from_address`, `metadata`, and error/status fields.
3. If `manifest_path` points to `email-attachments/<hash>/body.html`, fetch that object from Supabase Storage bucket `artifacts`.
4. Also fetch sibling files such as `links.txt` and `manifest.json` when present.
5. Extract anchors from `body.html` and map link text to hrefs (`View your order`, `Visit our store`, tracking links, invoice download links).
6. Open the resolved vendor href directly in Browserbase/Hermes browser automation.
7. Only after the vendor href is reached should you diagnose stealth/proxy/CAPTCHA/login issues.

## Verification commands/patterns

Use dynamic env parsing to avoid leaking or corrupting secret values. Do not print keys.

SQL shape:

```sql
select id, distributor_name, manifest_path, from_address, status, last_error_message, metadata
from public.jobs
where id = '<job-id>';
```

Storage mapping:

```text
jobs.manifest_path = email-attachments/<hash>/body.html
bucket = artifacts
objects to inspect:
  email-attachments/<hash>/body.html
  email-attachments/<hash>/links.txt
  email-attachments/<hash>/manifest.json
```

Artifact sanity checks:

```bash
file /tmp/object
pdfinfo /tmp/object || true
pdftotext -layout /tmp/object /tmp/object.txt || true
strings -n 3 /tmp/object | grep -Ei 'View your order|https?://|/URI|Annots|button' || true
```

Interpretation:

- `file` says `Unicode text` or `HTML` for a `.pdf` path: do not use PDF annotation tooling; parse HTML/text instead.
- `pdfinfo` xref/trailer errors: object is not a valid PDF regardless of filename/metadata.
- Text contains `View your order` but no `href`/URL: the click target was stripped; go back to `artifacts/.../body.html` or `links.txt`.
- Browserbase gets 401 from the Pathway Vercel route: authenticate Browserbase to Pathway or resolve href server-side before launching browser automation.
- Browserbase reaches Shopify/vendor order page without CAPTCHA: stealth was not the blocker for that case.

## Terrasoul pattern

Terrasoul emails are Shopify notifications. The raw HTML `View your order` href often starts as a `https://foodservice.terrasoul.com/_t/c/v3/...` tracking URL and redirects to a Shopify account order URL like:

```text
https://shopify.com/<shop-id>/account/orders/<token>?buyer_token_attempted=1&locale=en-US
```

Successful browser verification should see order details such as fulfillment status, product thumbnails, order summary, tracking link, and possibly a "Buy again" button.

## Durable fix shape

For production automation, prefer a backend resolver over visual clicking through the Pathway attachment page:

1. Authorize the user/job tenant in the app backend.
2. Load `jobs.manifest_path`.
3. If it is an email HTML artifact, extract safe allowed vendor links by anchor text and domain allowlist.
4. Return or enqueue the direct vendor href for Browserbase.
5. Preserve raw HTML artifacts; do not replace them with link-stripped fake PDFs when a later browser task may need clickthroughs.
