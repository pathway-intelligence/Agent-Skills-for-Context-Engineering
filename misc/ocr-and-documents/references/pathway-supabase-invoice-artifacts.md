# Pathway Supabase invoice artifacts: PDFs, fake PDFs, and clickable email buttons

Use this reference when investigating Pathway invoice objects where the user asks for non-readable PDFs, clickable invoice/order buttons, or Terrasoul/Shopify "View your order" links.

## Core lesson

Do not assume an object with `.pdf` extension or `application/pdf` metadata is a real PDF. In the Pathway invoice pipeline, some invoice-bucket objects are:

- real image-only PDFs: valid PDF container, but `pdftotext` extracts 0 alphanumeric chars
- mislabeled JPEGs: `.pdf` name and PDF metadata, but `file` reports JPEG image data
- mislabeled email/html/plain-text artifacts: `.pdf` name but raw email-ish text containing visible labels such as "View your order"

For clickable buttons, the useful source is often not the invoice `.pdf` object at all. It may be the email HTML saved in the `artifacts` bucket under `email-attachments/<hash>/body.html`, with extracted links in `links.txt`.

## Investigation pattern

1. Locate the pipeline/job row if a Pathway review URL is provided.
   - The Vercel endpoint may require browser auth, but the job id can be looked up in Postgres.
   - For `/api/pipeline-review/jobs/<job_id>/attachment-url`, inspect `public.jobs`.
   - Useful columns: `id`, `distributor_name`, `manifest_path`, `metadata`, `from_address`, `run_id`, `status`.

2. If `jobs.manifest_path` points to something like:
   - `email-attachments/<hash>/body.html`
   then check Supabase storage bucket `artifacts`, not bucket `invoice`.

3. Download related artifacts:
   - `artifacts/email-attachments/<hash>/body.html`
   - `artifacts/email-attachments/<hash>/links.txt`
   - `artifacts/email-attachments/<hash>/manifest.json`

4. Extract links from `body.html` and `links.txt`.
   - For Shopify/Terrasoul, the "View your order" button can be an `<a href="https://foodservice.terrasoul.com/_t/c/v3/...">` tracking URL.
   - Opening that URL may redirect to Shopify account/order pages such as `https://shopify.com/<shop_id>/account/orders/<token>?buyer_token_attempted=1&locale=en-US`.

5. Verify with a browser if the task is about clickability.
   - Opening the tracking URL should land on an order detail page if the buyer token is valid.
   - Browser accessibility tree may show order number, fulfillment status, product thumbnails, tracking links, and buttons such as "Buy again".

## Durable examples from one session

- Job id: `c9e10530-c7cd-42bc-a567-23d58307770d`
- Distributor: `Terrasoul Superfoods`
- Job manifest path: `email-attachments/19e93dec9b254282/body.html`
- Bucket: `artifacts`
- Related files:
  - `email-attachments/19e93dec9b254282/body.html`
  - `email-attachments/19e93dec9b254282/links.txt`
  - `email-attachments/19e93dec9b254282/manifest.json`
- The `body.html` contained a "View your order" button pointing to a `foodservice.terrasoul.com/_t/c/v3/...` URL, which redirected to a Shopify order page.

## Commands and checks

Validate an alleged PDF before treating it as one:

```bash
file "$path"
pdfinfo "$path"
pdftotext -layout "$path" /tmp/out.txt
python3 - <<'PY'
from pathlib import Path
text = Path('/tmp/out.txt').read_text(errors='ignore')
print(sum(ch.isalnum() for ch in text), len(''.join(text.split())))
PY
```

Search a downloaded email artifact for clickable links:

```bash
python3 - <<'PY'
from pathlib import Path
import re
raw = Path('body.html').read_text(errors='ignore')
for label in ['View your order', 'Download invoice', 'Track package']:
    print(label, label.lower() in raw.lower())
for url in re.findall(r'https?://[^\s"\'<>)]+' , raw):
    if any(k in url.lower() for k in ['terrasoul', 'shopify', 'order', 'invoice', 'track']):
        print(url)
PY
```

## Pitfalls

- A visible "View your order" string inside a `.pdf` object does not prove it is a PDF annotation. It may be stripped email text with the href removed.
- `strings` and `pdftotext` can show button labels but miss hrefs if the artifact is plaintext rather than full HTML.
- If the Pathway Vercel URL returns `Authentication required`, do not stop there; use the job id to locate `jobs.manifest_path` and inspect the Supabase artifact directly.
- Do not report "PDF button" until `file`/`pdfinfo` confirm a real PDF and a PDF annotation or embedded URL is found. Otherwise say "email HTML button" or "mislabeled artifact" precisely.
