---
name: patty-chat-artifacts
description: Use when designing, debugging, or explaining Patty/Hermes chat artifacts, generated report/file delivery, create_artifact behavior, Supabase Storage handoff, or mobile/web artifact rendering.
version: 1.0.0
metadata:
  hermes:
    tags: [patty, artifacts, reports, files, supabase, mobile-chat, web-chat]
---

# Patty Chat Artifacts

## When to use

Use this skill for Patty-generated deliverables in chat:

- reports, recaps, audits, recommendations, implementation plans, polished analyses
- generated Markdown, HTML, tables, code, PDFs, or other files
- `create_artifact`, `PATTY_ARTIFACT_EVENT`, artifact cards, artifact panels, or artifact stream parsing
- Supabase Storage upload/signing for local VM files
- bugs where mobile/web chat shows raw paths, raw marker JSON, missing files, dead links, or no artifact chip

## Core rule

Generated work should be delivered as chat artifacts, not raw prose dumps, `MEDIA:/tmp` paths, VM-local paths, signed URLs pasted into prose, or email side-channels unless the user explicitly asks for email.

Decision tree:

1. Normal short factual answer, not a report/analysis/deliverable:
   - Reply as normal text.

2. Short/simple report-style output or analysis:
   - Call `create_artifact` with `kind: "markdown"`, a clear title, and concise Markdown `content`.
   - Emit the returned `PATTY_ARTIFACT_EVENT: ...` line exactly.
   - Add at most one short explanatory sentence.

3. Substantial, polished, or customer-facing report:
   - Use the Patty PDF report flow to generate a real PDF.
   - Save the finished PDF to an absolute path under `/workspace/` when possible.
   - Call `create_artifact` with `kind: "file"`, `title`, and `path` set to the exact path the generator printed.
   - Emit the returned `PATTY_ARTIFACT_EVENT: ...` line exactly.

4. Existing remote file URL:
   - Use `create_artifact(kind: "file", url: "https://...", title: ...)`.

5. Existing VM-local file path:
   - Never expose the path to the user.
   - Pass it as `path` to `create_artifact`; the tool must upload the bytes to business-scoped Supabase Storage and return a signed/fetchable artifact URL.

## `create_artifact` contract

`create_artifact` is an artifact packaging and delivery tool. It is not the report generator and not the renderer.

It normalizes inline content or uploaded files into an artifact payload and returns a marker line:

```text
PATTY_ARTIFACT_EVENT: {"type":"artifact","artifact":{...}}
```

The chat adapter parses that marker into a structured artifact event for web/mobile clients. Patty should not hand-write marker JSON; let the tool mint it, especially for files, because only the tool can upload local bytes and produce a real fetchable URL.

Allowed `kind` values are typically: `html`, `markdown`, `table`, `file`, `code`, and `report`.

## Local file delivery

A local path like `/tmp/report.pdf` or `/workspace/report.pdf` is not a URL. Chat clients cannot open it.

For generated local files:

1. Generate the file.
2. Verify the generator completed and printed the absolute path.
3. Call `create_artifact(kind:"file", title:"...", path:"/absolute/file")`.
4. Use the returned artifact marker in the final response.

The tool should upload to business-scoped Supabase Storage using a path shaped like:

```text
bucket: patty-workspaces
path: businesses/{business_id}/business/mobile-chat-attachments/vm-shared/{uuid}--{safe_filename}
```

Then it creates a signed URL and includes it in the artifact payload.

## Debugging checklist

When artifact delivery fails, isolate the stage. Do not guess from generic “failed to reach” symptoms.

Inspect/add structured logs around:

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

Business-safe fields to log:

- `business_id`
- bucket
- storage path
- filename
- MIME type
- size
- options keys, not secret values

Never log service-role keys, bearer tokens, signed URL values, or full user data.

## Client/runtime pitfalls

- If raw `PATTY_ARTIFACT_EVENT: {...}` appears in a mobile bubble or working notes, treat it as a stream/runtime parsing leak. Patch the client/runtime to parse markers from token deltas and final output, hide incomplete marker JSON while it streams, dedupe artifact chips, and strip the marker from visible prose.
- If the user sees `/tmp/...`, `/workspace/...`, `/var/data/...`, or `MEDIA:/...`, Patty skipped the artifact upload path.
- If the artifact chip exists but cannot open, inspect Supabase upload/signing logs and fetchability; do not confuse this with chat transport reachability.

## References

- `references/create-artifact-contract.md` — condensed contract and implementation notes for Patty `create_artifact`, local file upload, path resolution, and marker handling.
