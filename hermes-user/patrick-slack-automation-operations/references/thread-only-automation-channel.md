# Patrick automation channel thread-only and Kanban notification flood guard

Session lesson from setting up `#automations` as an always-on Patrick intake channel.

## Desired channel behavior

- Every normal human top-level message in the automation channel should trigger Patrick without an @mention.
- Patrick's visible response must go into that message's Slack thread.
- Patrick must never broadcast thread replies into the main channel.
- Main channel stays an intake/audit feed; detailed discussion and status belong in threads.

Recommended env:

```bash
SLACK_ALLOWED_CHANNELS=<channel_id>
SLACK_FREE_RESPONSE_CHANNELS=<channel_id>
SLACK_REQUIRE_MENTION=true
SLACK_REPLY_IN_THREAD=true
SLACK_REPLY_BROADCAST=false
```

Hermes Slack adapter behavior: for channel messages, the adapter falls back to the incoming top-level message `ts` as `thread_ts`, so with `reply_in_thread=true` normal replies should thread automatically.

## Direct Slack helper pitfall

Custom Patrick plugins/watchdogs can bypass the Slack adapter by calling `chat.postMessage` directly. Those helpers must require a non-empty `thread_id`/`thread_ts`:

```python
def _send_slack(chat_id: str, text: str, thread_id: str = "") -> bool:
    if not token or not chat_id:
        return False
    if not thread_id:
        logger.info("suppressed main-channel Slack message with no thread_id")
        return False
    payload = {"channel": chat_id, "text": text, "thread_ts": thread_id}
```

If the helper posts without `thread_ts`, Slack writes into the main channel even when the main Hermes adapter is configured for thread replies.

## Kanban crash flood lesson

A Patrick Kanban watchdog replayed stale `crashed`/`timed_out` task events after a restart and posted dozens of `worker crashed; dispatcher will retry` messages into `#automations`. Treat retry/crash events as logs/dashboard state, not human Slack notifications.

Guardrails:

- Do not Slack-post per-task `crashed` or `timed_out` retry events.
- Keep `completed`, `blocked`, and `gave_up` as possible human-facing terminal notifications, preferably in-thread.
- After fixing a replay/flood issue, advance the watchdog cursor/state to current max event IDs for affected boards so stale events do not replay.
- If Patrick flaps during Slack intake, check boot logs for restart loops before blaming the free-response channel.

## Verification

- Check env and generated config for `reply_in_thread: true` and `reply_broadcast: false`.
- Inspect live/custom plugin code for direct `chat.postMessage` calls.
- Use Slack history to count bot messages by minute and confirm no new main-channel bot messages after the fix.
- Confirm Patrick health reports `gateway_ready: true` after restart.
