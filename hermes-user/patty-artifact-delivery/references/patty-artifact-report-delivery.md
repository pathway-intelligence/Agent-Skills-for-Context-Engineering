# Patty artifact/report delivery session notes

## Report routing

For Patty-generated reports and analyses, the artifact tool should be the delivery surface, not raw assistant prose.

- Normal short factual answer: reply as text.
- Short/simple report-style output: create a Markdown artifact (`kind: "markdown"`) so it renders in chat and is stored as a file-like artifact.
- Substantial/polished/customer-facing report: use the Patty PDF report skill, generate a PDF under `/tmp`, then call `create_artifact(kind: "file", path: "/tmp/...")`.
- Never expose `MEDIA:/tmp`, `/tmp`, `/var/data`, signed URLs, or upload plumbing as normal chat text.

## Supabase Storage handoff

Supabase Storage is object storage, not a real folder. Do not FUSE-mount it for Patty artifacts. Upload create-only objects under a business-scoped prefix, then return a signed/fetchable URL.

Known-good path shape:

```text
bucket: patty-workspaces
path: businesses/{business_id}/business/mobile-chat-attachments/vm-shared/{uuid}--{safe_filename}
```

Upload code should accept the practical env aliases used across Patty deployments:

- `SUPABASE_URL` or `NEXT_PUBLIC_SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY` or `SUPABASE_SERVICE_KEY` or `SUPABASE_KEY`
- `PATTY_WORKSPACE_BUCKET` defaulting to `patty-workspaces`

## Logging pattern

Add structured logs at each stage so a future “file failed” report tells us where it died:

- `artifact_upload_config_missing`
- `artifact_upload_file_missing`
- `artifact_upload_file_empty`
- `artifact_upload_file_too_large`
- `artifact_upload_start`
- `artifact_upload_failed`
- `artifact_upload_success`
- `artifact_signed_url_failed`
- `artifact_signed_url_missing`
- `artifact_signed_url_success`

Include business-safe context only: `business_id`, bucket, storage path, filename, MIME type, size, options keys. Never log service role keys, bearer tokens, signed URLs, or raw user data.

## Deployed smoke test pattern

From inside the deployed container, create a small temp file, call `upload_artifact_file(path)`, then fetch the returned signed URL and confirm HTTP 200 plus expected body. This proves Supabase upload and signed URL delivery, separate from VM chat transport.
