---
name: pathway-hermes-exedev-agents
description: Analyze, clone, deploy, and troubleshoot Pathway's Dockerized Hermes agent runtimes on exe.dev VMs, especially Patricia-style agents and new sibling agents such as Patrick.
version: 1.0.0
author: Hermes Agent
license: private
platforms: [macos, linux]
metadata:
  hermes:
    tags: [pathway, hermes, exe-dev, docker, github-actions, doppler, slack, telegram, linear, granola]
    related_skills: [using-exe-dev, hermes-agent, gateway-platform-onboarding]
---

# Pathway Hermes exe.dev Agents

Use this skill when the user asks about Pathway's Patricia-style Hermes agent runtime on `*.exe.xyz`, how it is deployed, how to clone it for another named agent, or how to explain its architecture. This is for Dockerized Hermes gateway agents on exe.dev VMs, not the Render-hosted per-business Patty agents.

## Mental model

Keep the plates separate:

1. **Vercel web/API apps** — browser products, usually React/Vite + FastAPI serverless routes.
2. **Shared app code** — root-level `api/`, `services/`, and `models/` copied into sub-apps at build time when Vercel root is a subdirectory.
3. **Hermes agent runtime** — Docker container on an exe.dev VM, running `hermes gateway run`, with Slack/Telegram/API-server/MCP tools.

Do not conflate a Vercel app with a Hermes agent. If the user wants “another Patricia” for agent/chat work, usually clone only the Hermes runtime. Add a web app only if the new agent needs a browser UI or public API.

## Patricia-style repo shape

A typical Pathway Hermes exe.dev agent has:

```text
hermes-<agent>/
  Dockerfile
  README.md
  .env.example
  requirements.txt
  src/hermes_<agent>/
    __init__.py
    start.py
    config.py
    health.py
    <optional>_mcp_server.py
  deploy/exe-dev/
    docker-compose.yml
    deploy-<agent>.sh
.github/workflows/deploy-hermes-<agent>.yml
```

The Docker image usually extends `nousresearch/hermes-agent:latest`, installs small wrapper deps into `/opt/hermes/.venv`, sets `HERMES_HOME=/var/data/hermes`, sets `HERMES_TERMINAL_BACKEND=local`, and starts `python -m hermes_<agent>.start`.

## Production deploy shape

GitHub Actions should:

1. Trigger on pushes to `main` that touch `hermes-<agent>/**` or the deploy workflow.
2. SSH to the actual exe.dev VM hostname with `EXE_SSH_PRIVATE_KEY`.
   - Do not assume the host is exactly `<agent>.exe.xyz`; Patrick used `hermes-patrick.exe.xyz`.
3. Stream the repo checkout to `/srv/<agent>/deploy-checkouts/<agent>`.
4. Run `hermes-<agent>/deploy/exe-dev/deploy-<agent>.sh` with `<AGENT>_SKIP_GIT=1`/equivalent skip-git env for pre-synced checkouts.

The VM-side deploy script should:

1. Use app root `/srv/<agent>`.
2. Support two env-loading modes:
   - Doppler mode: read `/srv/<agent>/doppler-tokens/prd.token`, download `<agent>/prd`, and write `/srv/<agent>/env/<agent>.env`.
   - Manual env mode: when `<AGENT>_SKIP_DOPPLER=1`, skip Doppler and use an existing `/srv/<agent>/env/<agent>.env` directly.
3. Validate required env keys before restarting, regardless of env-loading mode.
4. Reject `DAYTONA_*` env vars so the runtime stays VM-local.
5. Build and restart Docker Compose.
6. Verify `http://127.0.0.1:<host_port>/health` and `/ready`.
7. Assert VM-local terminal execution (`HERMES_TERMINAL_BACKEND=local`, `TERMINAL_ENV=local`) so the runtime does not accidentally depend on external terminal backends.

## One-time VM prerequisites

Manual env mode, useful before Doppler access exists:

```bash
mkdir -p /srv/<agent>/env /srv/<agent>/data/hermes /srv/<agent>/workspace
install -m 600 /dev/null /srv/<agent>/env/<agent>.env
nano /srv/<agent>/env/<agent>.env
```

