# Linear Business Tickets Monday Review Pattern

Session-derived implementation notes for a Patricia Linear Tickets dashboard plugin.

## User/product requirements captured

- Do not show `Pathway AI` / internal tickets in this dashboard.
- Provide a dedicated Monday morning page, not just a Slack post or flat ticket list.
- Monday view needs a briefing and statement, not only raw sections.
- Clearly separate:
  - new tickets Patricia made/surfaced this week
  - pending tickets grouped by business
- Preserve business-based linking back to Linear.
- Provide plugin-native controls to change assignee and status.
- Make High / Medium / Low priorities visually obvious.
- Sort each business priority-first by default.

## Implementation shape

Backend:

- Fetch Linear teams and exclude internal teams before issue fetches.
- Fetch active states only: backlog, unstarted, started.
- Normalize issue fields including `createdAt`, `dueDate`, `state`, `assignee`, `team`, `project`, labels.
- Fetch per-team options for state and assignee dropdowns.
- Add a `PATCH /issue/{issue_id}` plugin API route using Linear `issueUpdate`.
- Clear cache after mutation.

Frontend:

- Default page: Monday Review.
- Add tabs: Monday Review, By business, By person.
- Add filters: person, status, business search, ticket search, sort, hide empty.
- Add sort modes: Priority, Due date, Newest.
- Use priority-first as default and for Monday new/pending business lists.
- Add row-level classes such as `lbt-ticket-priority-high`.
- Add visible priority colors:
  - Urgent red
  - High orange
  - Medium yellow
  - Low blue
  - None gray
- Add inline controls per ticket:
  - state select
  - owner select / unassign
- Add Monday briefing:
  - statement sentence
  - KPI boxes
  - due-next list
  - owner-load list
- Add per-business statement before ticket lists.

## Mutation safety

Do not mutate a real Linear issue during verification unless the user explicitly asks. Instead:

- Call the PATCH route with an empty body and verify it returns a controlled error, e.g. `No issue fields supplied`.
- Verify real payload shape and options are present via GET `/tickets`.

## Verification commands

```bash
node --check dashboard/dist/index.js
python -m py_compile dashboard/plugin_api.py __init__.py
```

For a live dashboard:

1. Fetch `/` and extract `__HERMES_SESSION_TOKEN__`.
2. Curl `/api/plugins/linear-business-tickets/tickets?refresh=true` with `X-Hermes-Session-Token`.
3. Confirm `contains_pathway_ai` is false by inspecting `teams[].name`.
4. Fetch cache-busted JS/CSS and grep for markers like:
   - `Patricia Monday statement`
   - `lbt-ticket-priority-high`
   - `sortMode: "priority"`
