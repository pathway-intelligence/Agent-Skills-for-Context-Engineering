---
name: pathway-hermes-patty-agents
description: Operate Pathway's per-business Hermes-backed Patty agents on Render, including web /patty Smart Mode routing, Telegram bot services, and persistence boundaries.
version: 1.0.0
author: Hermes Agent
license: private
platforms: [macos, linux]
metadata:
  hermes:
    tags: [pathway, hermes, patty, render, telegram, vercel, mcp]
---

# Pathway Hermes Patty Agents

Use this skill when working on Pathway's per-business Hermes Patty agents: Render services, Telegram bots, web `/patty` Smart Mode routing, Vercel env, MCP tool exposure, storage/memory behavior, or internal/dev clones. Also use it for standalone Pathway Hermes wrapper agents such as `hermes-patricia` and `hermes-patrick` on exe.dev VMs; see `references/hermes-chief-of-staff-exedev-wrappers.md` for clone/deploy mechanics, manual-env mode, Slack manifests, coding-worker personas, role-scoped Patrick/Patapop toolsets, task-local Patapop memory policy, and optional Playwright MCP setup. For Patrick's concrete env/secrets pantry, staging Supabase access, `PATTY_DATABASE_URL` vs `SUPABASE_DB_URL`, and dashboard SSH tunnel/access semantics, use `references/patrick-env-and-dashboard-access.md`. For Patrick Linear access, label/status routing, and the difference between Linear MCP access and a real Patrick assignee identity, use `references/patrick-linear-routing.md`. For Dockerized wrapper agents that need local headless browser support, install system Chromium in the wrapper Dockerfile and verify with a headless DOM smoke; the shared pattern lives in `hermes-coding-agent-deployment/references/local-headless-browser-chromium.md`. For Patrick's orchestrator-first Kanban fleet, use `references/patrick-patapop-profile-capabilities.md` to role-scope Patrick, Patapop coder, and Patapop reviewer toolsets, skills, MCP servers, plugins, and memory behavior instead of giving every profile `HERMES_TOOLSETS=all`. When auditing dashboard/profile skill counts, use `references/patrick-role-runtime-vs-catalog-skills.md` to distinguish installed catalog skills from runtime-loaded role skills. For Patrick messaging responsiveness or prompt/skill behavior changes, especially Telegram acknowledgement, grill/kickoff docs, and live pre-merge exe.dev deploys, use `references/patrick-telegram-responsiveness-and-live-deploy.md`. For Patrick's per-chat/request Kanban routing, visible Patrick orchestration cards, board color metadata, and the `patrick-kanban-router` plugin pattern, use `references/patrick-per-request-kanban-routing.md`. If Patrick does not resume after Patapop workers finish, use `references/patrick-kanban-continuation-cards.md`: create dependent continuation cards assigned to the spawnable orchestrator profile (normally `default`), not a non-existent `patrick` profile. For local-branch Patrick deploys where the VM checkout is tar/rsync-style rather than a git checkout, use `references/patrick-git-archive-deploy.md` to deploy only committed files via `git archive HEAD`, avoid shipping untracked `.hermes/` cruft, distinguish checkout-owned junk from `/srv/patrick/data/hermes`, and verify generated runtime config/SOUL after deploy. For Patrick OpenRouter 402s after moving config to Doppler, use `references/patrick-openrouter-doppler-output-cap.md`: cap `PATRICK_MAX_TOKENS`/`HERMES_MAX_TOKENS` around 10000, distinguish output cap from context window, and verify generated `model.max_tokens` in runtime config.

## Internal service / current pilot

- Use branch `telegram-smart-mode-connection` for the internal web/API test service.
- Internal Render service is `patty-hermes-internal-erose` at `https://patty-hermes-internal-erose.onrender.com`.
- Customer-facing E+Rose service remains `patty-hermes-erose` at `https://patty-hermes-erose-lxtn.onrender.com`.
- Local Smart Mode should point `PATTY_AGENT_SERVICE_URL` at the internal URL while testing.
- Do not reuse the customer E+Rose Telegram token on internal; create a separate BotFather token if internal Telegram testing is needed.

## Core mental model

There are two doors into the same per-business Hermes Patty service:

1. **Web Smart Mode**
   - Browser `/patty` posts to Next route `my-app/src/app/api/patty/chat/route.js`.
   - That route forwards to `PATTY_AGENT_SERVICE_URL` or, once scaled, a business-id URL map.
   - The Render wrapper validates the web-to-agent JWT and rejects mismatched businesses.
   - It then calls the local Hermes API server inside the same Render container.

