# Patty Hermes internal Render service playbook

Use this when creating or debugging an internal/customer-specific `patty-hermes-*` Render service for Pathway.

## Topology reminder

- Customer-facing services are one Render web service per business, running Docker from `pathway-web`.
- Web Smart Mode reaches the service through `/api/chat/stream`.
- Telegram, when enabled, is handled inside the same Hermes gateway process, usually by polling; Telegram messages do **not** necessarily create Render request logs.
- Do **not** reuse a customer Telegram bot token on an internal service. Two polling gateways with the same token will fight. Leave `TELEGRAM_BOT_TOKEN` empty for web/API-only internal testing, or create a separate BotFather token.

## Creating an internal service when Blueprint sync is not available

Render MCP can list/create simple services but cannot express the full Blueprint shape (disk + fromService env references). Render CLI can validate blueprints but may not apply/sync them. Practical fallback:

1. Commit/push the branch containing `Dockerfile`, `.dockerignore`, `patty-agent-service/`, and `render.yaml`.
2. Create the service with the Render REST API or CLI, using the target branch:
   - `repo=https://github.com/pathway-intelligence/pathway-web`
   - `branch=<working-branch>`
   - `runtime=docker`
   - `dockerfilePath=./Dockerfile`
3. If `render services create --from <existing-service>` fails with `IP allow list is only available for Enterprise workspaces`, avoid cloning and create the Docker service directly instead.
4. Copy env vars from a known-good source service with the Render REST env-var endpoint, but never print secret values. The endpoint can return secret values; build the PUT payload in-process and print keys only.
5. Trigger a fresh deploy **after** env vars are set. A service created before env copy can deploy once and fail with missing required env vars (e.g. `PATTY_INTERNAL_JWT_SECRET`) even if env is fixed later.

## HERMES_HOME / disk gotcha

If the internal service does not have a Render persistent disk mounted at `/opt/render/project/.data`, do not copy the production service's `HERMES_HOME` blindly. It can fail with:

```text
EACCES: permission denied, mkdir '/opt/render'
```

For ephemeral internal/dev service, set:

```text
HERMES_HOME=/var/data/hermes
PATTY_CONTEXT_DIR=/var/data/hermes/patty-contexts
```

For customer/owner-facing durable service, use the Blueprint/dashboard path that creates a persistent disk and sets `HERMES_HOME` under that mount.

## Hermes API session title gotcha

When a wrapper creates Hermes API sessions, do not reuse a fixed title such as `Patty conversation`. Hermes rejects duplicate titles:

```text
invalid_title: Title 'Patty conversation' is already in use by session ...
```

Generate a deterministic unique title from the session id, e.g. `Patty conversation <last-12-session-chars>`, or omit the title if the API permits it.

## Local Smart Mode verification

When local web Smart Mode is wired correctly, local logs should show:

```text
[PATTY ROUTE] SMART /api/patty/chat hit; upstream = https://<service>.onrender.com/api/chat/stream
```

Render request logs should show inbound:

```text
POST /api/chat/stream userAgent="node"
```

If Smart replies but the target service has no `/api/chat/stream` request, check the route priority. The web route must prefer `PATTY_AGENT_SERVICE_URL` before legacy fallbacks such as `AGENT_GATEWAY_URL` / `pathway-agents.onrender.com`.

## Memory/session persistence expectations

- Web chat transcript rows are written to Supabase `chat_conversations` by the wrapper.
- A sidebar may not update unless the client refetches `/api/patty/sessions` after stream finalization.
- Hermes-native memory on an internal ephemeral service does not survive redeploys. Durable Patty memory should be backed by Supabase Storage (e.g. `patty-workspaces/businesses/<business_id>/business/memory/...`) and injected/read on each request.
