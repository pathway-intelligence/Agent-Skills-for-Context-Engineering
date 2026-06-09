---
name: business-scoped-hermes-render-gateways
description: Deploy and debug tenant/business-scoped Hermes gateway services on Render, especially when web and messaging channels share one Hermes Patty runtime.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [hermes, render, telegram, api-server, mcp, multi-tenant, patty]
---

# Business-Scoped Hermes Render Gateways

Use this when designing, wiring, or debugging a per-customer/per-business Hermes deployment on Render where messaging platforms (Telegram, email, etc.) and web UI calls should share one business-scoped agent runtime.

## Core model

Prefer this simple pilot shape when tenant count is small and strict isolation is valuable:

- One Render web service per business.
- One `PATTY_BUSINESS_ID` (or equivalent tenant scope) per service.
- One persistent Render disk per service for `HERMES_HOME`.
- One Telegram bot token per service, if Telegram is enabled.
- Web calls enter through the service's public HTTP wrapper; Telegram enters through Hermes gateway polling/webhook inside the same service.
- Both doors should converge on the same business Hermes profile/runtime and the same MCP tools.

Do not describe this as “Telegram attaches to the same public API.” More precise:

- Web: `web UI -> Next/API wrapper -> Render public /api/chat/stream -> local Hermes API server -> MCP tools`.
- Telegram: `Telegram -> Hermes gateway inside Render service -> same Hermes profile/runtime -> MCP tools`.

If Telegram is polling, Render request logs will not show inbound Telegram requests. That is expected.

## Web routing checklist

For a single-business pilot, the web app can point Smart Mode at one Render service:

```env
PATTY_AGENT_SERVICE_URL=https://<business-hermes-service>.onrender.com
```

The web route must actually prioritize this variable. Check the code path, not just the env:

1. Confirm `/api/patty/chat` resolves upstream with `PATTY_AGENT_SERVICE_URL` before legacy fallbacks like `AGENT_GATEWAY_URL`.
2. Add temporary route logs while debugging:
   - Smart/legacy route: `console.log('[PATTY ROUTE] SMART /api/patty/chat hit; upstream =', endpoint)`
   - Fast/TS route: `console.log('[PATTY ROUTE] FAST /api/patty/chat/agent hit')`
3. In the browser, verify the selected UI mode really calls the expected route. Labels can lie; network/server logs do not.
4. Render should show an inbound `POST /api/chat/stream` for Smart/web calls. If there is no inbound request, the web app did not call that service.

For multiple businesses, do not keep a single `PATTY_AGENT_SERVICE_URL`. Use a business-id to URL map:

```env
PATTY_AGENT_SERVICE_URLS='{
  "<business_uuid>": "https://patty-hermes-<slug>.onrender.com"
}'
```

Then route by the authenticated/selected business id. Prefer a strict “not enabled for this business” response over silently falling back to legacy Patty, because silent fallback causes misleading debugging.

## Tenant fence

The Render service should verify that the inbound web JWT selected business matches the service's configured business id. A mismatch should 403. Do not remove this to “make routing work”; fix the router instead.

## Env precedence pitfall in Next dev

In `next dev`, `.env.development.local` overrides `.env.local`. If local `/patty` hits a prod-copy/staging DB or wrong upstream despite `.env.local` looking correct, inspect both files and symlinks.

Useful local pattern for a worktree:

```bash
ln -sf .env.local my-app/.env.development.local
# restart npm run dev; Next only loads env on startup
```

Print only non-secret project refs/hosts when debugging env. Do not dump keys.

## Storage model checklist

Separate the state buckets clearly:

- Render disk / `HERMES_HOME`: Hermes profiles, config, `SOUL.md`, local Hermes memory, sessions/state.db, logs, short-lived context files.
- Daytona or other terminal sandbox: scratch `/workspace` used by terminal/code tools. May be persistent but should not be treated as product source of truth.
- Supabase DB/Storage: product data, web transcripts, generated artifacts, and any explicitly bridged customer memory/workspace files.

Do not assume Hermes-native memory is automatically the same as the product's existing Supabase customer memory. Verify or bridge it.

## Artifacts/uploads checklist

When porting from a legacy agent path to a Hermes wrapper, explicitly verify:

- Generated PDFs/reports are uploaded to durable storage and returned as a workspace path.
- Multipart web uploads preserve bytes, not just filename/type/size metadata.
- The agent receives either local file paths it can read or durable workspace paths it can download.
- Web file list/preview/download APIs read the same storage prefix the agent writes.

A common partial implementation: generated PDFs persist to Supabase Storage, but uploaded files are parsed only as metadata and discarded. That is not enough for file analysis.

## Render debugging notes

- Use Render service logs for process startup, deploy, gateway start, and inbound web API requests.
- Lack of Render request logs does not disprove Telegram handling if Hermes uses polling.
- For web Smart Mode, lack of `POST /api/chat/stream` does mean the web app did not hit that service.
- Health checks (`GET /health`) only prove the wrapper is live, not that Hermes/Telegram routing works.

## exe.dev persona runtimes

For VM-hosted Hermes persona clones (e.g. `hermes-patricia` to `hermes-patrick`), use `references/exe-dev-hermes-persona-runtime.md`. Key lessons: keep required env minimal, support manual env-file mode before Doppler exists, rename package/service/workflow/SOUL/Honcho defaults together, and provide Slack manifests as copyable files.

## Reference

- `references/pathway-patty-hermes-render-2026-06.md` records the concrete Pathway/E+Rose debugging details that motivated this skill.
- `references/exe-dev-hermes-persona-runtime.md` covers exe.dev Docker Compose Hermes persona runtime cloning and manual-env deployment.
