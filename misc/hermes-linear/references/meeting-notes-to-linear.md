# Meeting notes -> Linear issues via Hermes

Use this when the user wants Hermes to turn meeting notes (Granola, Google Docs, Slack/email summaries, Notion notes, etc.) into Linear work without creating noisy AI-productivity confetti.

## Recommended flow

1. Ingest the newest note from the source system (Granola export/share, Slack/email/Docs/Notion, or a custom MCP bridge).
2. Extract only concrete work:
   - decision made
   - action item
   - owner
   - deadline/date
   - blocker
   - project/team context
3. Map context before creating anything:
   - Linear team key / team id
   - project id
   - existing issue candidates
   - owner -> Linear user id mapping
   - preferred default priority/state
4. Prefer updating/commenting existing Linear issues when the note refers to active work.
5. Create new issues only for specific, actionable tasks. Do not create tickets for vague discussion, FYI items, opinions, or unresolved brainstorming.
6. Return a short digest with created/updated issue URLs and any ambiguous action items that need user confirmation.

## Honcho/memory facts worth storing

Store stable routing/preferences, not one-off meeting contents:

- user's default Linear team/project for a domain
- person-name -> Linear user mapping
- what counts as ticket-worthy for this user
- whether to auto-create or draft for approval
- digest timing preferences

Do not store transient meeting action items in memory; create Linear issues or leave them in the session/report.

## Good tool shape

If the source has no direct Hermes integration, build or configure a source adapter/MCP server with tools like:

- `list_recent_notes`
- `get_note`
- `search_notes`
- `mark_processed`

Then combine it with the Linear API/helper from this skill. Keep Linear creation server/tool-driven; don't rely on the model to invent project/team IDs.

## Safety/pitfalls

- Always check for existing issues before creating duplicates.
- Include source-note context in the issue description/comment when useful.
- Keep the final report concise: created, updated, skipped/needs-confirmation.
- For cron/webhook automation, use a conservative default: draft or ask on ambiguous items; auto-create only high-confidence concrete tasks.