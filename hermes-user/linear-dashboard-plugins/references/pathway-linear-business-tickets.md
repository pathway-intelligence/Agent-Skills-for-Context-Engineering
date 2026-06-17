# Pathway Linear business tickets dashboard decisions

Use this when planning/building the Pathway Hermes dashboard plugin that surfaces Linear tickets by business/team.

## Decisions captured

- Business = dedicated Linear team, not Pathway DB business row, Linear project, or Linear label.
- Show all Linear teams automatically so future business teams appear without config changes.
- Include `Pathway AI`, but pin it after customer/business teams.
- Default visible tickets are active only: Backlog, Todo, In Progress, In Review.
- Exclude Done, Canceled, and Duplicate by default.
- UI shape = compact team/business cards.
- Each card shows team name, active counts by state, all active tickets, assignee markers, and Linear links.
- Cards are stacked vertically; long queues use page scrolling rather than nested kanban/table layouts.
- Active ticket sort:
  1. Priority: Urgent, High, Medium, Low, None
  2. Workflow state: In Review, In Progress, Todo, Backlog
  3. Updated time: newest first
- Assignee marker: Linear avatar when available; deterministic per-assignee fallback color when not; neutral marker for unassigned.
- Fetch Linear data through a backend cache with a short TTL and a manual refresh button. Do not hit Linear on every render.

## Notes

- The user may prefer all active tickets over a clipped “top N” list; use vertical stacking/page scroll when they say so.
- Use backend `plugin_api.py` for Linear fetching/normalization and frontend `SDK.fetchJSON` for calls.
- If documenting grill decisions in `CONTEXT.md`, verify patch diffs so newly added glossary terms do not overwrite earlier resolved terms.
