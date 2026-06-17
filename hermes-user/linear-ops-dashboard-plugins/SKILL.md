---
name: linear-ops-dashboard-plugins
description: Build and maintain Hermes dashboard plugins that turn Linear issues into operational review boards, especially business/customer task queues with Monday review, assignee workload, priority scanning, and inline Linear cleanup.
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [linear, dashboard, plugins, operations, patricia, task-management]
---

# Linear Ops Dashboard Plugins

Reference: `references/patricia-linear-business-tickets-dashboard.md` captures Patricia-specific business-ticket dashboard lessons: hide internal teams, Monday briefing/new-ticket/pending-by-business layout, inline Linear status/assignee edits, priority-default sorting, dark high-priority color, and repo/runtime plugin packaging traps.

Use this when building or improving a Hermes dashboard plugin that presents Linear tickets as an operational board rather than a raw issue list. Common triggers: Linear Tickets plugin, business ticket dashboard, Monday review, Patricia task review, per-business/per-user tickets, assignee workload, inline status/owner edits, priority sorting/coloring.

## Core product stance

The dashboard must answer operator questions quickly:

1. What new tickets were created/surfaced?
2. What is pending per business/customer?
3. Who owns each task?
4. What is High / Medium / Low priority?
5. What is due next?
6. What can be corrected inline without jumping to Slack or Linear?

Do not ship a pretty dump of Linear rows. That is a plated mess. Build a control surface.

## Business/customer grouping

- Resolve the business axis first. For Pathway/Patricia, business grouping is Linear Team.
- If the user says they never want internal Pathway tickets here, exclude teams like `Pathway AI` in the backend fetch. Do not merely sort them last or hide them in CSS.
- Keep active states only by default: Backlog, Todo, In Progress, In Review.
- Done/Canceled/Duplicate belong behind explicit historical/audit controls, not in the default work queue.

## Monday Review page

For Patricia-style weekly operations, add a dedicated `Monday Review` page and make it the default when requested.

Required sections:

1. Monday morning guide
   - Brief operator instructions.
   - Review new tickets first.
   - Then scan pending by business.
   - Use inline owner/status controls before Slack archaeology.
2. Patricia briefing / statement
   - One concise statement summarizing new tickets and cleanup need.
   - KPI boxes: new tickets, pending tickets, unassigned tickets, businesses.
   - Due-next list.
   - Owner-load list.
3. New Tickets
   - Created/surfaced since current Monday.
   - Grouped by business.
   - Priority-first.
4. Pending Tickets
   - Active backlog grouped by business.
   - Include a business-specific statement before each business list.
   - Priority-first by default.

## Person/assignee view

Keep a separate person view for workload:

- Roll up each owner by business.
- Show per-owner pending count and state counts.
- Make unassigned tickets obvious.
- Preserve ticket links back to Linear.

## Inline Linear cleanup

Useful inline mutations:

- status/state update
- assignee update
- unassign

Backend pattern:

- Add a protected plugin API route such as `PATCH /api/plugins/<plugin>/issue/{issue_id}`.
- Use Linear GraphQL `issueUpdate` with `stateId` and/or `assigneeId`.
- Clear the plugin cache after mutation.
- Return the normalized updated issue.

Frontend pattern:

- Use `SDK.fetchJSON` so dashboard auth/session handling works.
- Disable controls while the specific ticket is updating.
- Refresh after mutation to rebuild rollups/options.

Safety:

- Do not test by mutating a real production Linear ticket unless explicitly asked.
- Verify route mounting with a no-op/empty body and expect a controlled error like `No issue fields supplied`.

## Priority legibility

Priority must be visible at row level, not just a tiny pill.

- Add row classes such as `lbt-ticket-priority-high`.
- Use colored left borders, subtle row tints, and/or a priority dot.
- Suggested mapping:
  - Urgent: red
  - High: orange
  - Medium: yellow
  - Low: blue
  - None: muted gray
- Keep the priority badge visible and uppercase.
- Sort business ticket lists priority-first by default. Keep Due Date and Newest as alternate sort modes.

## Plugin packaging

Hermes dashboard plugins should include:

- `plugin.yaml`
- `__init__.py` exposing no-op `register()` if no hooks are needed
- `dashboard/manifest.json`
- `dashboard/plugin_api.py` if backend routes are needed
- `dashboard/dist/index.js`
- `dashboard/dist/style.css`

If a plugin exists both in `~/.hermes/plugins` and a repo-owned runtime copy, update both or deliberately state which one is authoritative. Repo-owned deployable copies commonly live under service paths such as `hermes-patricia/plugins/<plugin>`.

## Verification checklist

- `node --check dashboard/dist/index.js`
- `python -m py_compile dashboard/plugin_api.py __init__.py` in a venv when the repo requires one.
- Verify `/api/dashboard/plugins` includes the plugin.
- Fetch cache-busted JS/CSS and grep for the new markers.
- Call authenticated plugin API with `X-Hermes-Session-Token`.
- Confirm excluded teams are absent from the API payload, not merely hidden in the UI.
- For mutation routes, verify route mounting with a no-op body before doing any real Linear write.

## References

- `references/linear-business-tickets-monday-review.md` — concrete Patricia Linear Tickets Monday Review pattern with product shape, inline mutation guardrails, priority coding, and verification.
