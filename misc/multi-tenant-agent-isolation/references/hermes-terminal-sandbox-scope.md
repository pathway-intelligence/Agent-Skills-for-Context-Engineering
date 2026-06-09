# Hermes terminal-backend sandbox lifecycle & isolation scope

When a Hermes service uses a remote terminal backend (Daytona / Docker / Modal)
for `terminal` + `execute_code`, you need to know the sandbox's LIFECYCLE
(ephemeral vs persistent) and its ISOLATION SCOPE (who shares one filesystem).
This determines whether "shared files" works as intended and whether two tenants
on the same service can read each other's `/workspace`. Verified by reading
`tools/environments/daytona.py` + `tools/terminal_tool.py` in the Hermes source.

## The definitive answer: NOT ephemeral, NOT per-call. One long-lived sandbox per Hermes PROCESS.

Chain of facts (Daytona backend; Docker/Modal follow the same task_id keying):

1. **task_id collapses to `"default"`.** Normal agent turns pass `task_id=None`.
   `_resolve_container_task_id()` (terminal_tool.py) maps both `None` AND
   `delegate_task` subagent IDs back to `"default"` — deliberately, so subagents
   share the parent's one container (one bash, one /workspace, one set of
   installed packages). Only RL/benchmark env-overrides get a distinct id.
   ⟹ a SINGLE sandbox key per Hermes process.

2. **Sandbox name is derived deterministically from that key.**
   `labels = {"hermes_task_id": task_id}`, `sandbox_name = f"hermes-{task_id}"`
   → `"hermes-default"`. Same name every time.

3. **persistent=true ⟹ get-or-resume, not create-fresh.** With
   `HERMES_TERMINAL_PERSISTENT=true` (`terminal.container_persistent`), startup
   does `daytona.get("hermes-default").start()` to RESUME the existing sandbox;
   only creates a new one if none exists. `auto_stop_interval=0` on create =
   never self-expires.

4. **Cleanup STOPS, does not DELETE (on persistent).**
   - persistent → `sandbox.stop()` → log says "filesystem preserved".
   - non-persistent → `daytona.delete()` → gone.
   So files written to `/workspace` survive across turns, sessions, AND Render
   redeploys — as long as the Daytona sandbox isn't manually deleted / GC'd.

Net: per call? No. Per session? No. It's **per-Hermes-process** — one sandbox
named `hermes-default`, resumed each time, filesystem preserved, stopped (not
destroyed) when idle.

## Two filesystems, two scopes — don't conflate them

A Hermes-on-Render-per-business deployment (the Patty pattern) has TWO durable
filesystems with DIFFERENT storage and scope:

- **Render persistent disk** (`/opt/render/project/.data` = `HERMES_HOME`):
  holds profile `config.yaml`, `memories/`, `sessions/`, the profile registry.
  Lives on the Render service's attached disk.
- **Daytona sandbox `/workspace`** (`HERMES_TERMINAL_CWD`): the credential-free
  analysis / report scratch space. Lives in Daytona's cloud, keyed to
  `hermes-default`. Hermes syncs `~/.hermes` between host and sandbox
  (`sync_back` on cleanup), but `/workspace` content lives in the sandbox.

The durable SOURCE OF TRUTH for tenant data is still the database (via the MCP
tools), NOT `/workspace`. Treat `/workspace` as scratch that happens to persist.

## The isolation caveat (ties into Layer 4 of the main skill)

Because the sandbox is **one shared `hermes-default` per process**, every user
who hits that process shares the SAME `/workspace`. Implications:

- **Single-tenant-per-service** (one Render service per business, e.g.
  `patty-hermes-ggiata`): fine — the whole process is one business, so the
  shared sandbox IS the tenant boundary. ✓
- **Multi-user within one service** (several users' Telegram DMs routed to one
  gateway process, even across distinct Hermes PROFILES): they share the SAME
  Daytona sandbox and `/workspace`. Files one user writes are visible to
  another. The profile boundary isolates memory/sessions/config on the Render
  disk, but NOT the terminal-backend `/workspace`. ✗ if users must not see each
  other's uploaded files / generated reports.

So before claiming "files are isolated per tenant," confirm the deployment is
one-process-per-tenant. If multiple tenants share a process and need isolated
scratch, you need a per-tenant `task_id` (env-override path) or per-tenant
service — the default `"default"` collapse will leak scratch files across them.
This is the execution-layer (Layer 4) analogue of the DB-layer RLS question:
process-per-tenant gives you scratch isolation for free; shared-process does not.

## How to check a live deployment

- Blueprint / service env: `HERMES_TERMINAL_BACKEND`, `HERMES_TERMINAL_PERSISTENT`,
  `HERMES_TERMINAL_CWD`. persistent=true + one service per business = isolated &
  durable scratch.
- Source of truth in Hermes: `tools/environments/daytona.py`
  (`_persistent`, `sandbox_name`, `cleanup`) and
  `tools/terminal_tool.py::_resolve_container_task_id`.
