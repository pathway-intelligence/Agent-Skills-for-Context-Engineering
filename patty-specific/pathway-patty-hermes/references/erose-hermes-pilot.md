# E+Rose Hermes Pilot Notes

This is a session-specific reference for the Pathway per-business Hermes/Patty pilot. Keep secrets out.

## E+Rose Render service

- Service name: `patty-hermes-erose`
- Public URL: `https://patty-hermes-erose-lxtn.onrender.com`
- Health endpoint: `https://patty-hermes-erose-lxtn.onrender.com/health`
- Web Smart endpoint: `https://patty-hermes-erose-lxtn.onrender.com/api/chat/stream`
- Render service id observed: `srv-d8g78b3eo5us7385d02g`

## Local dev wiring that worked

Worktree used:
`/Users/akash/.herdr/worktrees/pathway-web/telegram-smart-mode-connection/my-app`

Env fixes:
- `.env.local` symlinked to canonical repo env.
- `.env.development.local` must not override prod Supabase accidentally; in dev it was fixed to symlink to `.env.local`.
- Set `PATTY_AGENT_SERVICE_URL=https://patty-hermes-erose-lxtn.onrender.com`.

Next dev:
- `npm run dev` picked port `3002` because `3000` was occupied.
- Opened `http://localhost:3002/patty`.

Verification:
- Local Smart Mode route logged: `SMART /api/patty/chat hit; upstream = https://patty-hermes-erose-lxtn.onrender.com/api/chat/stream`.
- Render request logs showed inbound `POST /api/chat/stream` with `userAgent="node"`.

## Bugs/pitfalls found

1. Worktree `my-app/src/app/api/patty/chat/route.js` was stale and did not prioritize `PATTY_AGENT_SERVICE_URL`; it ignored the new env var and fell through to `AGENT_GATEWAY_URL=https://pathway-agents.onrender.com` (old Python Patty). Fix: put `PATTY_AGENT_SERVICE_URL` first in the endpoint chain.

2. Next dev env precedence matters: `.env.development.local` overrides `.env.local`. If it points at prod-copy Supabase, local `/patty` will use the wrong DB even if `.env.local` is correct.

3. Render request logs are proof for web Smart Mode, but not for Telegram if Hermes uses polling. Telegram may not create inbound Render requests.

4. New Chat + streaming needs run guards. `use-patty-chat.js` originally let old streams continue after New Chat. Aborting can trigger Hermes `Interrupted during API call`; the stronger fix is to add per-request `runId` gating so stale events are ignored.

5. Hermes API session titles must be unique. The deployed E+Rose Render wrapper returned this NDJSON error after New Chat: `Hermes session create failed (400): Title 'Patty conversation' is already in use by session ... invalid_title`. Root cause: `patty-agent-service/src/server.mjs` always created Hermes API sessions with `title: 'Patty conversation'`. Local patch in worktree `/Users/akash/.herdr/worktrees/pathway-web/codex-patty-hermes-agent` changed it to a deterministic unique title derived from `sessionId` (last 12 safe chars). Validation: `node --check src/server.mjs` and `npm test` passed after installing deps.