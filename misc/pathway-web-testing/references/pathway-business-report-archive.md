# Pathway `/reports` business report archive pattern

Use this when updating or testing the Pathway `/reports` page or any report archive/upload flow.

## Durable ownership model
- Recurring reports are business-level: `scheduled_reports` rows are keyed by `business_id`.
- Uploaded/shared business reports are business-level storage artifacts, not user workspace artifacts.
- Business report storage path:
  `patty-workspaces/businesses/{businessId}/business/reports/{timestamp}-{safe-original-filename}`
- Do NOT crawl or display user workspace reports for the business archive:
  `businesses/{businessId}/users/{userId}/workspace/reports/` is user-scoped Patty workspace output and should remain separate.

## UI shape
- Keep the page split into two full-width operational sections:
  1. Recurring Reports — schedules, recipients, status, edit/pause/send-now/delete.
  2. Business Reports / Report Archive — uploaded one-off/shared reports visible at the business level.
- Avoid decorative shadCN garnish: no eyebrow badges, no summary-card wrappers unless they carry real work.
- Tables should have comfortable cell spacing. Show human filenames and actions; do not show noisy storage paths in table cells.
- Gate empty states behind completed loads. While scoped business context or files are unknown, show section loading, not "No reports".

## API/storage implementation checklist
- Implement business report routes separately from Patty user workspace file routes if the scope is different.
- Every list/preview/download/delete route must authenticate with the current user context and require selected business membership before touching storage.
- For preview/download/delete routes that accept a report `path` from the client, validate it at the route boundary before calling storage helpers. Use the same normalizer/prefix guard as the storage layer (for this flow: `normalizeWorkspacePath()` behind a small `safeReportPath()` helper) and return a client error such as 400 for missing/out-of-scope paths. Do not let bad paths fall through into a generic 500 — that's RAW.
- For delete, enforce the same business storage prefix used by list/preview/download and require a confirmation dialog in the UI.
- Do not reuse a user-scoped helper unless it accepts an explicit business-level mode/prefix; otherwise it will silently point at the wrong kitchen.

## UI defensive rendering checklist
- Treat report file arrays as nullable until scoped-data loading finishes. Stats and counts should use null-safe reads like `reportFiles?.length ?? 0` (or show an explicit loading value), never direct `.length` on data that starts as `null`.
- Keep empty states gated behind completed loads: `null`/unknown means loading; `[]` after fetch means empty.

## Finding an uploaded business report
When the user asks where an uploaded report went, verify storage directly instead of guessing from UI state.

- Bucket defaults to `patty-workspaces` unless `PATTY_WORKSPACE_BUCKET` overrides it.
- Expected prefix is `businesses/{businessId}/business/reports/`.
- Use the app's Supabase admin client/env from `my-app/.env.local`, but print only object metadata/paths — never secrets.
- If listing by UI-selected business is unavailable from curl because the route needs browser auth, list Supabase storage objects under `businesses/*/business/reports` and sort by `created_at`/`updated_at` to find the recent upload.
- Clean up any temporary listing script before finishing and confirm `git status --short` is clean.

## Verification checklist
- Targeted lint on changed reports UI/API/storage files.
- Full `npm run build` from `my-app`.
- Start or reuse the correct worktree dev server and curl `/reports` for HTTP 200.
- If a browser harness is available, take a visual pass. If it is unavailable, say so plainly; do not pretend curl proves the visual layout.
