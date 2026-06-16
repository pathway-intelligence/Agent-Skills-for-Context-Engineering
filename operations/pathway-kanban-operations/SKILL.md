---
name: pathway-kanban-operations
description: "Use when operating, debugging, or designing Hermes Kanban workflows for Pathway agents such as Patrick and Patapop: board-per-request routing, continuation cards, stuck workers, ghost assignees, notifications, and dashboard/dispatcher health."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [pathway, hermes, kanban, patrick, patapop, operations, orchestration]
    related_skills: [pathway-engineering-context, pathway-agent-runtime-prompts, pathway-scheduled-report-operations]
---

# Pathway Kanban Operations

## Overview

Use this skill when Pathway agent work is coordinated through Hermes Kanban, especially Patrick/Patapop coding operations. The goal is to keep Kanban as a durable work queue and audit trail, not a confusing pile of stale cards.

Kanban is strongest when it models future work explicitly: worker cards do work, dependency links wake downstream cards, comments carry handoffs, and terminal states (`done`/`blocked`) tell operators the truth.

## When to Use

Use this skill for:

- Patrick or Patapop Kanban boards that look stuck.
- Requests about Kanban polling, dashboard status, gateway notifications, or worker continuation.
- Designing board-per-request routing or plugin-created Kanban cards.
- Auditing old Patrick boards before claiming work is done or blocked.
- Debugging why a worker did not spawn, did not resume, or did not notify the user.

## Core Model

Hermes Kanban has three layers:

1. Durable state: board SQLite DBs, tasks, links, comments, runs, and events.
2. Dispatcher: gateway-embedded loop that claims valid `ready` cards and spawns the assigned profile.
3. Worker protocol: spawned profiles use `kanban_show`, do the work, then call `kanban_complete` or `kanban_block`.

Do not confuse dashboard updates with worker execution. The dashboard reflects DB state; it does not make invalid cards spawn.

## First Diagnostic Pass

Before blaming the model or gateway, check the actual board state:

```bash
export HERMES_HOME=/var/data/hermes
H=/opt/hermes/.venv/bin/hermes
$H profile list
$H kanban boards list
$H kanban --board <board> stats
$H kanban --board <board> list
$H kanban --board <board> diagnostics
$H kanban --board <board> show <task-id>
$H kanban --board <board> runs <task-id>
```

Ask four questions:

1. Is the gateway dispatcher running?
2. Is the task `ready`, `todo`, `running`, `blocked`, `done`, or `archived`?
3. Does the assignee exactly match an installed Hermes profile?
4. Does the task need a dependency, unblock, continuation card, or completion?

## Patrick/Patapop Board Shape

Preferred request board shape:

- Root Patrick orchestration card: visible audit record for kickoff, planning, worker dispatch, integration, validation, blockers, PR status, and final summary. It should be parked/non-dispatchable (`blocked` is acceptable) rather than a `ready`/ghost worker ticket.
- Patapop worker cards: real implementation/review work assigned to spawnable Patapop profiles.
- Patrick/default continuation cards: durable wake-up tasks that fire after worker/reviewer cards complete.

Do not make Patapop worker cards children of a long-running/root Patrick card; that blocks dispatch. Do not leave root cards `ready` assigned to non-spawnable `patrick`; that creates ghost assignee noise and can strand boards. Parent continuation cards on workers/reviewers instead.

## Continuation Cards Are Polling

If Patrick must act after a worker finishes, create a card for that future action. Do not rely on the original gateway session to magically resume.

Good graph:

```text
implementation card(s) -> reviewer card -> continuation card
```

The continuation card should:

- be on the same per-request board;
- be assigned to a verified spawnable orchestrator profile, usually `default` unless another profile is proven;
- depend on the card(s) it must wait for;
- say exactly what to do next: inspect handoffs, merge, open/update PR, create fix card, notify user, or complete/block the root card.

## Notifications

Distinguish queue continuation from user notification.

- Continuation cards wake agents.
- Notification subscriptions wake humans.

When cards are created by `/kanban create`, gateway chats may auto-subscribe. When a plugin or agent creates tasks programmatically, explicitly subscribe the originating chat/thread if the user expects a push update.

Subscribe to terminal events: `completed`, `blocked`, `gave_up`, `crashed`, `timed_out`.

## Health Watchdogs

For deterministic status polling, prefer a script/cron watchdog over an LLM agent loop. It should scan board DBs and emit only changed or stuck conditions.

Flag:

- `ready` tasks assigned to non-existent profiles.
- `ready` tasks older than the stranded threshold.
- `blocked` tasks lacking a clear next human/Patrick action.
- `running` tasks with stale heartbeat or dead worker.
- root Patrick cards with final-report comments but status not `done`.

Patrick-specific operating pattern: inspect live board DBs/CLI first, identify latest boards by task `created_at`, separate noisy router-created boards (for Slack join/system events) from real user-request boards, and verify dispatcher behavior with `hermes kanban --board <board> dispatch --max N` before blaming polling. A dispatch result like `Skipped (non-spawnable assignee — terminal lane, OK): <task>` means the dispatcher is alive but the task is intentionally not spawnable, usually because it is assigned to a terminal/audit lane such as `patrick`.

## Dashboard Plugin Notes

Patrick dashboard extensions are Hermes plugins, not just static files. A plugin directory needs `plugin.yaml`, an `__init__.py` with a `register(...)` function, and dashboard files under `dashboard/manifest.json`, `dashboard/dist/index.js`, optional `dashboard/dist/style.css`, and optional `dashboard/plugin_api.py`. If `__init__.py` or `register()` is missing, Hermes logs a plugin load warning and backend routes such as `/api/plugins/<name>/...` can 401/fall through even while static dashboard assets appear to load. Verify with `curl /dashboard-plugins/<name>/manifest.json`, extract the SPA session token from `/`, then call `/api/plugins/<name>/...` with `X-Hermes-Session-Token`.

## Common Pitfalls

1. Ghost assignees: a card assigned to a missing profile sits in `ready` forever. Compare assignees to `hermes profile list` before blaming dispatch.
2. Audit cards as worker cards: root orchestration cards should not become fake dispatch tickets unless a real profile is meant to run them.
3. Final report without completion: if a root card has a final report/PR URL, complete or block it. Do not leave it `ready`.
4. Global board switching: do not use `hermes kanban boards switch` for per-request routing. Pass explicit board slugs.
5. Missing dependencies: if a card needs another card's output, create it with `parents=[...]` rather than prose saying "wait for X".
6. Duplicate remediation: if creating a follow-up card, complete/supersede the original with metadata linking the new card.
7. Dashboard-as-truth fallacy: the dashboard shows state; CLI/runs/events explain why state is stuck.

## Handoff Expectations

When summarizing a Kanban audit, report:

- board slug(s) inspected;
- profile roster used for assignee validation;
- count of ready/running/blocked/done tasks;
- stuck task IDs and exact reason;
- whether gateway/dispatcher is running;
- the smallest safe remediation: reassign, unblock, create continuation, complete root, archive old done board, or fix plugin routing.
