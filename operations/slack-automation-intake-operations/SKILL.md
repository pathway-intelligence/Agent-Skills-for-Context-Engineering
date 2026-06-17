---
name: slack-automation-intake-operations
description: Use when designing, configuring, or debugging a Slack channel where Patrick or another agent automatically evaluates every human message for possible automation work, starts implementation, and raises PRs while keeping the channel clean.
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [slack, automation, intake, patrick, kanban, threads, prs, operations]
    related_skills: [patrick-kanban-router-operations, pathway-kanban-operations, pathway-dashboard-plugin-operations]
---

# Slack Automation Intake Operations

## Overview

Use this skill for always-on Slack automation intake channels: a human posts a normal message, the agent is auto-invoked, decides whether an automation is feasible, creates/continues durable work, starts coding when appropriate, and raises a PR.

The user-facing channel must stay clean. The main channel is intake and audit. Discussion, status, questions, and results belong in the thread under the original human message.

## Desired UX Contract

- Every normal human top-level message in the configured intake channel invokes the agent.
- The agent decides whether an automation is viable; it should say so quickly in-thread.
- If viable, the agent creates durable work, begins implementation, and raises a PR as soon as it has a useful change.
- The agent replies only in the Slack thread anchored on the human message.
- The agent never posts unsolicited main-channel replies or broadcast thread replies.
- Worker failures, retry loops, and watchdog telemetry do not spam humans; keep those in logs/dashboard or a concise digest.

## Recommended Slack Environment Shape

Keep mention requirements globally safe, then open only the automation intake channel as free-response:

```bash
SLACK_REQUIRE_MENTION=true
SLACK_ALLOWED_CHANNELS=<automation_channel_id>
SLACK_FREE_RESPONSE_CHANNELS=<automation_channel_id>
SLACK_REPLY_IN_THREAD=true
SLACK_REPLY_TO_MODE=first
SLACK_REPLY_BROADCAST=false
```

Expected generated Hermes config:

```yaml
slack:
  require_mention: true
  allowed_channels:
    - <automation_channel_id>
  free_response_channels:
    - <automation_channel_id>
platforms:
  slack:
    reply_to_mode: first
    extra:
      reply_in_thread: true
      reply_broadcast: false
```

Do not disable mention requirements globally just to make one intake channel automatic. That is how you turn the whole workspace into a bloody confetti cannon.

## Thread-Only Rule

The Slack adapter may respect `reply_in_thread`, but custom tools can bypass it. Any direct `chat.postMessage` helper used by Patrick/Kanban/watchdogs must require a thread id.

Pattern:

```python
def _send_slack(chat_id: str, text: str, thread_id: str = "") -> bool:
    token = os.environ.get("SLACK_BOT_TOKEN") or ""
    if not token or not chat_id:
        return False
    if not thread_id:
        logger.info("suppressed main-channel Slack message with no thread_id")
        return False
    payload = {"channel": chat_id, "text": text, "thread_ts": thread_id}
    ...
```

No thread id, no Slack post. Simple. Beautiful.

## Automation Work Routing

For Patrick-style automation channels, route requests into durable Kanban work rather than ephemeral chat-only handling:

1. Identify source platform, channel id, thread/root ts, user id, and message text.
2. Create or reuse a request board rooted to that Slack thread.
3. Create a dispatchable task assigned to a spawnable profile.
4. Ensure notification subscriptions point back to the originating thread, not just the channel.
5. Have workers implement and verify the automation.
6. Raise a PR when the change is viable.
7. Reply in-thread with PR link, verification result, and any limitations.

If the root card is closed and a new follow-up arrives, create a fresh follow-up task. Do not only append a comment to a closed card.

## Watchdog and Notification Pitfalls

Boot flapping, state drift, or cursor backfills can replay stale terminal events and flood Slack.

Rules:
- Human-actionable terminal events (`completed`, `blocked`, `gave_up`) may be posted if they map to a live request thread.
- `crashed` and `timed_out` retry events should usually stay in logs/dashboard or a batched digest.
- Backfill notification subscriptions at the current event cursor to avoid replaying old events.
- After a flood, stop the underlying runtime failure, suppress noisy retry events, and advance affected watchdog cursors to current max event id.

## Verification Checklist

1. Confirm the automation channel is the only free-response channel.
2. Confirm generated config has `reply_in_thread: true` and `reply_broadcast: false`.
3. Confirm all direct Slack helpers refuse sends with no `thread_id`.
4. Restart the agent and verify health/gateway readiness.
5. Watch logs across at least one router/watchdog interval.
6. Post a real top-level message in the intake channel.
7. Verify the agent replies in the thread only and creates durable work.
8. Verify no main-channel bot message appears.
9. If implementation starts, verify branch/PR creation and test output before claiming success.

## References

- `references/slack-thread-only-automation-intake.md` captures the session-specific Patrick lessons: thread-only config, direct Slack helper guard, and Kanban watchdog flood suppression.

## Overlap Note

This skill overlaps with `patrick-kanban-router-operations` and `pathway-kanban-operations`. Use this one for the Slack intake-channel UX and safety contract; use the router/Kanban skills for low-level board, dispatcher, and live plugin mechanics.
