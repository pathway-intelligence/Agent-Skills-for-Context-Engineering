# Kanban board finder + progress UX notes

Session-derived notes from improving Patrick's Kanban dashboard when boards were hard to find and progress was opaque.

## Problem pattern

Patrick uses board-per-request routing, but board display names can be mutable and misleading. Follow-up messages may rename the visible board to labels like:

- `Patrick • slack • ?`
- `Patrick • slack • is this done`

The immutable slug and root orchestration card still carry the useful original request, so a simple display-name-only selector makes operators hunt through garbage.

## Correct verification source

When the user asks about Patrick Kanban state, verify the live Kanban API/DB, not session history:

- `/api/plugins/kanban/boards`
- `/api/plugins/kanban/board?board=<slug>`
- `/api/plugins/kanban/tasks/<task_id>?board=<slug>`

Plugin API routes need the dashboard session token. Extract it from `/` and pass `X-Hermes-Session-Token` for curl/urllib probes.

## Board discovery payload fields

For a useful board finder, enrich `/boards` with compact discovery fields:

- `root_task_title`: original Patrick orchestration/root request title.
- `latest_task_title`: newest task title.
- `last_comment_preview`: latest comment/final report excerpt.
- `active_task_titles`: active non-done task titles.
- `assignees`: distinct profiles on the board.
- `latest_activity_at`: max task/comment activity timestamp.
- `counts`: status counts.

Search should index slug, display name, description, root title, latest task, last comment, active task titles, and assignees.

## Frontend UX pattern

Above the board switcher:

- Add a board search input before the select.
- Derive a better display label: root request first, latest real task second, mutable display name last.
- Show current board details: slug, root title, latest comment preview.
- Sort boards with active boards first, then recent activity.
- Include status counts and slug in select option labels.

For progress updates:

- Add a board summary panel above columns with percent complete, running, blocked/review, and ready counts.
- Add a clickable “what needs attention now” list prioritizing running, blocked/review, then ready tasks.
- Render latest worker summary/result preview on task cards so the operator does not have to open every drawer.

## Deployment pitfall on Patrick VM

Patrick can have both a runtime container and a dashboard container. Copying plugin files into only one container can leave the served dashboard unchanged. Update and verify both where applicable:

- `hermes-patrick-hermes-patrick-1:/opt/hermes/plugins/kanban/dashboard/...`
- `hermes-patrick-hermes-dashboard-1:/opt/hermes/plugins/kanban/dashboard/...`

Then restart the dashboard container and verify served assets over the tunnel:

- `/dashboard-plugins/kanban/dist/index.js`
- `/dashboard-plugins/kanban/dist/style.css`
- `/api/plugins/kanban/boards`

Do not trust local source checks alone; confirm the live served JS/CSS contains the new strings/classes.