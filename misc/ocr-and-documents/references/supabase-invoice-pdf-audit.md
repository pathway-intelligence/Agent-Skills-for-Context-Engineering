# Supabase invoice bucket PDF readability audit

Use this when asked to find PDFs in a Supabase Storage invoice bucket that have no extractable/readable text, or when invoice ingestion appears to contain scanned/image-only files.

## Durable pattern

1. Load Supabase credentials from `.env` dynamically without printing secret values.
   - Split each line on the first `=` and match key names; never print token values.
   - Useful keys usually include `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` or `SUPABASE_KEY`, and optionally `SUPABASE_DB_URL`.
2. Prefer querying Postgres `storage.objects` over recursively listing Storage via REST when you need candidates at scale.
   - Recursive Storage listing can be slow for deeply nested invoice paths.
   - `storage.objects` gives object path, metadata mimetype, size, and created_at directly.
3. Candidate query shape:

```sql
select name, metadata->>'mimetype' as mime, metadata->>'size' as size, created_at
from storage.objects
where bucket_id = 'invoice'
  and ((metadata->>'mimetype') ilike '%pdf%' or name ilike '%.pdf')
order by created_at desc
limit 100;
```

For likely scans, order by size descending and sample larger files:

```sql
select name, (metadata->>'size')::bigint as size, created_at
from storage.objects
where bucket_id = 'invoice'
  and ((metadata->>'mimetype') ilike '%pdf%' or name ilike '%.pdf')
order by (metadata->>'size')::bigint desc nulls last
limit 600;
```

4. Download objects with Storage REST using service-role auth:

```python
import urllib.parse, urllib.request
object_url = supabase_url.rstrip('/') + '/storage/v1/object/invoice/' + urllib.parse.quote(object_name, safe='/')
req = urllib.request.Request(object_url, headers={
    'apikey': service_key,
    'Authorization': 'Bearer ' + service_key,
})
```

5. First verify file type with `file -b <local>`.
   - Some invoice objects can have `.pdf` names / `application/pdf` metadata but actually be JPEGs.
   - Treat those as a separate ingestion/storage hygiene issue, not as valid PDF text-extraction failures.
6. For valid PDFs, run:

```bash
pdftotext -layout file.pdf file.txt
pdfinfo file.pdf
```

Classify as non-readable/scanned if:
   - `file` reports a real PDF,
   - `pdfinfo` can identify pages,
   - `pdftotext` returns successfully but extracted text has near-zero alphanumeric content (e.g. `<80` chars), or compact whitespace-stripped text is near empty.

7. Report the bucket, object path, size, created_at, file type, page count, extraction counts, and local downloaded path. If mismatched JPEGs are discovered, report one example separately as mislabeled media.

## Pitfalls

- Do not call a mislabeled JPEG a PDF with unreadable text. Verify magic bytes / `file` first.
- Do not dump env values or service keys into output. Print key names only if needed.
- Storage REST recursive listing of nested invoice folders can time out; switch to `storage.objects` SQL for candidate discovery.
- A true scanned PDF may be perfectly valid while `pdftotext` extracts only a form-feed (`\f`) or no alphanumeric characters. That is the target case for OCR/marker-style processing.
