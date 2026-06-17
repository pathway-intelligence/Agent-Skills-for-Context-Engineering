---
name: linear-dashboard-plugins
description: Build Hermes dashboard plugins that present Linear issues as operational review boards grouped by business/customer/team and assignee, with safe inline Linear controls.
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [hermes, dashboard, plugins, linear, operations]
---

# Linear Dashboard Plugins

Use this when building, auditing, or improving a Hermes dashboard plugin that displays Linear tickets as an operations board, especially when the user asks for tickets by business, customer, team, person, assignee, Monday review, or Patricia task management.

## Core workflow

1. Load the general Hermes dashboard plugin operations skill for plugin packaging and verification patterns.
2. Resolve the business axis before building. For Pathway customer-task views, business grouping is Linear team.
3. Decide what should be excluded. For Pathway customer/business operations, `Pathway AI` is internal/default noise and must be hidden from the business queue entirely: backend fetch, summaries, assignee rollups, workload, and UI counts.
4. Fetch Linear data server-side through the plugin API. Cache short-lived snapshots, but clear the cache after mutations.
5. Build the UI around operator questions, not raw issue dumps:
   - What is new?
   - What is pending per business?
   - Who owns what?
   - What is due next?
   - What is unassigned or stale?
6. Verify with syntax checks, authenticated dashboard API calls, and served cache-busted JS/CSS probes.

## Default board shape

Use active operations states by default:

- Backlog
- Todo
- In Progress
- In Review

Hide Done, Canceled, Duplicate, and other closed states unless the user explicitly asks for history/audit.

## Required axes

A useful customer task board needs both:

- **By business**: issues grouped by customer Linear team.
- **By person**: issues grouped by assignee, with each assignee broken down by business.

Do not ship only one axis if the user needs Patricia or an operator to review team execution. A single team stack looks polished but fails the actual workflow.

## Monday review pattern

When the user asks for a Monday morning / weekly Patricia review page, make it a dedicated page or tab state, not a filter buried in the normal board.

The Monday page should include:

1. Short operator guide: what to verify and in what order.
2. Briefing/statement: a synthesized human-readable summary of the queue.
3. New tickets created or surfaced this week.
4. Due-next list.
5. Owner-load summary.
6. Pending tickets grouped by business below.
7. Per-business statement before each business list.

Keep every ticket linked to Linear and preserve the business/team context throughout rollups.

## Inline controls

If the dashboard is the operational review surface, add simple in-plugin controls:

- status dropdown using the issue team’s workflow states,
- assignee dropdown using that team’s members,
- explicit unassign option,
- sort by due date, priority, newest, and category/project when categories matter,
- category/project filter when Linear project names are used as operational buckets.

Backend should expose team option data keyed by team ID (`states`, `assignees`) so the UI can render safe per-team controls. When the UI needs descriptions or categories, fetch them in the plugin API and return normalized fields plus category counts; do not make the frontend infer missing metadata from labels or titles.

Mutation route pattern:

- `PATCH /api/plugins/<plugin>/issue/{issue_id}`
- JSON body: optional `stateId`, optional `assigneeId`; `assigneeId: null` or `"unassigned"` unassigns.
- Clear the plugin snapshot cache after mutation.
- Return the normalized updated issue.

Never test a real mutation on production Linear just to prove wiring. Verify the route is mounted with an empty PATCH and a controlled validation error like `No issue fields supplied`; do real mutations only when the user intends it.

## UI pitfalls

- Do not dump hundreds of issues at once. Cap long lists and point operators to filters.
- Slack-style threaded summaries look awful on a dashboard. Create a readable briefing/statement and structured sections instead.
- Assignee color alone is not enough; include initials/name and status text.
- Do not conflate status color and assignee color.
- Avoid internal teams in customer-facing/customer-ops queues unless explicitly requested.
- Do not bury important category/project buckets as faint metadata. If users ask for categories like Product Enhancements, make them prominent chips and add category filter/sort.
- Do not show full descriptions by default in dense boards. Make cards expandable so the default view stays scannable while detail is one click away.

## Packaging pitfalls

A dashboard plugin needs complete Hermes plugin shape, not just loose dashboard assets:

```text
<plugin>/
├── plugin.yaml
├── __init__.py          # exposes register(...)
└── dashboard/
    ├── manifest.json
    ├── plugin_api.py
    └── dist/
        ├── index.js
        └── style.css
```

If `plugin.yaml` or `__init__.py/register()` is missing, the plugin may appear partially served but remain fragile under registry/API mounting.

## Verification checklist

- `node --check dashboard/dist/index.js`
- `python -m py_compile dashboard/plugin_api.py`
- `/api/dashboard/plugins` includes the plugin.
- Cache-busted asset probes serve the latest JS/CSS.
- Authenticated plugin API fetch returns expected teams and no excluded internal team.
- Mutation endpoint returns a controlled no-op error for `{}` without touching Linear data.
- Restart dashboard if plugin API module caching serves stale backend code.

## References

- `references/linear-business-tickets-ops-view.md` — Patricia Linear Tickets session pattern: hide Pathway AI, Monday briefing page, new/pending sections, inline status/assignee controls, due sorting, and safe verification.
- `references/linear-cards-description-category-filtering.md` — Expandable ticket cards with Linear descriptions, category/project chips, category filter/sort, backend category counts, and targeted `git add -f` for committed plugin `dist/` assets.
