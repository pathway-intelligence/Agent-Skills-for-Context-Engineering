# Render Blueprint / internal-service workflow

Use when the user wants to create an internal clone of a Render Blueprint-managed service for safe debugging.

## Key lesson

A pushed `render.yaml` does not necessarily create a new service automatically. Existing Render Blueprints may be pinned to a different branch, and the Render MCP toolset may not expose Blueprint apply/sync. Do not assume `git push` == Blueprint sync.

## Safe workflow

1. Identify the live Blueprint/services:
   - `mcp_render_list_services`
   - read the service `branch`, `repo`, `rootDir`, Docker config, disk mount, and env pattern.
   - read the branch `render.yaml` from git before changing anything.

2. If the internal service must run from a different branch, make sure that branch actually contains the backend files required by the service. For Patty/Hermes, the UI branch initially had only `my-app`; it needed `patty-agent-service/`, root `Dockerfile`, root `.dockerignore`, and `render.yaml` copied/ported before Render could build it.

3. Validate the Blueprint locally before trying to create services:
   - `render blueprints validate render.yaml --output text`
   - A valid plan can show the intended service names even if the CLI cannot apply it.

4. If Render MCP cannot apply the Blueprint:
   - Prefer Render CLI / REST API over the limited MCP create tool when you need richer configuration.
   - `render services create --from <service-id>` can clone configuration, but may fail if it clones unsupported fields (example: IP allow list rejected with `IP allow list is only available for Enterprise workspaces`).
   - Creating from scratch through REST may work with minimal Docker service JSON, then apply env vars and deploy.

5. Env vars and secrets:
   - Render env-var API can return existing values for service env vars. Copy them server-to-server in a script without printing values.
   - Trigger a new deploy after copying env vars; the initial deploy may have started with missing env and fail (`Missing required env var PATTY_INTERNAL_JWT_SECRET`).
   - Do not reuse customer Telegram bot tokens for an internal service. Blank `TELEGRAM_BOT_TOKEN` unless a separate internal bot token exists; otherwise two polling gateways can fight over one bot.

6. Verify after deploy:
   - `mcp_render_list_deploys` / `mcp_render_get_deploy`
   - `curl https://<service>.onrender.com/health`
   - Confirm request logs hit the internal hostname.

## Patty/Hermes-specific pitfalls

- The public web Smart Mode hits `/api/chat/stream`; Telegram polling will not show inbound Render request logs.
- For Smart Mode debugging, check local Next logs and Render request logs for `POST /api/chat/stream`.
- Hermes API session titles must be unique. A wrapper that always creates sessions with `title: "Patty conversation"` will fail after the first session with `invalid_title`; use a title derived from `sessionId` or omit the title if the API permits it.
- `New Chat` bugs may be client stream/session lifecycle bugs rather than Render routing. Capture/log the upstream NDJSON body before guessing.
