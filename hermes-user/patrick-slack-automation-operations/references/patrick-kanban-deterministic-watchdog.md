# Patrick Kanban deterministic watchdog pattern

Use this when Patrick's Slack/Kanban workflow is not deterministic enough: no automatic Slack updates, no automatic resume after Patapop handoffs, or boards only progress after the user asks `?` / `status`.

## Problem shape

Symptoms:
- Patrick-created Kanban cards do not notify Slack because they bypass `/kanban create` auto-subscribe behavior.
- Worker cards complete/block with useful handoffs, but no agent wakes up to integrate/review unless the user manually asks.
- Slack join/system events create useless Patrick boards.
- Board names mutate to the last follow-up message, making the UI misleading.

Root cause:
Kanban is durable state, not magic polling. Agent instructions are not enough. The deterministic layer must write subscriptions and future continuation cards itself.

## Deterministic router/watchdog responsibilities

A Patrick Slack Kanban router/watchdog should:

1. Filter Slack/system noise before creating boards.
   - Ignore text/subtypes like `has joined the channel`, channel leave/join, bot/system message changes.
2. Store delivery metadata on the root card body.
   - Platform, user, user ID, chat, chat ID, thread ID, session.
3. Subscribe programmatically-created cards.
   - Add rows to `kanban_notify_subs` for root and worker cards.
   - Use `(task_id, platform, chat_id, thread_id)` as the identity.
   - Set `notifier_profile` to the dispatch-owning profile, usually `default`.
   - Set `last_event_id` to the current max event id when backfilling, so old events do not spam the channel.
4. Post concise Slack updates for new terminal events if relying on direct watchdog delivery.
   - `completed`, `blocked`, `gave_up`, `crashed`, `timed_out`.
   - Include board slug, task id, title, assignee, and first line of summary/reason.
5. Create continuation cards when Patrick must resume.
   - If root is not final, workers are done/blocked/review-required, and no active/continuation card exists, create `continue Patrick orchestration for <root_id>`.
   - Assign to a real spawnable profile, usually `default`.
   - Use `goal_mode=true` with a small turn budget if supported.
   - Body must instruct: inspect handoffs, review/integrate branches, validate, open/update PR/report, comment root, complete/block root.
6. Verify with DB state, not vibes.
   - `kanban_notify_subs` has rows for the relevant board/card(s).
   - Continuation card exists when worker handoffs need integration.
   - Gateway/container logs show no plugin tracebacks after restart.

## Common pitfalls

- Do not rely only on Patrick's prompt saying "create a continuation card". Models forget. Add a deterministic watchdog fallback.
- Do not subscribe with cursor `0` when backfilling old boards unless you intentionally want old terminal events replayed into Slack.
- Do not scan every ancient board for continuations. Scope by recent activity and/or platform to avoid resurrecting old Telegram/Slack work.
- `kanban_db.create_task(initial_status=...)` may only accept a narrow set such as `running`/`blocked` on older Hermes builds; verify `VALID_INITIAL_STATUSES` before using `ready`.
- If a plugin is bootstrapped from an app source directory into `HERMES_HOME/plugins`, patch both the source plugin and the copied runtime plugin, then restart. Fix ownership of the destination tree so bootstrap copy can overwrite files and `__pycache__`.

## Verification snippets

Inside the Patrick container:

```bash
export HERMES_HOME=/var/data/hermes
python3 - <<'PY'
import sqlite3, glob
subs = 0
for db in glob.glob('/var/data/hermes/kanban/boards/pat-slack*/kanban.db'):
    con = sqlite3.connect(db); con.row_factory = sqlite3.Row
    try:
        subs += con.execute('select count(*) c from kanban_notify_subs').fetchone()['c']
    except Exception:
        pass
    con.close()
print('slack_notify_subs', subs)
PY
```

Check one board:

```bash
python3 - <<'PY'
import sqlite3
slug='pat-slack-...'
p=f'/var/data/hermes/kanban/boards/{slug}/kanban.db'
con=sqlite3.connect(p); con.row_factory=sqlite3.Row
print('tasks')
for r in con.execute('select id,title,status,assignee,created_by from tasks order by created_at'):
    print(dict(r))
print('subs')
for r in con.execute('select * from kanban_notify_subs'):
    print(dict(r))
PY
```

Expected outcome: real Slack work boards have notify rows and either active worker cards or a `default` continuation card; finished boards have the root done/archived.