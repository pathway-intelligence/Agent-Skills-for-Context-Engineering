# Patty create_artifact Contract

Use this as the durable reference for Patty chat artifact delivery behavior discovered while reviewing the artifact-events work.

## What `create_artifact` is

`create_artifact` is an artifact packaging and delivery tool, not a renderer and not a PDF generator.

It turns Patty-generated work into a structured artifact event that web/mobile chat can render:

```text
Patty generated content/file
-> create_artifact normalizes and optionally uploads it
-> tool returns `PATTY_ARTIFACT_EVENT: {json}`
-> Patty emits that marker exactly
-> `/api/patty/chat` parses it into `{type:"artifact", artifact:{...}}`
-> web/mobile renders an artifact panel/card/file
```

## Accepted artifact shapes

Allowed `kind` values:

- `html`
- `markdown`
- `table`
- `file`
- `code`
- `report`

Required:

- `title`
- either inline `content`, an HTTP(S) `url`, or a local `path` for files

Optional metadata:

- `mime_type`
- `filename`
- `language`
- `description`

## Local files must use `path`, not visible prose

A local file path like `/tmp/report.pdf` or `/workspace/report.pdf` is not usable by mobile/web chat. Pass local files to `create_artifact(kind:"file", path:"/absolute/file.pdf")`.

The tool uploads the file bytes to Supabase Storage and returns a real signed URL in the artifact payload. Do not expose raw VM paths, `MEDIA:/...`, or signed URLs directly in normal chat prose.

If the model mistakenly passes a local path as `url`, the compat tool treats it as `path` and uploads it. Still prefer the correct `path` argument.

## Storage behavior for local files

The tool enforces:

- `PATTY_BUSINESS_ID` must be set
- file must exist and be non-empty
- file must be at or below the configured max size
- filename is normalized before storage
- Supabase upload uses no-upsert semantics where supported
- signed URL is created after upload

Default bucket and path shape:

```text
bucket: patty-workspaces
path: businesses/{business_id}/business/mobile-chat-attachments/vm-shared/{uuid}--{safe_filename}
```

The `vm-shared` location is intentionally outside session-specific mobile attachment paths; the chat gateway can mirror the artifact into the active conversation/session.

## Path resolution safety net

When a provided path does not exist, the implementation resolves by basename in common generated-file locations before failing:

- exact provided path
- `/workspace/{filename}`
- `/tmp/{filename}`
- newest `/tmp/hermes_exec_*/{filename}`

This saves delivery when a script saved a file in `/workspace` but the agent guessed `/tmp`, or vice versa. Do not rely on guessing; pass the exact printed path whenever possible.

## Tool response contract

The tool returns text instructing Patty to emit exactly one marker line:

```text
PATTY_ARTIFACT_EVENT: {"type":"artifact","artifact":{...}}
```

Final visible response should be at most one short sentence after the marker, e.g. “I generated the report and attached it above.”

Never hand-write marker JSON. Let `create_artifact` mint the event, especially for files, because only the tool can upload local bytes and produce the real fetchable URL.

## Report generation pattern

- Short/simple report-style output: `create_artifact(kind:"markdown", title:"...", content:"...")`.
- Inline HTML/table/code: use the matching kind with inline content if the payload is reasonably sized.
- Polished/customer-facing PDF: generate the PDF first, save it under `/workspace/` when possible, then call `create_artifact(kind:"file", title:"...", path:"/workspace/report.pdf")`.
- If the user explicitly asks for a PDF, generate a real PDF; do not substitute a Markdown artifact.

## Common failure modes

- Raw `PATTY_ARTIFACT_EVENT` appears in chat: client/runtime parsing leak; patch stream/final-output parsing and strip marker from visible prose.
- User sees `/tmp/...` or `/workspace/...`: agent skipped artifact upload; call `create_artifact(path=...)`.
- Artifact card cannot open: inspect artifact upload/signing logs, not just chat transport logs.
- Local path missing: use the exact path printed by the generator; fallback basename resolution is a rescue net, not the normal path.