2. **Telegram**
   - The same Render service runs Hermes gateway with that business's `TELEGRAM_BOT_TOKEN`.
   - Telegram does not hit the public web `/api/chat/stream` wrapper; it enters through Hermes gateway.
   - Web and Telegram meet at the business-scoped Hermes runtime/profile and Patty MCP tools.

Do not describe this as “Telegram attaches to the web API.” Say: **web and Telegram are separate doors into the same Render-hosted Hermes Patty runtime.**

## Current deployment shape

- Current branch of interest: `codex/patty-hermes-agent` in `pathway-web`.
- Render services are one business per web service, e.g. `patty-hermes-erose`, `patty-hermes-ggiata`, plus an ELT/base service.
- Each service has its own persistent Render disk mounted at `/opt/render/project/.data`.
- Each service has a single `PATTY_BUSINESS_ID`; the wrapper hard-403s if the JWT selected business does not match.
- For E+Rose pilot, the URL observed was `https://patty-hermes-erose-lxtn.onrender.com` and health returned `{"ok":true}`.

## Scope discipline for web plugging work

When the user says the current job is only to connect `/patty` Smart Mode to the Telegram business Hermes service, keep the answer and implementation scoped to routing. Do not pull memory, file persistence, sidebar UX, or Telegram token operations into that PR unless explicitly asked. The clean deliverable is: web selects a business, resolves the business's Render Hermes service URL, forwards `/api/patty/chat` to `/api/chat/stream`, and lets the Render wrapper enforce the `PATTY_BUSINESS_ID` boundary.

## Web /patty Smart Mode routing

In `my-app/src/app/api/patty/chat/route.js`, Smart Mode forwards upstream in this order:

1. `PATTY_AGENT_SERVICE_URL`
2. `AGENT_GATEWAY_URL`
3. `PATTY_API_BASE`
4. `PATTY_API_URL`
5. fallback to legacy Python Patty (`https://pathway-agents.onrender.com/api/chat/stream`)

For a one-business pilot, set:

```env
PATTY_AGENT_SERVICE_URL=https://patty-hermes-erose-lxtn.onrender.com
```

For multiple businesses, do **not** keep a single global URL. Route by `pattyUserContext.selectedBusinessId`. For early pilots, a `PATTY_AGENT_SERVICE_URLS` JSON env map can work, but production automation should use a Supabase routing registry (`patty_agent_services`) populated by the Render/onboarding flow. Prefer strict failure for unmapped businesses instead of silently falling back to legacy Patty; silent fallback causes debugging against the wrong backend.

