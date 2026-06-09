# Render per-business Hermes/Patty services

Use this when debugging or creating Pathway `patty-hermes-*` services.

## Topology

- Customer-facing Hermes Patty services are Render Docker web services in `pathway-web`.
- Each service is scoped by `PATTY_BUSINESS_ID` and exposes web Smart Mode at `/api/chat/stream`.
- Telegram, when enabled, is inside the same Hermes gateway process. Telegram polling does not create Render inbound request logs.
- Web Smart Mode creates inbound Render request logs: `POST /api/chat/stream userAgent="node"`.

## Internal development service pattern

For a safe dev copy, create an internal service on the working branch, e.g. `patty-hermes-internal-erose`, and point local `PATTY_AGENT_SERVICE_URL` to its URL.

Rules:
- Do not reuse the customer `TELEGRAM_BOT_TOKEN`; blank it unless a separate internal BotFather token exists. Two services polling one token will fight.
- If the service has no Render disk mounted, do not inherit `HERMES_HOME=/opt/render/project/.data/...`; set:
  - `HERMES_HOME=/var/data/hermes`
  - `PATTY_CONTEXT_DIR=/var/data/hermes/patty-contexts`
- Internal `/var/data` is acceptable for dev but is not a storage-retention proof. Add a real disk before treating Hermes local state as durable.

## Creation workflow when MCP/CLI Blueprint sync is insufficient

Render MCP can list/get/log services but cannot apply a full Blueprint. Render CLI can validate blueprints but may not sync them. A practical path:

1. Commit/push the branch with `Dockerfile`, `.dockerignore`, `patty-agent-service/`, and `render.yaml`.
2. Create a Docker web service via Render API/CLI from the branch.
3. Copy env vars from a known Hermes service via Render API without printing secret values.
4. Override internal-specific vars (`HERMES_HOME`, `PATTY_CONTEXT_DIR`, blank `TELEGRAM_BOT_TOKEN`).
5. Trigger a fresh deploy after env vars are set; the first deploy may fail if it started before env existed.
6. Verify with `/health`, then point local web env to the internal service.

## Common failure signatures

- `Title 'Patty conversation' is already in use ... invalid_title`: the wrapper is creating every Hermes API session with the same title. Fix server code to use a unique deterministic title derived from `sessionId`.
- `EACCES: permission denied, mkdir '/opt/render'`: service inherited a disk-backed `HERMES_HOME` but has no disk. Use `/var/data/hermes` or add the disk.
- `Missing required env var PATTY_INTERNAL_JWT_SECRET`: deploy started before copied env vars existed or env copy failed. Set envs and trigger a new deploy.
- Render request logs empty during Telegram tests: expected for polling. Use app logs/profile state, not inbound request logs.

## Durable Patty memory

For owner-facing Patty, do not rely only on Hermes local memory. Add Patty MCP tools that store durable memories in Supabase Storage (`patty-workspaces`) using the existing layout:

- business memory: `businesses/<business_id>/business/memory/...`
- user memory: `businesses/<business_id>/users/<user_id>/memory/...`

Expose tools like `read_patty_memory` and `save_patty_memory`, and update the generated Patty prompt to call them for remembered owner preferences/business priorities. Keep raw chat transcript persistence separate from curated memory.