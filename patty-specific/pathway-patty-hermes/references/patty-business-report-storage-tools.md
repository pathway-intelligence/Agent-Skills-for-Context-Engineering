# Patty business report storage tools

Use this when Patty needs to write or read documents that should appear in the Pathway `/reports` business archive.

## Decision boundary

Do not model this as a skill. A skill only teaches procedure; it cannot accurately perform scoped storage operations. For Patty report archive access, add or use Patty MCP tools because the operation needs:

- Patty's deployed `business_id` scope, not a user-supplied business id.
- Supabase service credentials from the Patty runtime.
- A hard storage prefix guard matching the web `/reports` page.
- Testable upload/fetch behavior.

Only consider a Hermes plugin later if the same Pathway storage capability should be available to non-Patty Hermes profiles. Do not make it a Hermes core tool; it is Pathway-specific.

## `/reports` storage contract

The web `/reports` page uses business-level archive storage:

- Bucket: `patty-workspaces` unless `PATTY_WORKSPACE_BUCKET` overrides it.
- Prefix: `businesses/{business_id}/business/reports/`
- Client-facing path: relative to that prefix, e.g. `2026-06-06T18-25-10Z-food-cost-summary.pdf`.

Do not use the user workspace report prefix for business archive files:

- Wrong for `/reports` archive: `businesses/{business_id}/users/{user_id}/workspace/reports/`

## Tool shape

A durable minimal pair is:

1. `upload_business_report_document`
   - Inputs: `filename`, one of `content_text` or `content_base64`, optional `content_type`.
   - Sanitizes filename and prepends timestamp.
   - Writes to `businesses/{state.business_id}/business/reports/{safe_filename}`.
   - Returns relative path plus full storage path.

2. `fetch_business_report_document`
   - Inputs: relative `path`, optional `return_mode` (`auto`, `text`, `base64`, `link`, `metadata`).
   - Always resolves under `businesses/{state.business_id}/business/reports/`.
   - For large/binary content, prefer signed link over dumping bytes into chat.

## Cross-business/IDOR regression

Always add a tenant-isolation test when adding these tools. Seed a fake object at another business path such as:

`businesses/biz-999/business/reports/private-margin-report.txt`

Then call the fetch tool from scoped business `biz-123` with that full other-business path as input. The expected behavior:

- The private content is not returned.
- The tool errors or reports missing content.
- The attempted storage path is still prefixed by the scoped business, e.g.:
  `businesses/biz-123/business/reports/businesses/biz-999/business/reports/private-margin-report.txt`

This proves the caller cannot smuggle an absolute/full storage path for another tenant. Beautiful.

## Pitfalls

- Do not accept `business_id` as a tool argument. Patty already has business scope in request state/config; accepting one creates tenant-confusion risk.
- Do not return Supabase service keys or env values in tool output.
- Do not treat `scheduled_reports` rows and storage archive documents as the same thing. Schedules live in the database; generated/uploaded archive files live in Supabase Storage.
- Do not stop at path traversal tests (`../`). Also test full-path tenant smuggling (`businesses/other-business/...`).