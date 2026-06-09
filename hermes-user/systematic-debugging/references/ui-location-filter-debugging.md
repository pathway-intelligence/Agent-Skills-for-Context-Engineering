# UI location missing because client filters data

Session pattern: a location was present in the database/API but absent from a UI selector on `/home`.

Useful debugging path:
1. Inspect the feature branch without switching worktrees when the current worktree is on another branch:
   `git show <branch>:<path>` and `git grep -n "pattern" <branch> -- <paths>`.
2. Trace the full data path, not just the table:
   database row -> API route payload -> client hook/provider -> selector rendering.
3. Verify the exemplar row directly in the DB with a narrow `WHERE` and `LIMIT`.
4. Compare the row's flags to UI-side filters.

Root cause found in this session:
- `/api/locations` included the row.
- `/home` `HomeScopeProvider` filtered locations with `.filter((l) => !l.is_commissary)`.
- The missing example, `Patty's Burger Joint - SoHo`, had `is_commissary = true` while sibling locations were `false`.
- Because non-commissary siblings existed, the fallback that includes commissaries never ran.

General lesson:
When "some records are missing" in a UI, first prove whether the record is missing from source data, missing from API response, or dropped by client-side filtering/sorting/defaulting. Flag fields like `is_commissary`, `active`, `hidden`, `deleted_at`, `business_id`, and permission scopes are prime suspects.
