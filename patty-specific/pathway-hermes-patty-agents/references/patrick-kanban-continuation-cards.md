# Patrick Kanban continuation cards

Use this when Patrick/Patapops complete work but Patrick does not resume, does not open the PR, or only advances after the user asks “status?”.

## Root cause pattern

Patrick’s visible orchestration card is an audit record, not necessarily a spawnable worker. In the Patrick exe.dev deployment, the spawnable orchestrator profile is usually `default`; there may be no `patrick` Hermes profile at all. A card assigned to non-existent `patrick` can sit forever, and completed Patapop cards do not automatically wake the gateway session.

This shows up as:

- Patapop card is `done` or `blocked` with a useful handoff.
- Patrick says nothing in Telegram/Slack.
- After the user asks “status?”, Patrick reads the completed card and continues manually.
- Kanban board has Patrick comments only after user pings.

## Fix pattern

Whenever Patrick creates Patapop worker/reviewer cards and must act after they complete, create a small continuation card that is:

- assigned to the spawnable orchestrator profile, normally `default`;
- dependent on the worker/reviewer card(s) it must wait for;
- on the same per-request board;
- explicit about the next Patrick action.

Do not assign continuation/wake-up cards to `patrick` unless a real spawnable `patrick` profile exists and has been verified.

## Continuation card body template

```text
You are Patrick continuing orchestration after Patapop work completed.

Board: <board slug>
Patrick orchestration card: <root card id>
Completed cards to inspect:
- <worker/reviewer card id>

Expected branches/artifacts:
- <branch / PR / artifact if known>

Next action:
<integrate worker branch | create reviewer card | apply review result | open/update PR | send final report | create blocker/fix card>

Requirements:
- Comment on the Patrick orchestration card when starting.
- Read the completed card comments/handoff before acting.
- Do not redo worker implementation unless explicitly required.
- If this creates another worker/reviewer card, create another `default` continuation card dependent on it.
- If this fully completes the request, send the user-facing final report and complete the Patrick orchestration card.
```

## Operator audit commands

Inside the Patrick container/VM, useful checks are:

```bash
hermes profile list
hermes kanban boards list
hermes kanban --board <board> list
hermes kanban --board <board> show <task-id>
hermes kanban --board <board> list --assignee default
hermes kanban --board <board> list --assignee patrick
```

If `default` exists and `patrick` does not, continuation cards must use `default`.

## Rule of thumb

Prompt instructions are helpful, but Kanban-native continuation cards are the durable wake-up mechanism. If Patrick must do something after a worker finishes, model that “something” as a dependent card for the spawnable orchestrator profile.