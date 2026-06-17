# Linear Business Tickets Patricia ops view

This reference captures the Patricia customer-task dashboard pattern learned while improving the `linear-business-tickets` Hermes plugin.

## What changed from a generic ticket board

A generic Linear ticket dump is not enough for Patricia. The useful operator view is business/customer execution only:

- Exclude internal/default Linear teams such as `Pathway AI` entirely.
- Default to a Monday Review page rather than a generic list.
- Include a Patricia briefing and statement so the page explains what changed and what to do next.
- Show new tickets made/surfaced this week first.
- Below that, show pending tickets grouped by business.
- Preserve secondary views by business and by person.
- Keep filters for person, status, business, ticket text, hide-empty, and sort mode.
- Add due-date sorting.
- Add inline status and owner controls so the board can be corrected without Slack archaeology.

## Required backend additions

The plugin API should fetch:

- active issues only: backlog/unstarted/started state types;
- `createdAt` for new-this-week detection;
- `team { id name key }` on each issue;
- team workflow states and members for inline controls.

The plugin API should expose a narrow mutation route:

`PATCH /api/plugins/linear-business-tickets/issue/{issue_id}`

Supported body fields:

- `stateId`
- `assigneeId`
- `assigneeId: null`, empty string, or `unassigned` means unassign

After mutation, clear the short-lived snapshot cache and return the normalized updated issue.

## Repo/runtime sync pitfall

Local Hermes can serve plugins from:

`~/.hermes/plugins/linear-business-tickets`

Patricia's deployable Hermes runtime also has a repo-owned bundled copy:

`/Users/akash/Desktop/pathway/patricia-dashboard-plugins/hermes-patricia/plugins/linear-business-tickets`

Patch both or copy local changes into the repo-owned plugin. Otherwise localhost looks correct while Patricia deploys stale assets.

Also update stale docs/context: wording like “Pathway AI sorted last” must change when the product rule becomes “Pathway AI hidden.”

## Verification pattern

Run:

- `node --check dashboard/dist/index.js`
- `python -m py_compile dashboard/plugin_api.py __init__.py` in a venv
- direct import of `plugin_api.py`, then `get_tickets(refresh=True)`

Confirm:

- `ok: true`
- no `Pathway AI` team
- expected business team count
- team options present for inline controls
- `createdAt` present on issues
- workload/person rollups present

For live dashboard verification:

- fetch `/api/dashboard/plugins`
- fetch cache-busted JS/CSS assets and grep for the new feature text/classes
- call `/api/plugins/linear-business-tickets/tickets?refresh=true` with `X-Hermes-Session-Token`
- verify mutation route without changing Linear by PATCHing `{}` and expecting a controlled validation error such as `No issue fields supplied`

Do not test real Linear owner/status mutations unless the user explicitly wants production data changed.