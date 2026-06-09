# 2026-06 Pathway Hermes Patty Render Routing Notes

These are session-specific notes from investigating Pathway's per-business Hermes Patty deployment and web `/patty` Smart Mode routing.

## Render services observed

In the Pathway Render workspace:

- `patty-hermes-erose` / slug `patty-hermes-erose-lxtn`
  - URL: `https://patty-hermes-erose-lxtn.onrender.com`
  - Health: `/health` returned `{"ok":true}`
  - `PATTY_BUSINESS_ID`: `3c773c27-d937-4091-843b-4fa67318609d`
- `patty-hermes-ggiata`
  - URL: `https://patty-hermes-ggiata.onrender.com`
  - `PATTY_BUSINESS_ID`: `bfec801c-740b-5898-a341-72a7c7c94d2a`
- `patty-hermes-ELT` / slug `patty-hermes-erose`
  - Acts like the base/secret source in the Render blueprint; other services inherit many env vars via `fromService`.

All were on repo `https://github.com/pathway-intelligence/pathway-web`, branch `codex/patty-hermes-agent`, runtime Docker, port 8080, each with a Render persistent disk mounted at `/opt/render/project/.data`.

## Key branch/files

Branch: `origin/codex/patty-hermes-agent` in `pathway-web`.

Important files:

- `render.yaml` — per-business Render service blueprint.
- `patty-agent-service/src/hermes-profile-manager.mjs` — creates Hermes profiles, writes generated `config.yaml`, `.env`, `SOUL.md`, starts `hermes gateway run`.
- `patty-agent-service/src/server.mjs` — public `/api/chat/stream` wrapper for web Smart Mode; validates JWT business scope and streams Hermes API-server output as NDJSON.
- `patty-agent-service/src/context-store.mjs` — writes short-lived local request context JSON files (`patty-contexts/`) with 30-minute TTL.
- `patty-agent-service/src/mcp-server.mjs` — local Patty MCP server used by Hermes.
- `patty-agent-service/src/lib/agent/tools/*.ts` — TypeScript Patty tools.
- `my-app/src/app/api/patty/chat/route.js` — Next route for web Smart Mode; forwards to `PATTY_AGENT_SERVICE_URL` etc.
- `my-app/src/app/api/patty/chat/agent/route.ts` — Fast TypeScript AI SDK agent route.
- `my-app/src/lib/agent/memory.ts` — Fast route Anthropic memory tool backed by Supabase Storage.
- `my-app/src/lib/patty/workspace-storage.js` — Supabase Storage workspace/artifact path helpers.

## Routing facts

Web Smart Mode path:

```text
/patty UI
  -> my-app /api/patty/chat
  -> PATTY_AGENT_SERVICE_URL/api/chat/stream
  -> patty-agent-service server.mjs
  -> local Hermes API server for business profile
  -> Patty MCP tools
```

Telegram path:

```text
Telegram user
  -> Hermes Telegram gateway inside the same Render service
  -> business-scoped Hermes runtime/profile
  -> Patty MCP tools
```

The public `/api/chat/stream` wrapper is for web; Telegram enters through Hermes gateway, not through that public endpoint.

`server.mjs` enforces:

```js
if (selectedBusinessId !== config.pattyBusinessId) {
  return 403
}
```

So misrouting is safe: the wrong business service rejects the request.

## Smart Mode upstream precedence

`my-app/src/app/api/patty/chat/route.js` chooses upstream roughly as:

1. `PATTY_AGENT_SERVICE_URL`
2. `AGENT_GATEWAY_URL`
3. `PATTY_API_BASE`
4. `PATTY_API_URL`
5. fallback legacy Python Patty: `https://pathway-agents.onrender.com/api/chat/stream`

For the E+Rose pilot, local dev was connected by adding:

```env
PATTY_AGENT_SERVICE_URL=https://patty-hermes-erose-lxtn.onrender.com
```

## Local env pitfall found

In worktree `/Users/akash/.herdr/worktrees/pathway-web/telegram-smart-mode-connection/my-app`:

- `.env.local` was a symlink to `/Users/akash/Desktop/pathway/pathway-web/my-app/.env.local` and pointed to Supabase project `iuprdbucchsspqebmkmx`.
- `.env.development.local` existed and pointed to `dsxpiiljcrbxzkffcslw`.
- Next dev loaded `.env.development.local` first, causing dev to hit the prod-copy DB instead of prod.

Fix used:

```bash
cd /Users/akash/.herdr/worktrees/pathway-web/telegram-smart-mode-connection/my-app
rm .env.development.local
ln -s .env.local .env.development.local
```

Then restart `npm run dev`.

## Storage/memory findings

### Render disk

Holds Hermes runtime state:

- profiles
- `config.yaml`
- `.env`
- `SOUL.md`
- local Hermes `memories/`
- `sessions/`
- `state.db`
- logs
- `profile-registry.json`
- `patty-contexts/`

`context-store.mjs` writes `ctx_*.json` request-context files with 30-minute TTL.

### Daytona

Hermes terminal backend is configured as Daytona with persistence. In Hermes source:

- top-level task id collapses to `default`
- sandbox name becomes `hermes-default`
- persistent mode resumes existing sandbox by name, creates only if missing
- cleanup stops the sandbox instead of deleting it

So `/workspace` is persistent scratch, not per-call.

### Supabase

- Web chat transcripts are inserted into `chat_conversations` by `server.mjs`.
- Generated PDFs from `patty-agent-service/src/lib/agent/tools/pdf.ts` upload to Supabase Storage bucket `patty-workspaces` under:
  `businesses/<business_id>/users/<user_id>/workspace/reports/<file>.pdf`
- Workspace APIs in `my-app/src/app/api/patty/workspace/files/*` list/preview/download files from `patty-workspaces`.
- Fast route memory tool uses Supabase Storage under:
  - `businesses/<business_id>/business/memory/...`
  - `businesses/<business_id>/users/<user_id>/memory/...`
- `my-app/src/app/api/patty/memory-seed/route.ts` can seed Supabase Storage memory files from `restaurant_businesses.context` and the legacy `memories` table.

### Current gaps

- Hermes-native customer memory appears local to Render disk unless bridged; do not assume it is the same as the existing Supabase `memories` table or Supabase Storage memory files.
- Current Hermes wrapper multipart handling appears to parse uploaded files as metadata only (`name`, `type`, `bytes`) and not persist/pass file bytes. Uploaded PDF/CSV persistence needs explicit implementation.

## User's current priority framing

The user wants to separate concerns:

1. Keep the per-business Hermes connection active for E+Rose now.
2. Make the pattern scalable so every business can have its own configured Hermes.
3. Worry about retention, Supabase backups, and storage hardening later.
4. For now this is owner-only, so do not over-engineer multi-user/storage retention concerns.
