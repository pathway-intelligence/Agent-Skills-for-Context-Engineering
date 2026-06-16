---
name: patrick-kanban-router-operations
description: Use when debugging or modifying Patrick's Slack/Telegram-to-Kanban router, especially automatic board creation, closed-root follow-ups, deterministic continuation cards, Slack notifications, and live VM plugin patches.
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [pathway, patrick, kanban, slack, router, watchdog, operations]
    related_skills: [pathway-kanban-operations, patrick-slack-automation-operations, pathway-dashboard-plugin-operations]
---

# Patrick Kanban Router Operations

## Overview

Use this skill when Patrick's chat-driven Kanban workflow looks non-deterministic: Slack/Telegram messages route to boards, worker cards run, but Patrick does not resume, Slack updates do not fire, or follow-up messages disappear into old boards.

The router must convert chat into durable work, not just comments. A dashboard row or root audit card is not execution. Execution requires a dispatchable task assigned to a spawnable profile and verified by events/runs.

## First Diagnostic Pass

On the Patrick VM/container, inspect real state before theorizing:

```bash
hermes profile list
hermes kanban boards list
hermes kanban --board <board> list
hermes kanban --board <board> diagnostics
hermes kanban --board <board> runs <task-id>
```

For board DB-level debugging, inspect `tasks`, `task_events`, `task_runs`, `task_comments`, `task_links`, and `kanban_notify_subs`. Rank candidate boards by max task/comment/event timestamp, not by memory or dashboard impressions.

Answer these questions:

1. Which board has the most recent real user activity?
2. Is the latest user activity a task, comment, event, or notification row?
3. Is there a `ready`/`running` task assigned to a real profile (`default`, `patapop-*`, etc.)?
4. Did the dispatcher claim/spawn/heartbeat a run?
5. Are notification subscriptions present for the task(s) expected to push Slack updates?

## Correct Board Semantics

- Patrick root orchestration card: audit record for kickoff, dispatch, integration, validation, PR/final status. It may be terminal (`done`) once the request is complete.
- Patapop worker/reviewer cards: actual implementation/review units.
- Default/Patrick continuation cards: deterministic wake-ups for integration or follow-up after worker handoff.
- Router comments: useful audit trail only. Comments alone do not wake the dispatcher.

## Closed-Root Follow-up Rule

If a later inbound chat message routes to an existing board whose Patrick root card is already `done` or `archived`, do not only append a router comment to the closed root. That creates the appearance of polling while leaving no dispatchable work.

Instead, create a fresh follow-up task:

- assignee: verified spawnable orchestrator, usually `default`
- `goal_mode=True`
- body includes board slug, closed root id, session id, source chat/thread/user ids, and the latest user message
- required next actions: inspect closed root/comments, answer or create needed worker cards, comment status, complete/block follow-up truthfully
- add `kanban_notify_subs` for the follow-up when Slack/user pushes are expected
- return the follow-up task id in the routing prefix so the active agent updates the correct task

See `references/closed-root-followups.md` for the bug pattern and live-patch checklist.

## Watchdog and Notification Rules

A deterministic watchdog should:

- scan recent Patrick boards by DB timestamps;
- ignore Slack/system noise boards such as channel join/leave messages;
- ensure root plus current cards have notification subscriptions;
- send Slack updates only for terminal events (`completed`, `blocked`, `gave_up`, `crashed`, `timed_out`);
- create continuation tasks when Patapop handoffs are blocked/done and the root is not final;
- avoid racing active `ready`/`running`/`todo` cards.

Use `kanban_notify_subs.last_event_id` carefully. Backfilling subscriptions at the current cursor prevents old events from spamming Slack, but it also means historical completions will not be pushed unless intentionally replayed.

## Create Task Pitfall

`hermes_cli.kanban_db.create_task` currently validates `initial_status` against `running` and `blocked`. Do not pass `ready`/`todo` directly. For a dispatchable unparented task, pass `initial_status="running"`; Kanban normalizes it into a dispatcher-ready task. Verify with `hermes kanban --board <board> list`.

## Live Plugin Patch Pitfalls

Patrick router plugins exist in two places inside the container:

- `/app/hermes-patrick/plugins/<plugin>/`
- `/var/data/hermes/plugins/<plugin>/`

Patch both when doing a live hotfix. Then clean pycache and ownership before restart:

```bash
docker exec -u root hermes-patrick-hermes-patrick-1 sh -lc '
  rm -rf /app/hermes-patrick/plugins/patrick-kanban-router/__pycache__ \
         /var/data/hermes/plugins/patrick-kanban-router/__pycache__
  chown -R hermes:hermes /app/hermes-patrick/plugins/patrick-kanban-router \
                         /var/data/hermes/plugins/patrick-kanban-router
'
docker restart hermes-patrick-hermes-patrick-1
```

Stale/root-owned `__pycache__` can crash startup with `Permission denied` because Patrick bootstrap copies app plugins into `$HERMES_HOME/plugins` using `shutil.copytree(..., dirs_exist_ok=True)`.

## Verification

After any router/watchdog patch:

1. Compile the plugin with the container Python.
2. Run relevant router tests locally if available.
3. Restart Patrick and wait at least one watchdog interval and one Kanban dispatch interval.
4. Confirm no recent `Traceback`, `Permission denied`, or watchdog tick failures in logs.
5. Confirm the target task transitions from `ready` to `running`, has `current_run_id`, and shows `claimed`, `spawned`, and `heartbeat` events.
6. Summarize with exact board slug, task ids, profile roster, task counts by status, and the smallest safe remediation performed.

## Overlap Note

This skill is a router-focused companion to `pathway-kanban-operations`. Prefer the broader Kanban skill for generic board audits and this one for Patrick router/plugin mechanics, closed-root follow-ups, and live plugin hotfixes.
