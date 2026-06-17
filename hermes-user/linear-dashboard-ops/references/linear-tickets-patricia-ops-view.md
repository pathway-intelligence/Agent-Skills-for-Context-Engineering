# Linear Tickets Patricia ops view

Session learning from improving the `linear-business-tickets` Hermes dashboard plugin for Patricia-style customer task ops.

## Problem shape

A Slack-only Linear task digest is not enough for Patricia operations. The operator needs a dashboard that answers, quickly:

- What pending tasks exist per customer/business?
- Who owns them?
- For one person, which businesses still need attention?
- Which work is unassigned?

A flat team-grouped ticket list becomes unreadable once the board has hundreds of active issues.

## Plugin shape that worked

Backend payload should include both axes, not only teams:

- `teams[]`: one card per Linear team/business, with active issues and per-team assignee counts.
- `assignees[]`: normalized Linear assignee list for UI filters, including an explicit `unassigned` pseudo-assignee.
- `workload[]`: assignee rollups with `activeCount`, `byState`, `byPriority`, and nested `teams[]` containing that assignee's issues per business.
- `summary.unassignedTickets`: explicit unassigned count surfaced in the hero.

Frontend should include:

- View toggle: `By business` / `By person`.
- Filters: assignee, status, business/team search, ticket/title/label/ID search, hide empty.
- Business cards with assignee chips and capped visible issue rows, so a large team does not render a giant swamp.
- Person cards grouped by business, so Monday review can assign/follow up owner by owner.

## Verification pattern

After edits:

```bash
node --check ~/.hermes/plugins/linear-business-tickets/dashboard/dist/index.js
python -m py_compile ~/.hermes/plugins/linear-business-tickets/dashboard/plugin_api.py ~/.hermes/plugins/linear-business-tickets/__init__.py
```

Then restart the dashboard if it cached the old `plugin_api.py`, and verify the served assets plus authenticated API:

```bash
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
curl -fsS 'http://127.0.0.1:9119/dashboard-plugins/linear-business-tickets/dist/index.js?v=check' | grep -q 'Pending Tasks'
curl -fsS 'http://127.0.0.1:9119/dashboard-plugins/linear-business-tickets/dist/style.css?v=check' | grep -q 'lbt-person-grid'
```

Extract the dashboard session token from `/` and call:

```bash
curl -fsS -H "X-Hermes-Session-Token: $TOKEN" \
  'http://127.0.0.1:9119/api/plugins/linear-business-tickets/tickets?refresh=true'
```

Expected evidence: `ok: true`, nonzero `teams`, `assignees`, `workload`, and `teams[0].assignees` present.

## Pitfalls

- Do not call a dashboard plugin complete if it only has `dashboard/manifest.json` and dist assets. It also needs top-level `plugin.yaml` and `__init__.py` with no-op `register()` for full Hermes plugin-loader shape.
- If direct module import shows a changed API payload but the dashboard endpoint does not, the live dashboard process is serving an already-imported backend module. Restart the dashboard and re-probe served API/assets.
- Cap visible rows in huge boards; hundreds of Linear tickets rendered in one view will look like Slack vomit in browser form too.
- Business grouping is Linear team for this Pathway workflow. Person grouping is Linear assignee. Keep both axes available; one without the other is not operationally enough.
