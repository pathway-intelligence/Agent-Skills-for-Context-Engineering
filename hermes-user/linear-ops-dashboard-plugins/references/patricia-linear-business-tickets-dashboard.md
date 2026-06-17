# Patricia Linear business tickets dashboard lessons

Session context: Patricia PR #25 needed a dashboard view for customer task management instead of Slack-only summaries. The local plugin existed under `~/.hermes/plugins/linear-business-tickets`; the deployable repo-owned copy lived under `hermes-patricia/plugins/linear-business-tickets` and had to be kept in sync.

## Product requirements that emerged

- Hide internal `Pathway AI` tickets entirely. This dashboard is business/customer execution only.
- Default page should be a Monday review page, not a generic ticket dump.
- Monday review should include: guide, Patricia briefing/statement, new tickets this week, pending tickets grouped by business, per-business summary statements, due-next, and owner-load summaries.
- Keep alternate views by business and by person/user.
- Add filters for assignee, state, business, ticket text, and sort mode.
- Sort by priority by default inside each business. Keep due-date/newest sort options.
- Make priorities visually scannable: urgent red, high dark/burnt orange, medium yellow, low blue, none gray.
- Inline Linear controls should allow status changes and assignee/unassign changes from the plugin.

## Implementation pattern

Backend `dashboard/plugin_api.py`:
- Fetch only non-internal Linear teams; filter out `Pathway AI` at source.
- Include `createdAt`, `dueDate`, `team { id name key }`, `state`, `assignee`, labels, project, priority.
- Fetch team options for inline edits: workflow states and team members.
- Return `teams`, `assignees`, `workload`, `options`, and `unassignedTickets`.
- Add a PATCH route like `/issue/{issue_id}` using Linear `issueUpdate` with `stateId` and `assigneeId`; clear cache after mutation.
- For safe verification, call PATCH with an empty body and expect `{"ok": false, "error": "No issue fields supplied"}` rather than mutating production Linear.

Frontend/CSS:
- Default page `monday`, default `sortMode: "priority"`.
- Derive `new this week` via `createdAt >= startOfMonday()`.
- Ticket rows should include `lbt-ticket-priority-{urgent|high|medium|low|none}` and inline owner/status selects.
- Row-level priority border/background plus badge/pill is required; tiny badges alone are not legible enough.
- High priority should be dark enough: burnt orange `#c2410c` with darker background mix like `#7c2d12`.

## Repo/runtime packaging trap

A local plugin under `~/.hermes/plugins` is not enough for Patricia deploys. For Patricia runtime:

1. Add plugin files under `hermes-patricia/plugins/<plugin-name>/`.
2. Include `plugin.yaml` and `__init__.py` exposing no-op `register()`.
3. Force-add ignored `dashboard/dist/index.js` and `style.css` if root `.gitignore` has broad `dist/` rules.
4. Add startup installer in `hermes_patricia.start` that copies bundled plugin dirs from `Path(__file__).resolve().parents[2] / "plugins"` into `$HERMES_HOME/plugins`, called from `prepare_hermes_home()`.
5. Verify both local plugin and repo-owned plugin; drift between them is easy.

## Verification checklist

- `node --check dashboard/dist/index.js`
- `python -m py_compile dashboard/plugin_api.py __init__.py`
- Import `plugin_api.py` directly and call `get_tickets(refresh=True)`; confirm no Pathway AI, options per business team, and `createdAt` present.
- Restart dashboard or cache-bust served JS/CSS.
- Run the repo’s relevant build before pushing to a PR.
