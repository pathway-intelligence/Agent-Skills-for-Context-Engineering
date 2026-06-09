# Pathway Patty Hermes Render Debug — 2026-06

Concrete details from the Pathway `/patty` / E+Rose pilot. Keep this as reference detail; the SKILL.md carries the reusable workflow.

## Services observed

Render workspace: Pathway team.

Relevant Render services on branch `codex/patty-hermes-agent`:

- `patty-hermes-erose` → `https://patty-hermes-erose-lxtn.onrender.com`
- `patty-hermes-ggiata` → `https://patty-hermes-ggiata.onrender.com`
- `patty-hermes-ELT` / base service → `https://patty-hermes-erose.onrender.com`

Pattern:

- One Render web service per business.
- Docker runtime, public port 8080.
- Persistent disk mounted at `/opt/render/project/.data`.
- `PATTY_BUSINESS_ID` configures the service scope.
- `TELEGRAM_BOT_TOKEN` is per-service and `sync: false`.
- Shared secrets may be inherited from a base service via Render `fromService`.

## Web Smart Mode routing finding

Local worktree: `/Users/akash/.herdr/worktrees/pathway-web/telegram-smart-mode-connection`.

Smart mode env was set correctly:

```env
PATTY_AGENT_SERVICE_URL=https://patty-hermes-erose-lxtn.onrender.com
```

But the local worktree's `my-app/src/app/api/patty/chat/route.js` initially did not include `PATTY_AGENT_SERVICE_URL` in the endpoint chain, so it ignored the env and fell through to:

```env
AGENT_GATEWAY_URL=https://pathway-agents.onrender.com
```

That explains Smart Mode replying while E+Rose Render Hermes had no inbound request log.

Temporary debugging logs added locally:

```js
console.log('[PATTY ROUTE] SMART /api/patty/chat hit; upstream =', endpoint)
console.log('[PATTY ROUTE] FAST /api/patty/chat/agent hit (local TS agent)')
```

Expected proof for correct wiring:

- Lower dev pane logs Smart route with upstream `https://patty-hermes-erose-lxtn.onrender.com/api/chat/stream`.
- Render logs show inbound `POST /api/chat/stream`.

If Fast route logs instead, the UI is still using `/api/patty/chat/agent` despite any visual “Smart” assumption.

## Next env pitfall found

In the worktree, `.env.local` was symlinked to the canonical repo env, but `.env.development.local` existed separately and pointed at a different Supabase project. Since Next dev loads `.env.development.local` first, local `/patty` used the wrong DB.

Fix used:

```bash
cd my-app
rm .env.development.local
ln -s .env.local .env.development.local
# restart npm run dev
```

Do not dump env secrets. Print only key names or URL hosts/project refs.

## Storage observations

For the Hermes/Render Patty branch:

- Web transcripts: inserted into Supabase `chat_conversations` by `patty-agent-service/src/server.mjs`.
- Generated PDFs: `patty-agent-service/src/lib/agent/tools/pdf.ts` uploads to Supabase Storage bucket `patty-workspaces` under `businesses/<business_id>/users/<user_id>/workspace/reports/<file>.pdf`.
- Customer memory: mixed. Existing app memory uses Supabase table `memories`; Fast TS agent has a Supabase Storage-backed Anthropic memory tool under `businesses/<business_id>/business/memory/...` and `.../users/<user_id>/memory/...`. Hermes-native memory lives on Render disk unless explicitly bridged.
- Multipart uploads through the Hermes wrapper appeared incomplete: the wrapper parsed uploaded files as `{name,type,bytes}` metadata for instructions, but did not persist/pass file bytes to Supabase, Render disk, or Daytona.

## Logging distinction

- Telegram via Hermes polling may not produce Render inbound request logs. Absence of request logs does not disprove Telegram handling.
- Web Smart Mode must produce inbound Render `POST /api/chat/stream` if correctly routed to that Render service. Absence of that request means web did not hit the service.
