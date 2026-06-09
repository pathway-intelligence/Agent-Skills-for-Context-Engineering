# Render Blueprint / internal service workflow

Use when a deployed feature exists as a Render Blueprint on a branch and the user wants an internal clone on the current branch for testing.

## Key lessons

- Render MCP can list/get services/logs/deploys, but its create-service tool is too limited for full Blueprint parity: it cannot express disks, Docker context details beyond simple cases, or `fromService` env references cleanly.
- `render blueprints validate render.yaml` is useful: it validates the branch-local blueprint and reports planned service names, but the Render CLI currently exposes validation, not Blueprint sync/apply.
- `render services create --from <service>` can clone a service, but may fail by cloning fields the account cannot set, e.g. `IP allow list is only available for Enterprise workspaces`.
- Direct Render REST API can create a Docker web service and update env vars. Use it carefully and verify with MCP afterward.

## Safe pattern for an internal Hermes/Patty service

1. Commit/push the current branch with:
   - root `Dockerfile`
   - root `.dockerignore`
   - `patty-agent-service/`
   - optional `render.yaml` documenting the intended internal service

2. Create a minimal Docker web service via Render API or CLI:
   - repo: `https://github.com/pathway-intelligence/pathway-web`
   - branch: current feature branch
   - runtime: docker
   - dockerfile: `./Dockerfile`
   - service name: internal/test-specific, e.g. `patty-hermes-internal-erose`

3. Copy env vars from the existing production-like service only if authorized. Do not print values. For internal web/API-only testing:
   - set `TELEGRAM_BOT_TOKEN` to blank unless a separate internal BotFather token exists
   - never reuse a customer bot token; two polling gateways with the same token fight
   - if there is no Render disk, override:
     - `HERMES_HOME=/var/data/hermes`
     - `PATTY_CONTEXT_DIR=/var/data/hermes/patty-contexts`

4. Trigger a fresh deploy after env vars are set. The first deploy may fail if it started before required env vars existed.

5. Verify:
   - `mcp_render_get_deploy` shows `live`
   - `GET /health` returns `{"ok":true}`
   - Smart-mode requests show Render request logs for `/api/chat/stream`

## Common failure signatures

- `Missing required env var PATTY_INTERNAL_JWT_SECRET`: service deployed before env copy completed, or copied empty secret values. Set envs, redeploy.
- `EACCES: permission denied, mkdir '/opt/render'`: internal service inherited a `HERMES_HOME` pointing at the production Render disk path, but no disk is mounted. Set `HERMES_HOME=/var/data/hermes` and redeploy.
- `Title 'Patty conversation' is already in use`: wrapper creates Hermes API sessions with a constant title. Make session titles unique or omit the title.
- No Render request log for Telegram messages is normal when Hermes uses Telegram polling. Smart Mode/web calls should create `/api/chat/stream` request logs.
