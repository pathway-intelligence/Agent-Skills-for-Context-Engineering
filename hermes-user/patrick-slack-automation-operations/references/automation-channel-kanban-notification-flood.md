# Automation Channel Kanban Notification Flood

## Pattern

A user reports that Patrick sent dozens of messages in an automation/free-response Slack channel. Do not assume the automation-intake agent invoked dozens of times.

Observed failure shape:

- Slack channel is correctly scoped as a free-response channel, with `SLACK_REQUIRE_MENTION=true` still enabled globally.
- Patrick gateway/container recently restarted or flapped.
- Patrick Kanban router/watchdog replays historical terminal events into Slack.
- Messages look like `Patrick Kanban ... worker crashed; dispatcher will retry`.
- Bursts group tightly by minute (for example 78 in one minute, then 40 after another restart).

## Triage

1. Check Slack config first:
   - `SLACK_ALLOWED_CHANNELS`
   - `SLACK_FREE_RESPONSE_CHANNELS`
   - `SLACK_REQUIRE_MENTION`
2. Use Slack history for the configured channel to count bot vs human messages and group by minute. Confirm whether snippets are automation-intake replies or Kanban infrastructure notifications.
3. Check Patrick container health/restarts and logs for startup flapping.
4. Check Kanban router/watchdog code and state cursor (`patrick-kanban-router-state.json` or equivalent) before changing Slack free-response policy.

## Containment

- Fix gateway/container flapping first.
- Suppress or rate-limit Slack posts for retry-class Kanban events (`crashed`, `timed_out`). Prefer logs/dashboard or an aggregate summary.
- Preserve enough evidence, then advance notifier/watchdog cursors to each active `pat-*` board's current max `task_events.id` so stale crash events do not replay.
- Restart once and watch at least one watchdog interval.

## Durable Fix Principles

- Human Slack channels should get actionable terminal/user states (`completed`, `blocked`, `gave_up`) or aggregated incident summaries.
- Per-worker retry events are operational noise; posting each retry creates alert storms after restarts.
- Keep automation-intake policy separate from Kanban notification policy when debugging floods.
