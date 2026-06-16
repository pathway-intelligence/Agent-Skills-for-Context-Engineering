---
name: patrick-slack-automation-operations
description: Use when configuring, debugging, or modifying Patrick Slack channels that automatically triage messages into automation/coding work and PRs.
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [pathway, patrick, slack, automation-intake, kanban, pr]
    related_skills: [pathway-kanban-operations, pathway-engineering-context]
---

# Patrick Slack Automation Operations

## Overview

Use this skill when the user wants a Slack channel where Patrick is automatically invoked on every message and decides whether an automation/code change is possible. The goal is an always-on intake lane that is powerful without turning the whole Slack workspace into a bloody uncontrolled fryer fire.

This is a Patrick/Hermes Slack gateway + Patrick runtime behavior problem, not a bespoke Slack event-handler problem by default.

## Preferred Channel Pattern

Use Hermes Slack free-response channels for the specific automation channel while leaving mention-required behavior intact elsewhere.

Recommended env shape:

```bash
SLACK_ALLOWED_CHANNELS=<automation_channel_id>
SLACK_FREE_RESPONSE_CHANNELS=<automation_channel_id>
SLACK_REQUIRE_MENTION=true
SLACK_REPLY_IN_THREAD=true
SLACK_REPLY_BROADCAST=false
```

For the automation channel, Patrick should respond to every normal human message, but only in that message's Slack thread. The main channel should remain an intake/audit feed with no bot replies broadcast into it.

Rules:

1. Create or choose the Slack channel.
2. Invite Patrick to the channel.
3. Put that channel ID in both `SLACK_ALLOWED_CHANNELS` and `SLACK_FREE_RESPONSE_CHANNELS`.
4. Keep `SLACK_REQUIRE_MENTION=true` so other channels still require explicit @Patrick.
5. Set `SLACK_REPLY_IN_THREAD=true` and `SLACK_REPLY_BROADCAST=false` so top-level messages become thread anchors and replies never broadcast back into the main channel.
6. Audit custom Patrick/Kanban Slack helpers that call `chat.postMessage` directly. They must require a non-empty `thread_ts`/`thread_id`; if no thread is known, suppress the Slack send rather than posting in the main channel.
7. Deploy/restart Patrick with those env vars before claiming the channel is live.

- Treat every normal human channel message as an automation idea/request intake without requiring @mention.
- First decide whether the message contains a concrete automatable engineering/product workflow.
- If the message is casual chat, thanks, status chatter, or too vague to implement safely, reply briefly that no concrete automation is actionable yet; ask only for missing trigger/outcome detail if that would make it actionable.
- If automatable, triage immediately: infer repo/base, choose direct Patrick vs Patapop dispatch, branch/card as appropriate, validate, and raise a PR for human review.
- Never merge PRs.

For Kanban-backed work, do not leave determinism to Patrick's model behavior. The router/watchdog layer should automatically subscribe Slack to terminal events and create continuation cards assigned to a real profile (`default`) when worker handoffs require Patrick integration/review. See `references/patrick-kanban-deterministic-watchdog.md` for the operating pattern.

## Implementation Touchpoints

In the Patricia/hermes-patrick wrapper, the usual files to inspect are:

- `hermes-patrick/src/hermes_patrick/start.py` for generated SOUL/config and Slack config rendering.
- `hermes-patrick/src/hermes_patrick/config.py` for env parsing/defaults.
- `hermes-patrick/.env.example` and `hermes-patrick/README.md` for operator setup docs.
- `hermes-patrick/tests/` for config/SOUL regression tests.

## Validation

For Patricia Python work, use a venv. A focused validation pattern:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r hermes-patrick/requirements.txt pytest
pytest hermes-patrick/tests/test_config_max_turns.py hermes-patrick/tests/test_patrick_kanban_router.py
```

Tests should prove:

- `slack.require_mention` remains true;
- `slack.allowed_channels` contains the intake channel;
- `slack.free_response_channels` contains the intake channel;
- Patrick SOUL includes automation-intake behavior and PR-for-human-review language.

## Pitfalls

1. Do not set `SLACK_REQUIRE_MENTION=false` globally just to make one channel always-on. That's not automation, that's soup on the ceiling.
2. Do not build a custom Slack event pipeline when Hermes Slack free-response channels already provide the routing primitive.
3. Do not claim the channel is live until both deployment env vars and Slack channel invitation are done.
4. If connected messaging tools can only list/send to existing targets, they cannot create/admin Slack channels. Report the remaining admin step precisely.
5. Keep the behavior as triage-first. Patrick should not code from casual chatter unless there is a concrete trigger/outcome/request.
6. If Patrick appears to have sent dozens of automation messages, do not assume the automation-intake agent invoked dozens of times. First separate human-triggered intake replies from infrastructure notifications: query Slack history for the configured free-response channel, count bot vs human messages, group by minute, and inspect snippets. A flood of `Patrick Kanban ... worker crashed; dispatcher will retry` messages is a Kanban watchdog/notification replay problem, not an automation-intake decision problem.
7. A flapping Patrick gateway can cause Slack replay/retry behavior and Kanban notification stampedes. Check container restart status, gateway readiness, and recent logs before changing Slack channel policy.

## References

- `references/thread-only-automation-channel.md` — thread-only Slack intake setup, direct `chat.postMessage` pitfall, and Patrick Kanban crash-notification flood guard.
- `references/patrick-slack-automation-intake.md` — focused setup, SOUL behavior, validation, and pitfalls from the first implementation pass.
- `references/automation-channel-kanban-notification-flood.md` — diagnosing and containing apparent automation-channel spam caused by Kanban watchdog crash-event replay rather than real automation intake.