Run deploys with `<AGENT>_SKIP_DOPPLER=1` until Doppler is ready. The GitHub workflow can temporarily default this flag to `1` so pushes use the pre-created VM env file.

Doppler mode, when access is available:

```bash
mkdir -p /srv/<agent>/doppler-tokens
chmod 700 /srv/<agent>/doppler-tokens
# write Doppler service token scoped to project <agent>, config prd:
# /srv/<agent>/doppler-tokens/prd.token
chmod 600 /srv/<agent>/doppler-tokens/prd.token
```

### Migrating a manual-env agent to Doppler-source (remove SKIP_DOPPLER)

When an agent (e.g. Patrick) runs in manual-env mode and you want Doppler to become
the source of truth, do it in this order — and verify Doppler is COMPLETE first,
because the deploy script's `required_env` completeness check fails the deploy
otherwise:

1. **Create a clean Doppler project/config and load the VM env into it.** Prefer a
   SEPARATE project (`patrick`) over a branch-config under a sibling (`patricia`):
   creating a branch config under another project's environment SEEDS it from that
   project's root config, contaminating it with the sibling's identity vars
   (`PATRICIA_TEAM_ID`, etc.). A fresh project loads exactly your vars, nothing else.
   Load with `doppler secrets upload <file> --project <p> --config prd`; verify the
   count matches the source env (watch for duplicate keys in the source file).
2. **Reconcile values before flipping.** Doppler will OVERWRITE the VM env file on
   deploy, so any key whose Doppler value differs from the live working VM value
   gets swapped in. Diff every secret (read the VM env file in Python, compare to
   `doppler secrets get ... --plain`); push the VM's CURRENT working value into
   Doppler for any mismatch (e.g. a rotated `OPENROUTER_API_KEY`). Confirm all
   `required_env` keys are present in the Doppler download.
3. **Mint + install a service token:**
   `doppler configs tokens create <name> --project <p> --config prd --plain`, pipe
   it to `/srv/<agent>/doppler-tokens/prd.token` via SSH stdin (never argv — avoids
   leaking/quoting), `chmod 600`. Verify it downloads:
   `curl -u "$(cat prd.token):" https://api.doppler.com/v3/configs/config/secrets/download?format=docker`.
4. **Redeploy from Doppler now** to prove it works:
   `PATRICK_SKIP_DOPPLER=0 PATRICK_SKIP_GIT=1 bash .../deploy-<agent>.sh HEAD`.
   The script overwrites `/srv/<agent>/env/<agent>.env` from Doppler and recreates
   the container. Back up the VM env first. Verify the container's loaded env +
   clean gateway start.
5. **Flip the CI default** `<AGENT>_SKIP_DOPPLER` from `1` → `0` in
   `.github/workflows/deploy-hermes-<agent>.yml` (and any tar-deploy script) via a
   repo PR — otherwise the next GitHub Actions run reverts to the local-file mode.
   The VM being Doppler-wired and the CI default are two separate switches.

A container `restart` does NOT reload `env_file`; use
`docker compose up -d --force-recreate <service>`.

Use direct VM SSH (`ssh <actual-host>.exe.xyz`) for shell work. Use `ssh exe.dev ...` only for exe.dev lifecycle commands.

## Cloning Patricia to a sibling agent

When cloning `hermes-patricia` to a new agent such as Patrick, do a full identity rename. Do not leave Patricia names in env vars, paths, package names, Honcho peers, or compose project names.

Checklist:

- `hermes-patricia` → `hermes-<agent>`
- `hermes_patricia` → `hermes_<agent>`
- `Patricia` → `<Agent>`
- `patricia` → `<agent>` where it is a service/domain/path identifier
- `PATRICIA_` → `<AGENT>_`
- `/srv/patricia` → `/srv/<agent>`
- `patricia.exe.xyz` → `<agent>.exe.xyz`
- `patricia.env` → `<agent>.env`
- `deploy-patricia.sh` → `deploy-<agent>.sh`
- compose project/image/container names → `<agent>` equivalents
- Honcho defaults: `HONCHO_PEER_NAME=<agent>`, `HONCHO_AI_PEER=<agent>`, workspace defaults include `<agent>`

## Env separation rules

Keep each agent's identity and memory isolated:

