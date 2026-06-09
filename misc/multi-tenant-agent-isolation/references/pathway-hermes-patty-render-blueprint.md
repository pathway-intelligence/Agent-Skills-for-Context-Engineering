# Pathway Hermes Patty Render blueprint + web Smart Mode routing

Session-specific Pathway detail for the "per-tenant bot + shared web front door" pattern.
Use this when debugging how `/patty` web Smart Mode connects to the per-business
Telegram/Hermes Patty services.

## Actual deployment discovered

Render workspace: Pathway team.
Branch/repo: `pathway-intelligence/pathway-web`, branch `codex/patty-hermes-agent`.
Blueprint: `render.yaml` on that branch.

Live per-business services observed:

- `patty-hermes-ELT` — primary/base service; holds common secrets used by `fromService`.
- `patty-hermes-ggiata` — per-business Hermes Patty service.
- `patty-hermes-erose` / `patty-hermes-erose-lxtn` — per-business Hermes Patty service.

Each service is a Docker web service, port `8080`, with a 10GB persistent Render
disk mounted at `/opt/render/project/.data` (the intended `HERMES_HOME`). Each
business service has its own `PATTY_BUSINESS_ID` and `TELEGRAM_BOT_TOKEN`.
The Telegram bot does not need to be separately "linked" to web; web and Telegram
are two doors into the same Render service.

## Runtime shape

Core files on the branch:

- `patty-agent-service/src/hermes-profile-manager.mjs` — creates/writes Hermes
  profiles (`config.yaml`, `.env`, `SOUL.md`) and starts `hermes gateway run`.
- `patty-agent-service/src/server.mjs` — public `/api/chat` + `/api/chat/stream`
  wrapper. Verifies web→agent JWT, checks selected business equals this service's
  `PATTY_BUSINESS_ID`, ensures the business Hermes gateway is running, streams
  Hermes API Server output back as NDJSON.
- `patty-agent-service/src/mcp-server.mjs` and `src/lib/agent/tools/*.ts` — Patty
  tools exposed as a local MCP server named `patty` for Hermes.
- `my-app/src/app/api/patty/chat/route.js` — web Smart Mode forwarding route.
- `my-app/src/app/api/patty/chat/agent/route.ts` — Fast Mode / TypeScript AI SDK route.

## Web `/patty` routing rule

Smart Mode is the legacy/external-agent path:

```text
my-app /api/patty/chat
  -> PATTY_AGENT_SERVICE_URL/api/chat/stream
  -> patty-hermes-<business> Render service
  -> local Hermes API Server inside that service
  -> Patty MCP tools / Supabase / memory / workspace
```

Fast Mode is the in-process TS AI SDK path:

```text
my-app /api/patty/chat/agent
```

The UI tooltip may say Smart = "Python Claude SDK agent" because this route
historically targeted legacy Python Patty. On the Hermes branch, Smart still uses
`/api/patty/chat`; it only reaches Hermes if `PATTY_AGENT_SERVICE_URL` points at a
`patty-hermes-*` Render service.

## Tenant fence

`patty-agent-service/src/server.mjs` rejects mismatches:

```js
if (selectedBusinessId !== config.pattyBusinessId) {
  return jsonResponse(res, 403, { error: 'Request business does not match this Patty agent service' })
}
```

So a wrong web→service route is safe (403), but not useful. Do not remove this
check to "make it work" — fix routing instead.

## Current limitation: one env var = one business

`my-app/src/app/api/patty/chat/route.js` resolves a single upstream:

```text
PATTY_AGENT_SERVICE_URL -> AGENT_GATEWAY_URL -> PATTY_API_BASE -> PATTY_API_URL
-> fallback https://pathway-agents.onrender.com/api/chat/stream
```

That supports one-business pilot routing. Multi-business web routing still needs
a `business_id -> service URL` map (or a tiny router service) after
`getPattyScopedUserContext()` resolves `selectedBusinessId`.

Minimal env-map shape:

```js
const urlMap = JSON.parse(process.env.PATTY_AGENT_SERVICE_URLS || '{}')
const base = urlMap[pattyUserContext.selectedBusinessId] || process.env.PATTY_AGENT_SERVICE_URL
const endpoint = `${base.replace(/\/$/, '')}/api/chat/stream`
```

## Local dev pitfall: Next env precedence

In `next dev`, `.env.development.local` overrides `.env.local`. In the session,
`.env.local` pointed at prod Supabase, but `.env.development.local` pointed at a
prod-copy Supabase project, causing `/patty` to use the wrong DB. Fix the worktree
by making `.env.development.local` a symlink to `.env.local` (or edit it to match):

```bash
cd <worktree>/my-app
rm .env.development.local
ln -s .env.local .env.development.local
```

Then restart `npm run dev`; env files are loaded only at server startup.

For a single-business local test, set:

```bash
PATTY_AGENT_SERVICE_URL=https://patty-hermes-erose-lxtn.onrender.com
```

(or the relevant per-business Render URL). The selected business in the web UI
must match that service's `PATTY_BUSINESS_ID`, or the service will correctly 403.
