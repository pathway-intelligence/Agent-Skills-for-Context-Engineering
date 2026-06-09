# Patrick per-request Kanban routing

Use when modifying or debugging Patrick's request-to-Kanban behavior on `hermes-patrick.exe.xyz`.

## Desired behavior

- Each normal authorized gateway user turn/session gets a dedicated Kanban board instead of dumping all work into the default/current board.
- Follow-ups in the same gateway session stay on the same board.
- `/new`, a new Telegram topic/lane, or any new session creates a new board.
- Patrick's own orchestration must be visible on the board, not only Patapop worker cards.
- Color differentiation should use board metadata when per-card colors are unavailable. Patrick purple used in the implementation: `#a855f7`.

## Safe implementation pattern

Prefer a Hermes plugin hook over global board switching.

Why: `hermes kanban boards switch <slug>` mutates the shared current-board pointer and is race-condition soup when multiple chats/tasks are active. Kanban tools already accept an explicit `board` argument, so route per request with explicit board slugs.

Implementation used for Patrick:

1. Bundle a user plugin under `hermes-patrick/plugins/patrick-kanban-router/` with:
   - `plugin.yaml` declaring `pre_gateway_dispatch`
   - `__init__.py` registering `ctx.register_hook("pre_gateway_dispatch", callback)`
2. In the hook:
   - skip internal events, slash commands, empty text, and unauthorized users
   - call `session_store.get_or_create_session(source)` to get stable `session_id/session_key`
   - derive a deterministic board slug from platform + session id + short hash
   - call `hermes_cli.kanban_db.create_board(slug, name=..., icon="Bot", color="#a855f7")`
   - create an idempotent Patrick orchestration card with `kb.create_task(..., assignee="patrick", created_by="patrick-kanban-router", initial_status="running", idempotency_key=f"patrick-orchestration:{session_id}")`
   - rewrite inbound text with a `[Patrick Kanban routing]` block containing board slug and Patrick card id
3. In Patrick SOUL / `patrick-kanban-orchestrator`, require:
   - every `kanban_*` tool call that accepts `board` must pass the injected board slug
   - `kanban_comment(board=..., task_id=<Patrick card>)` for kickoff/progress/blockers/final status
   - `kanban_create(board=..., ...)` for Patapop worker/reviewer cards
   - do not make Patapop worker cards children of the Patrick orchestration card, because the Patrick card stays `running` until the end and child dependencies would block dispatch
   - `kanban_complete(board=..., task_id=<Patrick card>, ...)` when the request is fully handled
4. In `start.py`:
   - create `HERMES_HOME/plugins`
   - copy bundled plugin directories from package `plugins/` into `HERMES_HOME/plugins`
   - add `patrick-kanban-router` to `plugins.enabled`

## Verification checklist

Inside a venv/local repo:

```bash
python -m compileall -q src plugins
```

After deploying to `hermes-patrick.exe.xyz`:

```bash
curl -fsS http://127.0.0.1:8081/health
curl -fsS http://127.0.0.1:8081/ready
```

Inside the live container:

```bash
/opt/hermes/.venv/bin/hermes plugins list --plain | grep patrick-kanban-router
grep -n "patrick-kanban-router" /var/data/hermes/config.yaml
ls -la /var/data/hermes/plugins/patrick-kanban-router
```

Runtime smoke-test approach:

- run the plugin with a temporary `HERMES_HOME`
- fabricate a minimal authorized `MessageEvent` source with `platform.value`, `chat_id`, `user_id`, `user_name`
- call `_pre_gateway_dispatch(event=..., gateway=..., session_store=...)`
- assert returned action is `rewrite`
- assert rewrite contains `Board slug:` and `Patrick orchestration card:`
- use `hermes_cli.kanban_db.list_boards()` and `list_tasks()` to assert:
  - board slug exists
  - board color is `#a855f7`
  - exactly one Patrick orchestration card exists

## Pitfalls

- Do not use global board switching for per-chat routing; use explicit `board` args.
- Do not assign a dispatcher-ready task to Patrick recursively. Seed Patrick's card as a visible orchestration record, not as work that should spawn another Patrick.
- Do not make worker cards depend on Patrick's orchestration card; it remains running until the whole request is done.
- Per-card color may not exist in Hermes Kanban; board metadata color and title prefixes/emoji are the safe path.
- The `pre_gateway_dispatch` hook fires before core authorization, so the plugin must check `gateway._is_user_authorized(source)` before creating boards.