- Separate Doppler project/config where practical, e.g. `<agent>/prd`.
- Separate Slack app/bot if the bot should appear as that agent.
- Separate Telegram bot token if Telegram identity differs.
- Separate Honcho workspace/peer names to prevent memory contamination.
- Separate VM app root, data dir, workspace dir, and compose project.

Shared provider keys are fine when intended (`OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `LINEAR_API_KEY`, etc.), but identity-bearing env vars should be agent-specific.

## When a web/Vercel clone is also needed

If the new agent needs a browser UI/API, create a sibling Vercel app directory such as `<agent>/` with its own `vercel.json`, `package.json`, `api/main.py`, and `web/`. Mirror the CRM build-copy pattern only when it reuses root-level `api/`, `services/`, and `models/`.

Pitfall: Patricia's shared auth historically reads `PATRICIA_API_KEY`. If cloning a Vercel backend for another agent, generalize the dependency to `INTERNAL_API_KEY` or support `<AGENT>_API_KEY`; otherwise the new app wears Patricia's apron and auth/debugging gets confusing.

## Generated soul and skill access

Patricia-style wrappers generally generate `SOUL.md` at startup. The durable edit point is `build_soul(config)` in `src/hermes_<agent>/start.py`, not the generated runtime file under `HERMES_HOME`. If the user asks where persona changes live, inspect the wrapper first.

For Slack coding agents, verify both tools and skills:

- `platform_toolsets.slack` should include `hermes-slack` and `skills` unless intentionally restricted.
- `hermes-slack` already resolves to practical coding tools: terminal, file read/write/search/patch, browser automation, web search, delegation, session search, and todo.
- Builtin Hermes skills are available from the base image, but the user's private/custom local profile skills are not automatically copied. Bundle or install any Pathway-specific skills the sibling agent needs.
- Having skills installed does not guarantee the persona will consult them. If the agent should always load relevant skills before coding, put that instruction explicitly in `build_soul()`.

## OpenAI provider pitfall

When wiring OpenAI as the root model for Patrick-style wrappers, use an explicit custom provider block with `transport: chat_completions`. A plausible-looking `openai-api` provider or `openai_chat` transport can route through the wrong path and produce OpenAI 400s such as `Encrypted content is not supported with this model`.

Known-good generated config:

```yaml
model:
  provider: openai
  default: gpt-4o-mini
providers:
  openai:
    name: OpenAI
    base_url: https://api.openai.com/v1
    key_env: OPENAI_API_KEY
    transport: chat_completions
```

Verify from inside the container with `/opt/hermes/.venv/bin/hermes chat -q 'reply with exactly: OPENAI_OK' --provider openai --model gpt-4o-mini -Q` before claiming OpenAI is fixed.

See `references/patrick-openai-and-skills.md` for the concrete Patrick debugging notes: generated `SOUL.md` paths, the OpenAI transport fix, and how to verify builtin vs local skill availability.

See `references/patrick-github-dashboard-and-kanban.md` for Patrick-specific hardening notes: GitHub App token minting, private-key mount permissions, stable `HERMES_INTERNAL_API_KEY` when gateway + dashboard share `HERMES_HOME`, secure SSH-tunneled `hermes dashboard`, and the recommended Kanban worker shape.

See `references/patrick-skill-curation.md` before recommending external/general skills for Patrick. Patrick is a Slack-facing engineering orchestrator with fixed Patapop worker/reviewer profiles, so candidate skills should be mapped into Patrick root vs Patapop coder vs Patapop reviewer responsibilities instead of installed as a long flat list.

## Multi-business agents (hermes-patty): per-VM-per-business linking

CORRECTION (2026-06, user-confirmed): hermes-patty is deployed ONE VM PER BUSINESS, not one VM serving many. Each Patty VM serves a SINGLE business, pinned by `PATTY_DEPLOYMENT`. The `${PATTY_DEPLOYMENT}` parameterization exists so the SAME compose/script template can stamp out one container per box — it is NOT a live multi-tenant switch you flip on a shared VM. Known boxes:
- `hermes-patty.exe.xyz` -> Green Collective (business_id `386fe3ae-dee7-4a19-9cd7-d6e0c12af341`, slug `green-collective`)
- `hermes-patty-erose.exe.xyz` -> E+ROSE (business_id `3c773c27-d937-4091-843b-4fa67318609d`, slug `e-rose`)

Hostname pattern: `hermes-patty[-<slug>]`. Watch word order — "patty-hermes-erose" does NOT resolve; the real name is `hermes-patty-erose`. DNS-probe variants (`host <name>.exe.xyz`) before concluding a box is missing.

TEAM-VM VISIBILITY GOTCHA: some Patty VMs are team-owned. A non-admin with access can SSH directly (`ssh hermes-patty-erose.exe.xyz`) but the box will NOT appear in `ssh exe.dev ls` — and `ls --a` (team VMs) is admin-only. So "it's not in my VM list" does NOT mean the box doesn't exist. Confirm via direct SSH / DNS, not the lobby list.

Per-business deploy shape (each VM independently — the parameterized template):

- Deploy script is `deploy/exe-dev/deploy-business.sh <business> [git-ref]`, not `deploy-<agent>.sh`.
- Compose is fully parameterized by `${PATTY_DEPLOYMENT}` — the IMAGE, the `env_file`, and the volume paths all key off it:
  `image: pathway/patty-python-${PATTY_DEPLOYMENT}:local`, `env_file: /srv/patty/env/${PATTY_DEPLOYMENT}.env`, `volumes: /srv/patty/${PATTY_DEPLOYMENT}-python/hermes`.
- `deploy-business.sh` sets `export PATTY_DEPLOYMENT="$business"`, pulls per-business secrets from Doppler using `/srv/patty/doppler-tokens/<business>.token` (+ a shared `vm-shared.token`), GENERATES `/srv/patty/env/<business>.env`, then brings compose up.
- `deploy/exe-dev/businesses.yaml` is a REGISTRY of all configured businesses (business_id, slug, name, patty_user_id, patty_email, restaurant_ids, extra_tool_groups). It is consumed ONLY by the deploy script to populate the generated env file. It is NOT read by the running container.

### Source of truth: the live container env, not the YAML

To answer "which business is this VM serving RIGHT NOW", read the running container's env, never businesses.yaml (which lists ~10 businesses, only one of which is live):

```bash
ssh hermes-patty.exe.xyz 'docker ps --format "{{.Names}} {{.Image}} {{.Status}}"'
ssh hermes-patty.exe.xyz 'docker exec $(docker ps -q | head -1) sh -c "env | grep -iE \"PATTY_BUSINESS|PATTY_SLUG|PATTY_RESTAURANT|PATTY_USER\""'
```

The container name and image both embed the deployment slug (e.g. `green-collective-hermes-patty-1`, `pathway/patty-python-green-collective:local`), and `PATTY_BUSINESS_ID` / `PATTY_BUSINESS_SLUG` are the authoritative answer.

To resolve a UUID → business, grep businesses.yaml (that IS the right lookup for "what business is this id"):

```bash
ssh hermes-patty.exe.xyz 'grep -n -B2 -A8 "<uuid>" /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev/businesses.yaml'
```

### PITFALL: editing files does NOT relink a running container

If the user says "I fixed the linking and it's still wrong", check immediately whether the container was actually recreated — `docker ps` STATUS uptime that predates their edit means their change never took effect. Editing `businesses.yaml`, `docker-compose.yml`, or even the env file does nothing to a live container. You MUST redeploy:

```bash
ssh hermes-patty.exe.xyz
cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev
bash deploy-business.sh <business> origin/main
```

And to switch to ANY business other than the one already deployed, that business needs its prerequisites present FIRST, or the deploy fails: `/srv/patty/doppler-tokens/<business>.token`, the shared `/srv/patty/doppler-tokens/vm-shared.token`, and a businesses.yaml entry with PATTY_BUSINESS_ID etc. If `/srv/patty/env/` contains only one `<business>.env`, that's a strong signal only one business has ever been deployable on this VM.

When a user reports a vague "still broken / dog poop", do NOT guess the failure class. Pull `docker ps` (uptime + slug), the live container env, and the env-file listing, THEN ask which of these they mean: (a) wrong business should be served → redeploy with the right name+token; (b) edited files expecting the live container to change → must redeploy; (c) right business but wrong data/behaviour → linking is a red herring, debug the data.

See `references/patty-multi-business-linking.md` for the full deploy-business.sh env-key map and a switch-business recipe.

### Debugging "Something went wrong. Please try again." (Patty /patty chat)

This generic error string is the FRONTEND/agent fallback when a tool call inside the run throws — NOT a box-down symptom. The container can be perfectly healthy (HTTP 200 on `/`, clean startup logs) and still emit this on every message because a specific MCP tool errors mid-run. Do not chase deploy/linking for this; chase the tool error.

Diagnosis path (do this, don't guess):

```bash
# 1. Confirm the box itself is fine — health + uptime
ssh <patty-vm>.exe.xyz 'cid=$(docker ps -q|head -1);
  curl -sS -m10 -o /dev/null -w "HTTP %{http_code}\n" http://127.0.0.1:8080/;
  docker ps --format "{{.Names}} {{.Status}}"'

# 2. Grep the container log for the FAILING TOOL (this is where the real error hides)
ssh <patty-vm>.exe.xyz 'docker logs --since 60m $(docker ps -q|head -1) 2>&1 \
  | grep -iE "error|exception|traceback|returned error|tool .* error" | tail -40'
```

The give-away line looks like:
`WARNING agent.tool_executor: Tool mcp_patty_mcp__database__execute_sql returned error (...): {"error": "..."}`
That `{"error": ...}` is the actual cause the user couldn't see.

KNOWN BUG — scoped SQL `%` placeholder crash: if the failing tool is `mcp__database__execute_sql` and the error is `only '%s', '%b', '%t' are allowed as placeholders, got '%'`, it's a psycopg parameter-binding bug in `_execute_scoped_sql` (hermes-patty `src/hermes_patty/compat_tools.py`, ~line 323). The code does:
`cursor.execute(f"select * from ({sql}) as patty_query_result limit %s", (row_limit + 1,))`
The agent's `{sql}` is f-string-injected FIRST, so if it contains a `LIKE '%...%'`, psycopg then parses the stray `%` in the same string as a broken placeholder and throws. Fix: drop the bound `%s` and inline the already-sanitized int limit:
`cursor.execute(f"select * from ({sql}) as patty_query_result limit {int(row_limit) + 1}")`
(Alternative `sql.replace('%','%%')` works but is uglier; prefer inlining the int.) This line is identical across all Patty business deploys, so it breaks every box — fix it in the patty repo (PR), not just one VM's checkout. A VM checkout hot-patch needs a `docker compose up -d --build` to take effect; redeploying the same image alone won't pick up an uncommitted edit.

### Serving /patty web chat from a Patty VM (api_server, not Render)

A Patty exe.dev VM runs gateway-mode-only by default: Telegram (outbound) + cron +
MCP + a GET-only HEALTH server on the published port. There is NO inbound HTTP chat
endpoint, so pathway-web `/patty` POSTs return `501 Unsupported method ('POST')`
(Python http.server). To serve `/patty` from the VM (no Render), ENABLE Hermes's
built-in **api_server** platform (OpenAI-compatible `/v1/chat/completions`):
`API_SERVER_ENABLED=true`, `API_SERVER_HOST=0.0.0.0` (NOT 127.0.0.1 — must publish),
`API_SERVER_PORT=8765`, `API_SERVER_KEY=*** (mandatory: the gateway refuses a
`0.0.0.0` bind without a key). Read the UN-prefixed `API_SERVER_*` names; the
`HERMES_API_SERVER_*` names in old compose are stale and force localhost.

TWO-DOOR AUTH: a server-to-server POST to a private exe.dev VM crosses (1) the
exe.dev proxy wall — needs a VM-scoped token in `X-Exedev-Authorization: Bearer ***   minted via `ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=<unique> --json`
(scoped to ONE VM — each business needs its own); the `?share=` link does NOT auth
machine POSTs — then (2) the api_server key in `Authorization: Bearer *** Keep
the VM `set-private`; "public" is not needed.

PROXY-PORT TRAP (the 503): the exe.dev proxy forwards to ONE host port
(`ssh exe.dev share show <vm> --json` → `"port"`, authoritative over the dashboard
UI). The container must PUBLISH the api_server to THAT port or you get 503.
Tell-tale: `/health` is 200 locally on the box but 503 through the proxy with a
valid token = port mismatch, not auth. Fix with `ssh exe.dev share port <vm> <port>`
or normalize all VMs to one port (we used 8000).

pathway-web route: use SEPARATE per-business maps keyed by business_id — keep
`PATTY_HERMES_SERVICE_URLS` (Render wrappers, `/api/chat/stream`, JWT, no key)
unchanged; add `PATTY_HERMES_DIRECT_URLS` (direct Hermes, `/v1/chat/completions`),
`PATTY_HERMES_DIRECT_KEYS`, and per-business `EXEDEV_VM_TOKENS` (token maps, because
tokens are VM-scoped). Translate the OpenAI SSE → the UI's NDJSON `{type:'token'}`
events; emit only `token` (the UI APPENDS `assistant` text, so a final full-text
event duplicates the message). These pathway-web envs live in the `pathway-web`
Doppler project and SYNC to Vercel — not hand-entered in the Vercel UI.

PERSISTENCE: the api_server config must go in SOURCE (deploy-business.sh env-key
lists + committed compose port-publish + Doppler), not hand-edited on the VM —
`deploy-business.sh` regenerates env from a fixed key list and checks out a clean
compose every run, wiping hand edits (broke prod once). Put `ENABLED/HOST/PORT` in
`optional_shared_env` (shared Doppler `prd_vm_shared`) and `API_SERVER_KEY` in
`optional_business_env` (per-business `prd_prod_<biz>`). GitHub Actions
auto-redeploys all businesses on merge.

See `references/patty-web-chat-via-apiserver.md` for the full env table, the
route.js adapter shape, the identity-greeting caveat, Doppler layout (the branch
configs do NOT inherit from `prd` root), and the Python-based auth-probe pattern
that sidesteps shell-quoting corruption of `Bearer`/token literals.

## GitHub App auth for coding agents

Prefer a GitHub App installation token over a broad PAT for Pathway coding agents. The wrapper should mint the installation token at startup from `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, and `GITHUB_APP_PRIVATE_KEY_PATH`, then export both `GITHUB_TOKEN` and `GH_TOKEN` for `git`/`gh` workflows. If the private key is stored under `/srv/<agent>/env`, mount that directory read-only into the container and translate host paths to the mounted path. The deploy script must preserve container-user readability of the key (`chown 10000:10000`, file `600`, env dir traversable) on every deploy.

## Hermes dashboard on exe.dev agents

When the user asks to see the Hermes dashboard, run the real `hermes dashboard`; do not build a substitute log/status page unless explicitly requested. In Dockerized wrappers with a fixed ENTRYPOINT, add a separate dashboard service that overrides `entrypoint: []`, runs `/opt/hermes/.venv/bin/hermes dashboard --host 0.0.0.0 --port 9119 --no-open --skip-build --insecure`, and publishes it only as `127.0.0.1:9119:9119`. The `--insecure` flag is acceptable only because Docker keeps the host binding on VM localhost and access is via SSH tunnel. Verify with `ss`/`docker ps` that the public bind is not `0.0.0.0`.

If the main gateway and dashboard sidecar share `HERMES_HOME`, pin `HERMES_INTERNAL_API_KEY` in the VM env file. Otherwise separate processes can generate different random API keys and the readiness probe/gateway API will reject itself.

## Verification checklist

- Local container: `cd hermes-<agent> && docker compose up --build`.
- Local health: `curl http://127.0.0.1:8080/health` and `/ready`.
- Workflow paths only include the new agent directory and workflow file.
- VM deploy writes env under `/srv/<agent>/env/` and data under `/srv/<agent>/data/hermes`.
- Container imports the renamed Python package: `python -c "import hermes_<agent>"`.
- Gateway platform tokens correspond to the intended bot identity.
- Honcho/SOUL/workspace names in generated config refer to the new agent, not Patricia.

## Reference

See `references/2026-06-patricia-to-patrick-architecture.md` for the concrete Patricia architecture observed in the repo and the Patrick replication map.

See `references/manual-env-before-doppler.md` for the no-Doppler fallback: use an existing `/srv/<agent>/env/<agent>.env`, set `<AGENT>_SKIP_DOPPLER=1`, and keep the same env validation before Docker restart.

See `references/patrick-github-dashboard-and-kanban.md` for the concrete Patrick hardening and operator workflow notes added from the GitHub App + dashboard + Kanban setup session.