**When the per-business backend is an exe.dev VM (not Render):** `/patty` can fail with the generic "Something went wrong" even with correct routing. There is a **multi-layer cascade**, and fixing one layer just reveals the next — work them in order: (1) exe.dev PRIVATE auth wall 401s Vercel's POST → fix with `EXEDEV_VM_TOKEN` in Vercel (sends `X-Exedev-Authorization`, keeps VM private); (2) once the wall passes, a proxy↔container PORT mismatch can 503 everything → make `share show --json` port agree with `docker ps` port; (3) the deepest trap — a **gateway-mode exe.dev VM serves ONLY a GET-only health server, no `/api/chat/stream` at all**, so `/patty` POST returns `501` HTML (Python `http.server`) regardless of token/port (Telegram works because it's a separate outbound door). THE BEST FIX keeps it on exe.dev with NO Render and NO new code: **enable Hermes's built-in `api_server` platform** (OpenAI-compatible `POST /v1/chat/completions`, model `hermes-agent`), bind it `0.0.0.0`, set `API_SERVER_KEY` (a network-bind safety guard REQUIRES the key), and publish that container port to the exe.dev-proxied host port. Then change the web route to POST `/v1/chat/completions` with `{model:"hermes-agent",stream:true,messages:[...]}`, send the api key in `Authorization` (NOT the Patty JWT) plus the exe.dev `X-Exedev-Authorization` token, and translate the SSE `chat.completion.chunk` deltas → the UI's NDJSON `{type:"token"/"assistant"}` events. Mint the exe.dev token with `ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=...`. CAVEAT: the `/v1` path is stateless — it carries NO per-user identity, so the agent greets whoever the VM's `memories/USER.md` names; inject identity via a prepended system message if per-user greeting matters. Full cascade, the api_server enablement recipe, probe ladder, dead ends (share-link), the `docker compose -p` double-container pitfall, the three required Vercel env vars, the shell-quoting/secret-masking time-sink (use a Python urllib probe), and the end-of-task PR-review hardening (sanitize upstream-error leakage, SSRF-harden the URL filter but prove your own VM still passes, verify a delegated subagent's `model:` name is `hermes-agent` not its own codename) are in `references/patty-exedev-vm-private-wall-smart-mode.md`. That reference ALSO covers (added later): the **two routing contracts** (never overload `PATTY_HERMES_SERVICE_URLS`=Render-wrapper `/api/chat/stream` vs the SEPARATE `PATTY_HERMES_DIRECT_URLS`=exe.dev `/v1/chat/completions` — run the vitest suite before pushing or you silently break a test); **exe.dev VM tokens are per-VM** so use a per-business `EXEDEV_VM_TOKENS` map, not a single shared token; and the **persistence pitfall** — `deploy-business.sh` rebuilds the box from git+Doppler and WIPES hand-applied `API_SERVER_*` env + the compose port publish (already broke prod once), so bake those into `optional_business_env` + committed compose + the business's Doppler. The reference now also carries the **RESOLVED multi-business config layout** actually shipped: which `API_SERVER_*` var goes in `optional_shared_env` (→ `prd_vm_shared`) vs `optional_business_env` (→ `prd_prod_<biz>`), that the `patty` Doppler configs do NOT inherit from `prd`, that the WEB-side maps (`PATTY_HERMES_DIRECT_URLS`/`_KEYS`/`EXEDEV_VM_TOKENS`) live in the SEPARATE `pathway-web` Doppler project (`prd`) which SYNCS to Vercel (not Vercel's UI, not the `patty` project), the secrets-vs-constants industry convention vs "match the repo's existing pattern" call, and minting exe.dev tokens at scale (unique `--label` per VM, only for VMs whose DNS resolves). It ALSO now covers (latest): GitHub Actions (`deploy-hermes-patty.yml`) auto-redeploys the VMs on merge to `main` (so \"merge and CI deploys\" — no manual SSH), the proxy-port uniformity rule (align the outlier VM's exe.dev proxy via `share port <vm> 8000` rather than per-business publish overrides, after verifying the mismatched port is stale/unused), and the concrete VM↔business mapping (green_collective's VM is the bare `hermes-patty.exe.xyz`). It ALSO covers the **bulk import of a VM's `.env` into a Doppler config** (`doppler configs create` + `secrets upload`) and the **branch-config SEED gotcha** — creating `prd_<agent>` seeds it from the environment's `prd` ROOT config, so it arrives pre-populated with possibly wrong-identity vars (e.g. `prd_patrick` seeded with `PATRICIA_*`); reconcile counts via set-diff and ask before pruning seeded foreign identity vars.

## Local dev env pitfall

Next dev loads `.env.development.local` before `.env.local`. In the `telegram-smart-mode-connection` worktree, `.env.development.local` once pointed at a prod-copy Supabase project while `.env.local` pointed at prod. If Smart Mode or `/patty` appears connected to the wrong DB, compare sanitized `NEXT_PUBLIC_SUPABASE_URL` values in both files.

A practical local fix for this worktree was:

```bash
cd my-app
rm .env.development.local
ln -s .env.local .env.development.local
```

Then restart `npm run dev`; Next must reload env at process start.

## Persistence boundaries

Do not say “everything lives on Render disk.” Separate the state classes:

- **Render disk / `HERMES_HOME`**: Hermes profiles, generated `config.yaml`, `.env`, `SOUL.md`, local Hermes `memories/`, `sessions/`, `state.db`, logs, `profile-registry.json`, and short-lived `patty-contexts/` request JSON files.
- **Daytona `/workspace`**: persistent terminal/code scratch workspace when `HERMES_TERMINAL_BACKEND=daytona` and `HERMES_TERMINAL_PERSISTENT=true`. This is not the product source of truth.
- **Supabase**: product/business data, `chat_conversations`, legacy `memories` table, and Supabase Storage artifacts/workspace bucket.

Known current gaps / facts:

- Web chat transcript is inserted into Supabase `chat_conversations` by the Hermes wrapper.
- Generated PDFs from the Hermes PDF tool are uploaded to Supabase Storage bucket `patty-workspaces` under `businesses/<business_id>/users/<user_id>/workspace/reports/...`.
- Current Hermes wrapper multipart upload handling was observed to keep only file metadata (name/type/bytes) and not persist uploaded bytes. Treat upload persistence as a missing piece until code changes prove otherwise.
- Hermes-native memory is local to Render disk unless explicitly bridged. Existing product memory in Supabase table/storage is not automatically the same as Hermes local memory.

## Patty business report storage tools

When adding or reviewing Patty MCP tools that read/write business-level report artifacts in Supabase Storage, keep the contract deliberately lean. The useful operational path is upload plus fetch-as-small-text-or-signed-link, not a buffet of inline binary modes.

Recommended shape:

- Upload into `patty-workspaces` (or `PATTY_WORKSPACE_BUCKET`) under `businesses/<business_id>/business/reports/...` using `business_id` from request state, never from tool args.
- Return the relative report path and storage path after upload so the agent can fetch the exact artifact later.
- Fetch should support only `return_mode` values `auto`, `text`, and `link` unless a caller proves another mode is needed.
- `auto` should return inline text for small text-like files and a signed link for binary files without downloading the object first.
- Do not return arbitrary report bytes as base64 through the MCP/agent response; big PDFs/images can blow context, gateway payloads, logs, and client rendering. Prefer signed links.
- Avoid fake `metadata` modes that only guess content type/path without verifying object existence. Rename to reference/link behavior or implement real storage metadata lookup.
- Add regression tests for tenant scoping (`businesses/other-business/...` must be prefixed under the current business), base64-mode rejection if removed, and binary `auto` returning a link without a download.

## Scale plan

For owner-only pilots, one Render service per business is acceptable and simple. To scale:

1. Add business-id → Render URL routing in the web route.
2. Prefer a Supabase routing registry (`patty_agent_services`) over a manually maintained Vercel env map. The onboarding automation should create/update the Render service, wait for `/health`, then upsert `business_id -> service_url` into Supabase. Vercel/Next should look this up at request time with a short cache.
3. Keep `PATTY_AGENT_SERVICE_URL` as a local/dev or emergency single-business fallback only. Do not rely on it as the production multi-business source of truth.
4. Generate `render.yaml` service blocks from a compact business config instead of copy-pasting 100+ lines per business.
5. Set per-business secrets (`TELEGRAM_BOT_TOKEN`, AgentMail key if used) in Render; keep shared secrets inherited from the base service where possible.
6. Later, design retention/backups for Render disk and explicitly bridge or migrate customer memory/uploads to Supabase-backed storage.

See `references/2026-06-automated-per-business-smart-mode-routing.md` for the recommended DB table, resolver shape, onboarding flow, and why Vercel env maps are only a pilot fallback.

## Verification checklist

- Before deploying a small Patty MCP/tooling change to Render, prefer a local real-service smoke when the change is not Render-specific. Source the appropriate prod/staging env, set only missing non-secret defaults such as `PATTY_WORKSPACE_BUCKET=patty-workspaces` and a known test `PATTY_BUSINESS_ID`, then call the actual MCP tool handlers with a fake request state against real Supabase/Storage. This catches storage-path, signed-link, and payload-mode issues faster than deployment roulette. See `references/local-patty-mcp-storage-smoke.md`.
- For standalone exe.dev wrappers like `hermes-patrick`, when the user asks why it stopped, first distinguish redeploy from crash: check VM uptime, docker events, container logs for SIGTERM, deploy/env mtimes, and current health/ready. Use `references/exedev-wrapper-stop-diagnostics.md` for the exact command sequence and interpretation.
- For Patrick Telegram responsiveness, do not rely on prompt-only acknowledgement instructions; `references/patrick-telegram-responsiveness-and-live-deploy.md` documents the runtime-enforced pre-dispatch ack pattern in `patrick-kanban-router` plus live verification.
- For Patrick/Patapop Kanban handoffs, post-task audits, “is it still working?”, GitHub App push failures, recurring `Bad credentials` after a previously working deploy, Vercel bot-email deploy blocks, browser-verification disputes, and worktree dependency/symlink issues, use `references/patrick-kanban-post-task-audit.md` and `references/patrick-github-app-auth-and-branch-safety.md`. Key rules: curl/urllib HTTP 200 is not browser verification; clear stale validation servers from `processes.json`; verify GitHub auth with token env explicitly removed; GitHub App tokens expire hourly and must refresh on demand via the Patrick token helper/gh wrapper/askpass; Vercel may reject `Patrick <patrick@workwithpathway.com>` even when GitHub App push auth is correct; Patapop worktrees may symlink env files only, never `node_modules`/`.next`/caches/build outputs.
- Render health: `curl https://<patty-hermes-service>/health` should return `{"ok":true}`.
- Render health: `curl https://<patty-hermes-service>/health` should return `{"ok":true}`.
- Local web: set `PATTY_AGENT_SERVICE_URL`, restart `npm run dev`, select the matching business in `/patty`.
- Expected safety behavior: selected business mismatch returns 403 from the Render service.
- Confirm which upstream is being used before debugging behavior; otherwise you may be testing legacy Python Patty while thinking you are testing Hermes Patty.
- If New Chat returns “Something went wrong”, tap/log the upstream NDJSON before guessing. A known Render-wrapper failure is `Hermes session create failed (400) ... invalid_title` because every Hermes session was created with `title: 'Patty conversation'`. Fix the Render service (`patty-agent-service/src/server.mjs`) to use a unique title per `sessionId` (or omit title if supported), then validate with `node --check src/server.mjs` and `npm test`.
- If “Something went wrong” AND the backend is an **exe.dev VM** (not Render), AND Telegram still works: walk the cascade in order, using the HTTP status to locate the layer. Tail container logs with timestamps and message `/patty` — if a fresh "hi" produces NO new log line, the request never reached the agent. (a) `POST /api/chat/stream` on the public host → `401` + `www-authenticate: Bearer, Basic` ⇒ exe.dev private wall → set `EXEDEV_VM_TOKEN` in Vercel (keeps VM private). (b) After token passes, `503` on everything through the proxy while local `127.0.0.1:<port>/health` is `200` ⇒ proxy↔container port mismatch → align `share show --json` port with `docker ps` port. (c) `200` on `/health` but `501` HTML on `POST /api/chat/stream` ⇒ the VM is a gateway-only deployment with a GET-only health server and NO web chat API. PREFERRED fix (stays on exe.dev, no Render): enable Hermes's built-in `api_server` platform (`/v1/chat/completions`, model `hermes-agent`, `API_SERVER_KEY`, bind `0.0.0.0`, publish to the proxied host port) and make the web route speak that OpenAI/SSE protocol. Alternatives: route to a Render chat-service, or add a custom `/api/chat/stream` app. See `references/patty-exedev-vm-private-wall-smart-mode.md`.

## More detail

See `references/2026-06-pathway-hermes-patty-render-routing.md` for the session-specific facts, URLs, files, and storage findings that motivated this skill.

## Wipe recurrence + fast re-enable (confirmed June 2026)

The deploy-wipe warning above FIRED AGAIN: erose's VM had zero `API_SERVER_*` lines in `/srv/patty/env/erose.env` and no `8765` publish, because the persistence PR (patty#19) was NOT on `origin/main` despite being assumed merged. Before relying on persistence, verify on the VM: `git show origin/main:hermes-patty/deploy/exe-dev/deploy-business.sh | grep -c API_SERVER` (0 = not merged = every redeploy wipes). Fast re-enable (worked verbatim): append the 4 `API_SERVER_*` lines to the env file REUSING the persisted key (`/srv/patty/env/.<biz>-api-key.txt` — matched Doppler `prd_prod_erose` exactly), add `"127.0.0.1:8000:8765"` to compose ports, REMOVE the stale `HERMES_API_SERVER_HOST/PORT` compose env lines, then `PATTY_DEPLOYMENT=<biz> docker compose -p <biz> up -d --force-recreate`. Verify 401-without-key then 200-with-key on `/v1/models`. erose proxy port confirmed 8000 via `share show --json`.

There is now also a MOBILE direct client of the api_server: the Expo Patty app (see the `expo-mobile-apps` skill, `references/patty-mobile-chat.md`) speaks the same two-door `/v1/chat/completions` contract from the device. Same keys, same contracts; RN-specific streaming gotchas live in that skill.

## Standalone Patty MOBILE app (Expo + assistant-ui native)

For the chat-only native mobile app (`mobile-app/` in pathway-web, worktree
`mobile-patty-chat`): product shape, the two transports (web `/api/patty/chat` vs
trial direct-to-VM `/v1/chat/completions`), anon-vs-service-key rules, the
"Google OAuth opened the website" root cause (Supabase Auth redirect allow-list,
dashboard-only fix), DEV_BYPASS_AUTH trial pattern, Expo tunnel/LAN pitfalls
(client isolation, EXPO_TUNNEL_SUBDOMAIN ngrok crash, worktree-.env mismatch),
and the tool-arg-masking file-corruption recovery recipe — use
`references/patty-mobile-standalone-app.md`. Before claiming any VM is
"connected", run `scripts/probe_vm_api_server.py <base_url>` — a real
two-door chat round trip, not just a health check.

