---
name: linear-dashboard-ops
description: Build and improve Hermes dashboard views for Linear task operations, especially customer/business queues that need both business-level and assignee-level cuts.
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [linear, dashboard, hermes, plugins, operations, task-management]
---

# Linear Dashboard Ops

Use this when building, reviewing, or improving a Hermes dashboard plugin that presents Linear issues for operations: customer tasks, business queues, weekly planning, assignee workload, or Patricia-style task management.

## Core product requirement

Do not stop at a Slack digest or a raw Linear list. For operations, the view must answer:

1. What pending work exists per business/customer?
2. Who owns each item?
3. For a single person, which businesses still need attention?
4. Which items are unassigned or stalled?
5. What needs follow-up before the next standup/rally?

A polished team-only list can still be operationally useless. If the user asks for “tasks pending per business and per user,” build both axes.

## Default data model

For Pathway/Patricia workflows, default to:

- Business grouping = Linear team.
- Person grouping = Linear issue assignee.
- Pending states = Backlog, Todo, In Progress, In Review.
- Closed states hidden by default: Done, Canceled, Duplicate.
- Unassigned is a first-class pseudo-assignee, not missing data.

Backend plugin payload should expose:

- `teams[]` with active issues and per-team assignee counts.
- `assignees[]` for filter controls.
- `workload[]` with one row/card per assignee and nested `teams[]` for that person’s tasks by business.
- `summary.unassignedTickets` so ownership gaps are visible immediately.

## UI requirements

A useful Linear ops dashboard should include:

- View toggle: By business / By person.
- Filters: person, status, business/team search, ticket/title/label/ID search, hide empty.
- Business cards: counts by state, assignee chips, issue rows, links back to Linear.
- Person cards: one owner, total pending count, state counts, nested business sections with that owner’s tasks.
- Row caps or pagination for huge boards; do not render hundreds of rows into one unreadable wall.

## Hermes plugin packaging

A dashboard plugin needs complete Hermes plugin shape:

```text
<plugin>/
├── plugin.yaml
├── __init__.py              # exposes register(...)
└── dashboard/
    ├── manifest.json
    ├── plugin_api.py
    └── dist/
        ├── index.js
        └── style.css
```

Even dashboard-only plugins should expose a no-op `register()` so Hermes treats the directory as a complete plugin.

## Verification

Run syntax checks:

```bash
node --check ~/.hermes/plugins/<plugin>/dashboard/dist/index.js
python -m py_compile ~/.hermes/plugins/<plugin>/dashboard/plugin_api.py ~/.hermes/plugins/<plugin>/__init__.py
```

Verify dashboard registration and served assets:

```bash
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
curl -fsS 'http://127.0.0.1:9119/dashboard-plugins/<plugin>/dist/index.js?v=check'
curl -fsS 'http://127.0.0.1:9119/dashboard-plugins/<plugin>/dist/style.css?v=check'
```

Backend routes require the dashboard session token. Extract it from `/` and call with `X-Hermes-Session-Token`.

## Pitfalls

- If direct module import shows your new payload but the dashboard API does not, the dashboard process likely cached/imported the old backend module. Restart the dashboard and re-probe.
- Do not confuse “plugin assets are served” with “plugin API is mounted.” Check both.
- Do not treat a Slack thread as the primary UI for task management. Slack can notify; the dashboard must let operators inspect and slice the queue.
- Do not let assignee color replace status. Show both owner and workflow state explicitly.
- When a PR updates a Patricia skill that defines cron behavior, deployment of the skill source does not prove Hermes cron jobs are registered. Inspect the runtime `HERMES_HOME/cron` and skill installation separately.

## References

- `references/linear-tickets-patricia-ops-view.md` — session-specific Patricia Linear Tickets plugin shape, verification, and pitfalls.
