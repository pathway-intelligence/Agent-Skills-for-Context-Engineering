# Internal Patty-Hermes Render services

Use this when creating or debugging an internal/staging copy of a per-business `patty-hermes-*` service.

## What worked

- Existing customer services may come from a Render Blueprint on a feature branch, but Render MCP/CLI may not provide a direct "apply blueprint" command.
- `render blueprints validate render.yaml --output text` is useful before touching infra. It reports the planned services without creating them.
- For a working internal service, a pragmatic path is:
  1. Commit the branch with root `Dockerfile`, `.dockerignore`, `render.yaml`, and `patty-agent-service/`.
  2. Create a web service with Render API/CLI from the repo/branch using Docker runtime.
  3. Copy required env vars from the existing sibling service via Render API, without printing secret values.
  4. Trigger a fresh deploy after env vars are set.

## Pitfalls hit

### Blueprint validation does not create services

`render blueprints validate render.yaml` only validates/plans. It does not sync/create. If the service does not appear after a push, create it via Render dashboard/API/CLI or use the Blueprint UI.

### `mcp_render_create_web_service` is too limited for this shape

It cannot express the full per-business Hermes shape cleanly: Docker disk, `fromService` secret inheritance, and other Blueprint details. Do not use it to create a half-configured service unless the missing fields are intentionally out of scope.

### Clone path can copy invalid IP allow-list fields

`render services create --from <service>` may fail with:

```text
IP allow list is only available for Enterprise workspaces
```

The clone path copied an allow-list shape the create endpoint rejected. Creating a service from scratch via API avoided this.

### Env vars must exist before deploy

A first deploy can fail with missing env vars, e.g.:

```text
Error: Missing required env var PATTY_INTERNAL_JWT_SECRET
```

If env vars are copied after service creation, trigger a fresh deploy. The failed deploy used the old empty-env state.

### Secret values from Render API

The Render API `GET /v1/services/<id>/env-vars` returned `key` + `value` for existing env vars in this account. When copying envs, do it inside a script and print only key names, never values.

### Internal service without disk

If the internal service is created without the persistent disk, do not inherit `HERMES_HOME=/opt/render/project/.data/...` from a customer service. It will fail:

```text
EACCES: permission denied, mkdir '/opt/render'
```

For an ephemeral internal/dev service use:

```text
HERMES_HOME=/var/data/hermes
PATTY_CONTEXT_DIR=/var/data/hermes/patty-contexts
```

For production/customer services, prefer the mounted Render disk.

### Do not reuse production Telegram token

For an internal service, leave `TELEGRAM_BOT_TOKEN` blank unless a separate internal BotFather token is provisioned. Reusing the customer bot token makes two polling gateways fight over the same Telegram bot.

## Debugging quality of life

Raw Render logs are noisy. Add structured app logs with a unique prefix (e.g. `PATTY_INTERNAL {json}`) and run a filtered pretty-tail pane that shows only:

- `PATTY_INTERNAL`
- `/api/chat/stream` request lines
- warnings/errors
- deploy/live markers

This makes request/session/memory flow readable during interactive debugging.
