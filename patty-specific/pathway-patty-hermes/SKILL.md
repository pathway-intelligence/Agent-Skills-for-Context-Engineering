---
name: pathway-patty-hermes
description: Debug, activate, and scale Pathway Patty Smart Mode on per-business Hermes/Render services.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [pathway, patty, hermes, render, nextjs, telegram, smart-mode]
---

# Pathway Patty on Hermes

Use this when working on Pathway `/patty` Smart Mode, per-business Hermes bots/services, Telegram-backed Patty, or routing web Patty to hosted Hermes on Render or an exe.dev VM.

## Mental model

There are two doors into the same per-business Hermes Patty service:

- Web Smart Mode: `my-app /api/patty/chat` → `PATTY_AGENT_SERVICE_URL/api/chat/stream` → Render `patty-hermes-<business>` → local Hermes API server → Patty MCP tools.
- Telegram: Telegram bot token inside the same Render service → Hermes gateway → the same business-scoped Hermes profile/tools.

Do not confuse Render request logs with Telegram polling. Telegram may not show inbound HTTP request logs. Web Smart Mode should show inbound `POST /api/chat/stream` request logs on the Render service.

## Activation checklist for one business

For Render-hosted pilots:
1. Confirm the Render service is live: `GET https://patty-hermes-<business>.onrender.com/health` should return `{"ok":true}`.
2. In local/Vercel env, set:
   `PATTY_AGENT_SERVICE_URL=https://patty-hermes-<business>.onrender.com`
3. Ensure the selected business in the web UI matches the Render service's `PATTY_BUSINESS_ID`; mismatch correctly returns 403.
4. Restart Next/Vercel after env changes. Next dev reads `.env.development.local` before `.env.local`; stale `.env.development.local` can silently point at the wrong Supabase project.
5. Send a Smart Mode message and verify Render request logs show `POST /api/chat/stream` with `userAgent="node"`.

For exe.dev VM pilots, keep the same web contract but replace the hosting layer:
1. Use `ssh exe.dev` only as the lobby/control plane and `ssh <vm>.exe.xyz` for the actual VM. Every VM has `https://<vm>.exe.xyz/` via exe.dev's proxy.
2. Run `patty-agent-service` on the VM, not raw Hermes as the public endpoint. The public contract remains `POST /api/chat/stream` returning NDJSON; Hermes API server/gateway should stay bound to localhost behind the wrapper.
3. Expose only the wrapper port: `ssh exe.dev share port <vm> 8080`. Do NOT reflexively `share set-public` to make web access work — exe.dev's private wall accepts machine callers via a VM token (see "exe.dev private wall + machine auth" below), so you can keep the VM private AND let Vercel in. Only go public if the user explicitly accepts it. Keep SSH and raw Hermes private regardless.
4. Set the web route URL to the exe host, e.g. `PATTY_AGENT_SERVICE_URL=https://<vm>.exe.xyz` for a single demo or `PATTY_HERMES_SERVICE_URLS='{"<business-id>":"https://<vm>.exe.xyz"}'` for secure multi-business routing.
5. Verify the exe.dev share is aimed at the wrapper port before blaming Vercel or Supabase: `ssh exe.dev 'share show <vm>'` must show the same port that is actually listening on the VM (`ssh <vm>.exe.xyz 'ss -ltnp'`, usually `127.0.0.1:8080`). A Vercel external API line like `POST <vm>.exe.xyz/api/chat/stream → 503` can simply mean exe.dev is proxying to dead air (for example share port `8000` while the wrapper listens on `8080`). Fix with `ssh exe.dev 'share port <vm> 8080'`.
6. Verify `GET https://<vm>.exe.xyz/health` then send a Smart Mode message and watch the VM service logs for `POST /api/chat/stream`. If `/health` works locally but `POST /api/chat/stream` returns `501 Unsupported method`, the proxy is no longer the issue; the running service is the wrong/minimal wrapper or missing POST handling, so start/deploy the proper `patty-agent-service` wrapper.

## Triage: "/patty works everywhere else but fails for ONE business"

Symptom: chat UI shows "Something went wrong. Please try again." for a single business while every other business works. This is almost always a per-business ROUTING problem in `my-app /api/patty/chat`, not the business's Hermes box itself. Work it in this order before touching any VM/env:

1. Confirm the business's OWN backend is healthy and correctly linked. SSH the box, `docker ps`, then `docker exec <cid> sh -c 'env | grep -iE "PATTY_BUSINESS|SLUG|RESTAURANT"'`. Matching `PATTY_BUSINESS_ID`/slug + clean startup logs = the box is fine; stop suspecting it.
2. Tail the box logs WITH timestamps (`docker logs -t --tail 30 <cid>`) and compare against the box's `date -u`. If your failing message produced NO new log line, the request never reached this container — the break is UPSTREAM in pathway-web routing, full stop. Do not chase the loudest old error in the log (e.g. a stale `execute_sql` `%` placeholder error from minutes ago); match timestamps to YOUR message first.
3. Probe every candidate backend URL for that business and read the HTTP code. A `503` means the routing map points at dead air; a `307` on an exe.dev VM means alive (exe.dev's auth/proxy redirect). The live backend is frequently NOT the one the env map names.
4. Read `my-app/src/app/api/patty/chat/route.js` endpoint resolution. On bare `main` it only reads the global chain `AGENT_GATEWAY_URL` -> `PATTY_API_BASE` -> `PATTY_API_URL` and IGNORES `PATTY_HERMES_SERVICE_URLS` entirely — so per-business routing does nothing unless you are on `feat/patty-hermes-web-routing-config` (or it merged). The map existing in `.env.local` is NOT proof the code reads it; the reader (`resolvePattyChatEndpoint(selectedBusinessId)`) lives on that branch.
5. Two independent failure modes, both needed to be correct: (a) the routing CODE must read the map (right branch), and (b) the map VALUE for that business must point at the live backend. E+ROSE broke on both: `main` ignored the map, AND the map pointed `3c773c27-...` at a dead `patty-hermes-erose-lxtn.onrender.com` (503) while the only live backend was the exe.dev VM `hermes-patty-erose.exe.xyz` (307).

Before swapping a routing value to an exe.dev VM, verify the VM speaks the same web contract (`POST /api/chat/stream`, `Authorization: Bearer <jwt>`, JSON `{phone_number, message}`, NDJSON response) — a raw Hermes gateway or minimal health wrapper returns `501 Unsupported method` and you'll swap one error for another. See `references/patty-single-business-routing-triage.md`.

## Naming/hostname and VM-access pitfalls

exe.dev VM names for Patty are NOT consistently ordered. The shared Patty VM is `hermes-patty`, but the per-business one is `hermes-patty-erose` (word order `hermes-patty-<business>`), NOT `patty-hermes-erose`. If a hostname does not resolve (`Could not resolve hostname`), it's likely word-order; brute-check variants with `host <name>.exe.xyz` before assuming the VM is missing. Team VMs you have access to do NOT appear in your personal `ssh exe.dev ls` (the `--a` team flag is admin-only) — but you can still SSH directly to `<vm>.exe.xyz` with the right hostname, because the lobby (`ssh exe.dev`) and the VM (`ssh <vm>.exe.xyz`) are separate doors. Also: one-VM-per-business is a valid deployment shape — a single `green-collective.env` / single container on a box is correct by design, not a missing-tenant bug. The `businesses.yaml` registry is a phone book read by the deploy script, NOT by the running container; editing it changes nothing live, and a config edit never reaches an already-running container until it's recreated.

## Routing pitfalls

- For exe.dev pilots that already run a Telegram-connected Hermes/Patty process, do not kill or replace that bot just to unblock web Smart Mode. The Telegram process may legitimately bind `127.0.0.1:8080` and expose a small `HermesPatty/0.1` health server that returns 501 for `POST /api/chat/stream`. Run the web `patty-agent-service` wrapper on a separate port (for example `PORT=8081`) and point the exe.dev HTTPS proxy at that port with `ssh exe.dev 'share port <vm> 8081'`. The public web port must serve the Node `patty-agent-service` wrapper; Hermes API/gateway remains localhost behind it.
- When starting `patty-agent-service` manually on exe.dev, source env vars into the same shell before `npm start`; `src/start-hermes.mjs` does not auto-load `.env`/`.env.local`. Use `set -a && source .env && set +a && PORT=8081 npm start`. Missing `PATTY_INTERNAL_JWT_SECRET` despite a present env file means the file was not sourced.
- Render deployment defaults like `HERMES_HOME=/var/data/hermes` do not fit exe.dev VMs unless that path exists and is writable. For exe.dev, use a home-owned path such as `HERMES_HOME=/home/exedev/hermes`; if a Telegram Hermes gateway already owns the default API port, set the web wrapper to a separate `HERMES_API_SERVER_PORT` such as `8766`.
- The web route must prioritize `PATTY_AGENT_SERVICE_URL` before legacy `AGENT_GATEWAY_URL`, `PATTY_API_BASE`, and `PATTY_API_URL`. If omitted, Smart Mode ignores the Hermes service and falls back to old Python Patty.
- The web route must prioritize `PATTY_AGENT_SERVICE_URL` before legacy `AGENT_GATEWAY_URL`, `PATTY_API_BASE`, and `PATTY_API_URL`. If omitted, Smart Mode ignores the Hermes service and falls back to old Python Patty.
- For multi-business rollout, a single `PATTY_AGENT_SERVICE_URL` is insufficient. Add a `business_id -> service URL` map and route based on `pattyUserContext.selectedBusinessId`; avoid silent fallback to old Patty for mapped owner pilots.
- When wiring web Smart Mode to Telegram-connected Hermes services, route by `business_id`, not `restaurant_id`: the Render wrapper enforces `JWT selected_business_id === PATTY_BUSINESS_ID`. If the user says “4 restaurants” but services are configured with `PATTY_BUSINESS_ID`, sharpen the terminology before designing the mapping.
- For unmapped businesses, fall back explicitly to the current Claude Agents SDK / local web agent path. Do NOT reuse a single global Hermes URL as the fallback, because that sends the request to the wrong business service and correctly 403s/503s. In code, once `PATTY_HERMES_SERVICE_URLS` exists, an unmapped business must skip `PATTY_AGENT_SERVICE_URL` and use `AGENT_GATEWAY_URL`/legacy Claude path instead. See `references/web-smart-mode-business-routing.md` for the concrete routing shape, regression test, and expected logs.
- `feat/patty-hermes-web-routing-config` is hosting-provider agnostic, not Render-only. Keep/use that logic for exe.dev too: the map value simply changes from `https://patty-hermes-*.onrender.com` to `https://<vm>.exe.xyz`. It is still the safe tenant-routing layer for business-specific Hermes services.
- When asked for the Vercel `PATTY_HERMES_SERVICE_URLS` env, derive it from Render services + the branch `render.yaml` + DB business IDs; do not guess from service names. For exe.dev, derive it from the explicitly created VM URLs plus verified Pathway business IDs, not from VM names alone. Render MCP does not expose hidden env values, and base/secret-source services may need profile-hash cross-checking. See `references/web-smart-mode-env-from-render.md`.
- Add temporary logs while debugging:
  - Fast route: `FAST /api/patty/chat/agent hit`
  - Smart route: `SMART /api/patty/chat hit; upstream = ...`
  - Optionally tap upstream NDJSON chunks to see real Hermes error events rather than UI-sanitized "Something went wrong".

## New Chat / stream lifecycle pitfall

Smart Mode's legacy hook (`use-patty-chat.js`) streams NDJSON and mutates UI state from events. If New Chat clears state while an old stream is still active, stale events can leak into the new chat. If aborting the old request, Hermes may log `Interrupted during API call` and return a tiny error stream. The robust fix is to track a per-request local `runId` and ignore events from stale runs after New Chat; aborting alone is not enough.

Separate backend pitfall: the Render wrapper must not create every Hermes session with the same title. Hermes API rejects duplicate session titles with `invalid_title` even when the session id is unique. If Smart Mode returns a tiny NDJSON error like `Hermes session create failed (400): Title 'Patty conversation' is already in use...`, patch `patty-agent-service/src/server.mjs` so `ensureHermesSession()` uses a unique deterministic title such as `Patty conversation ${sessionId.slice(-12)}` or omit the title if the API allows it. Run `node --check src/server.mjs` and `npm test` in `patty-agent-service` before deploying.

## Standalone Patty mobile app

When the user is working in `mobile-app/` and asks for a clean Patty-only mobile experience, treat it as a separate Expo app, not an embedded web client. The product boundary is: Supabase login/auth, business-scoped Patty chat, and environment-driven per-business Patty VM routing. Do not route through `my-app`, do not link to the website, and do not bring back old operational tabs unless explicitly requested.

For native Google OAuth in this standalone app, use Expo/Supabase mobile auth: `expo-linking` + `expo-web-browser`, `WebBrowser.maybeCompleteAuthSession()`, `Linking.createURL('auth/callback')`, `supabase.auth.signInWithOAuth({ provider: 'google', options: { redirectTo, skipBrowserRedirect: true } })`, `WebBrowser.openAuthSessionAsync(...)`, then accept either token fragments via `setSession` or auth-code callbacks via `exchangeCodeForSession`. Add the Expo Go tunnel callback and custom-scheme callback to Supabase's redirect allowlist. See `references/standalone-patty-mobile-expo.md` for the full checklist, package/version notes, and verification loop.

Workflow pitfall: if a patch fails mid-implementation, re-read the current file and continue immediately. Do not stop at the failed patch or make the user prompt you again. For mobile changes, finish by running `typecheck`, `lint`, `expo-doctor`, restarting the Expo tunnel, and giving the exact Expo Go URL.

## Standalone Patty mobile app

When building or modifying `mobile-app/` as a Patty-only Expo app, treat it as a completely separate product surface, not a mobile wrapper around `my-app` or `/patty`. The user explicitly wants a NEW APP: Supabase auth, business-scoped Patty chat, and nothing else.

Hard rules for this class of work:
- Do not add or route through `my-app`, Next.js API routes, `workwithpathway.com`, `API_BASE_URL`, or website deep links.
- Do not validate by opening Expo web or localhost in a desktop browser as if it were the app. Browser use is only acceptable for a QR launcher; the app itself must be tested in Expo Go/simulator/device.
- Strip old operational mobile tabs/features unless requested: inventory, order guide, waste, tab shells, web helpers.
- Resolve business scope directly from the logged-in Supabase user where possible: `supabase.auth.getUser()` → `user_restaurants.user_id` → unique `business_id` → `restaurant_businesses`. If zero businesses, error clearly; if multiple businesses, do not pick randomly — block until mobile supports business switching.
- Configure Patty backend URLs with standalone mobile env such as `EXPO_PUBLIC_PATTY_VM_URLS` / `EXPO_PUBLIC_PATTY_DEFAULT_VM_URL`; the app should call the business VM wrapper directly, not the website.

Identity/deep-link pitfall: do not leave legacy Pathway app identity in place. A new Patty app should use its own name/slug/scheme/bundle id (for example `name: Patty`, `slug: patty-mobile`, `scheme: patty`, `com.pathway.patty`). Leaving `name: Pathway`, `slug: pathway-mobile`, or `scheme: pathway` can make Expo/iOS deep links feel like they opened the existing website/app, which violates the brief.

OAuth pitfall: Google OAuth may briefly open a browser for provider login, but the redirect must return to the mobile app, not the website. For Expo Go/LAN/tunnel, allowlist the generated callback (`exp://.../--/auth/callback`) in Supabase. For standalone builds, allowlist `patty://auth/callback`. Use `expo-web-browser` + `expo-linking` + Supabase `signInWithOAuth({ provider: 'google', options: { redirectTo, skipBrowserRedirect: true } })`, then handle both implicit token callbacks and PKCE `code` callbacks.

Verification checklist before reporting done:
- Search app source (excluding lockfiles/node_modules) for website/web leftovers: `workwithpathway`, `my-app`, `API_BASE_URL`, `react-native-web`, `pathway://`, old bundle/slug strings, and direct website URLs.
- Run `npm run typecheck`, `npm run lint`, and `npx expo-doctor`.
- Restart Expo with `--clear` after changing app identity/deep-link config; stale Metro config can keep serving the old identity.
- Provide an Expo Go URL/QR for native testing. If tunnel/ngrok fails, use LAN and say so plainly; do not substitute Expo web.

### CRITICAL nuance: "completely separate" = SEPARATE UI SURFACE, not necessarily separate transport

The blanket rule above ("never route through my-app / API_BASE_URL; talk to the VM directly") is NOT always what the user means by "completely separate app." Sharpen the terminology BEFORE designing transport. In at least one session the user clarified, verbatim: *"let me clarify what I mean by no website. Use any APIs and stuff from there you want, the app shouldn't just be a mobile port/redirect to the website."* That means:

- The constraint is about the PRODUCT SURFACE: the app must be a native chat UI, not a webview/redirect/mobile-port of the website. It must NOT bring back website tabs (inventory/order-guide/waste).
- REUSING the website's HTTP APIs for identity + chat transport is EXPLICITLY ALLOWED and is usually the SIMPLER, more secure path. Confirm with the user which they mean — direct-to-VM vs reuse-site-APIs — with a clarify question; do not assume direct-to-VM.

Why API reuse is often the right call (verified against pathway-web `main`):
- The pathway-web middleware ALREADY accepts a Supabase `Authorization: Bearer <token>` on `/api/*` for mobile clients (`middleware.js`: validates via `supabase.auth.getUser(token)`, builds `getUserContext(user.email)`, injects `x-user-context`, and SKIPS CSRF for the bearer path). So a mobile app's existing `apiFetch` (anon-key Supabase client + SecureStore tokens) hits these routes with ZERO new server work.
- Identity bootstrap needs NO new endpoint: `GET /api/user/context` already returns `{ userId, email, role, isSuperAdmin, businessId, businessName, selectedBusinessId, selectedBusinessName, gatedPages }`. Superadmin switch list = `GET /api/businesses` (already 403s non-superadmins).
- "Superadmin" = `users.role === 'superadmin'` resolved SERVER-SIDE via the service-role `createAdminClient` (in `getUserContext`). A mobile binary must NEVER hold the service-role key, so the role/business lookup CANNOT be done on-device — it MUST come from a server (the website API, or a Supabase RLS/RPC, or the VM). The website API is the path that needs no new code.
- Chat transport via `POST /api/patty/chat` (Bearer): body `{ message, session_id?, selected_business_id?, page_context? }`, response streams `application/x-ndjson` (NOT OpenAI SSE). `selected_business_id` is exactly how a superadmin switches business (scoped by `getPattyScopedUserContext`, which 403s out-of-scope). The route already resolves business→VM (PR#554) and translates upstream SSE→NDJSON, so the app holds zero VM secrets.

assistant-ui native integration seam (from `@assistant-ui/react-native` types/README, v0.1.x): use `useLocalRuntime(adapter)` + `AssistantRuntimeProvider` + native `Thread`/`Composer`/`Message` primitives. The `ChatModelAdapter` is `async *run({ messages })` yielding `{ content: [{type:'text', text}] }`. Write a custom adapter whose `run()` POSTs to `/api/patty/chat`, parses the NDJSON `{type: token|assistant|error}` envelope, and yields accumulated text. WE parse NDJSON, so there is no SSE-vs-NDJSON mismatch and `@assistant-ui/react-ai-sdk` is not needed. (Metro still needs `unstable_enablePackageExports = true` + `assistant-cloud` as a direct dep — see the assistant-ui note above.)

Superadmin business switcher: an in-chat HEADER control (dropdown/sheet), not a separate tab or pre-chat screen, is a clean V1 shape — switching flips `selected_business_id` and resets the thread so contexts never bleed across VMs. V1 sessions can be fully ephemeral (new `session_id` per launch, nothing persisted). Keep both sign-in methods (email/password + Google) but DROP self-serve Sign Up (accounts are provisioned; signup dead-ends at a 403).

See `references/mobile-patty-via-website-apis.md` for the full verified contract and the grill-resolved V1 decision set.

#### Pitfall: "it opened the website and I'm chatting on workwithpathway.com" is the OAUTH REDIRECT, not a webview

The most common false alarm on this app: user finishes Google sign-in and lands in an in-app browser showing the website, concludes "this is just a port." The native chat screen has NO WebView — `grep -rn "WebView" app/ src/` proves it. What actually happened: `supabase.auth.signInWithOAuth({ provider:'google', options:{ redirectTo } })` opens a browser to Google → the SHARED Supabase project's `/auth/v1/callback` → Supabase then redirects to whatever is in its redirect allow-list. If the app's `redirectTo` (`patty://auth/callback` in a build, `exp://...` in Expo Go) is NOT in that project's Redirect URLs, Supabase falls back to its Site URL = the website, and the in-app browser just SITS on the website fully loaded. Fix is config, not code: in the Supabase project → Authentication → URL Configuration → Redirect URLs, add `patty://auth/callback` AND the exact `exp://<tunnel-or-lan>` URL. Until those are added, every Google login dumps the user on the website regardless of env. (Email/password sign-in via `signInWithPassword` uses NO browser/redirect — it's the fastest way to PROVE the native app is standalone before touching Supabase config.)

#### CRITICAL: token issuer (Supabase project) MUST equal the validator (the website's /api/*) — or 401

Because identity + chat go through the website's `/api/*` (Option 2), and the website validates the app's bearer token with ITS OWN Supabase project, the app's Supabase project and the website's Supabase project MUST be the same one. Mixing them = the app mints a token from project A, the website calls `supabase.auth.getUser()` against project B, token is invalid → 401 on every API call. This bites HARD when "staging" is attempted: a session had THREE Supabase projects in play (prod `iuprd`, a stray `dsxpii` in `my-app/.env.development.local`, and the user's staging `fojily` in the mobile `.env`) and nothing matched. There is no separate staging WEBSITE deployed, so "full staging" requires running the website LOCALLY pointed at the same Supabase project the app uses, with the app's `EXPO_PUBLIC_API_BASE_URL=http://<mac-LAN-ip>:3000` (NOT localhost — the phone can't reach the Mac's localhost). Remember Next dev loads `.env.development.local` BEFORE `.env.local` and it WINS — a stale `.env.development.local` silently points the local website at the wrong Supabase project.

#### EXPO_PUBLIC_ inlines into the shipped bundle — anon key in the app, service key NEVER

When the user asks "should I use the service key instead of anon" in the mobile `.env`: NO. Anything prefixed `EXPO_PUBLIC_` is INLINED into the shipped JS bundle and is trivially extractable from the binary. The app gets the ANON key only (`"role":"anon"`, RLS-respecting, public-safe by design). The SERVICE key (god key, bypasses all RLS) is server-side ONLY. The distinction that confuses users: when you run the WEBSITE locally against staging Supabase, the LOCAL WEBSITE does need the service key (for `createAdminClient()` role/business lookups) — but that lives in `my-app/.env.development.local` on the Mac, NEVER in the app's `EXPO_PUBLIC_*`. So "yes the website needs the service key" and "no the app must never hold it" are both true and not a contradiction. Verify a pasted key's role by decoding the JWT payload (`...| base64 -d | grep role`); `sb_secret_`-format keys are opaque and you can't tell which project they belong to without checking the dashboard. Read-blocked `.env` files: use the terminal tool with values masked (`sed -E 's/=.{0,6}.*/=…masked/'`), since `read_file` refuses secret-bearing env files.

See `references/mobile-patty-oauth-and-env-traps.md` for the full OAuth-redirect / Supabase-project-matching / EXPO_PUBLIC-secret debugging recipe.

#### Pitfall: existing `mobile-app/` WIP may already encode the REJECTED direct-to-VM path

Earlier passes (and the older guidance lower in this very skill) pushed direct-to-VM: VM URLs baked into the app via `EXPO_PUBLIC_PATTY_VM_URLS` / `EXPO_PUBLIC_PATTY_DEFAULT_VM_URL`, role/business read straight from Supabase on-device (`usePattyBusinessContext` querying `user_restaurants`), and NO superadmin switcher (it would THROW on multi-business). If the user has since chosen the reuse-site-APIs path (Option 2), that WIP is WRONG and must be ripped out, not extended. Before building, AUDIT what's already in `mobile-app/`:
- `git status` the worktree — uncommitted gut/scaffold work is common (someone, or a prior agent, started it).
- `grep -rn "getPattyVmUrlForBusiness|PATTY_VM_URLS|usePattyBusinessContext|user_restaurants|restaurant_businesses" src/ app/` — any hit = leftover direct-VM/direct-DB plumbing to delete.
- Replace with: `constants/api.ts` exposing ONE `API_BASE_URL` (the website); `lib/pattyStream.ts` POSTing `/api/patty/chat` and parsing the NDJSON envelope; `usePattyContext` calling `/api/user/context` (+ `/api/businesses` for superadmins, supporting MULTIPLE businesses); `usePattyRuntime(selectedBusinessId)` keyed so a business switch re-creates the runtime (fresh ephemeral session + cleared thread).
- After rewrite, re-grep to PROVE zero leftover references, then `npx tsc --noEmit` and `npx eslint` to prove it compiles clean before claiming done.

Note: the two transport models are mutually exclusive and BOTH are documented in this skill (direct-to-VM further down, reuse-site-APIs here). They are not a menu to mix — confirm which one the user wants with a clarify question first, then make the codebase consistent with that ONE choice. Do not leave both `EXPO_PUBLIC_PATTY_VM_URLS` and `/api/patty/chat` wiring in the same app.

## Embedded Patty chat modules

Use the existing Patty chat hook/components instead of building a separate mini-chat. For dashboard/home modules, `usePattyChat({ fetchSessionsOnMount: false })` can power an inline chat while avoiding an eager session-list fetch. Pass the selected business context through to the chat view.

For `mobile-app/`, build a completely separate native Patty-only app, not a web wrapper and not a Pathway web API proxy. Keep Supabase auth/secure session storage in the mobile app, resolve the logged-in user's linked `business_id` directly from Supabase, and route to Patty via mobile-owned env config such as `EXPO_PUBLIC_PATTY_VM_URLS` / `EXPO_PUBLIC_PATTY_DEFAULT_VM_URL`. The only UI should be login + Patty chat; remove old operational tabs/surfaces unless explicitly requested. When previewing, do not present Vivaldi/localhost web pages as the app — use Expo Go, simulator, or a device. A browser page is acceptable only as a QR/dev launcher and must be described as such. See `references/mobile-patty-chatbot-infra.md` for the minimal standalone integration shape.

If using `@assistant-ui/react-native` in the standalone Expo mobile app, add `metro.config.js` with `config.resolver.unstable_enablePackageExports = true`; otherwise Metro may fail to resolve assistant-ui subpath exports like `@assistant-ui/core/react`. Also add `assistant-cloud` as a direct dependency even if cloud persistence is not used: `@assistant-ui/core` imports it from optional cloud runtime code and Metro can still bundle that path. `@assistant-ui/react-ai-sdk` is not needed for Patty's NDJSON contract; use `useLocalRuntime` with a custom `ChatModelAdapter` that adapts Patty NDJSON to assistant-ui text updates.

When the user asks for a "completely separate mobile app," do not connect `mobile-app` to `my-app`, `workwithpathway.com`, or the Next `/api/patty/chat` proxy. The mobile app should authenticate with Supabase directly, resolve the user's linked `business_id` directly from Supabase, and talk directly to the configured Patty VM/wrapper URL for that business. Treat Vivaldi/localhost only as an Expo Go QR launcher, never as proof of the app UI. See `references/mobile-patty-standalone-assistant-ui.md` for the full standalone architecture, SDK 54 upgrade checklist, Expo Go tunnel debugging, and grep guard.

Native preview discipline: if the user asks to see the mobile app, do not serve Expo web in a desktop browser unless they explicitly ask for web. Start native Expo (`npx expo start --port <port> --host lan`) and give/open the `exp://<lan-ip>:<port>` Expo Go URL/QR. If iOS simulator tooling is unavailable, say that clearly instead of substituting a web page and calling it mobile.

Important correction from mobile Patty work: when the user asks for a **mobile app** and says it should be **completely separated**, do not solve it by adding `my-app` helper routes or previewing only the Expo web target in Vivaldi. Keep the implementation inside `mobile-app/`, resolve the logged-in user's linked business directly from Supabase in the mobile app, and configure future per-business Patty VM links through mobile env vars such as `EXPO_PUBLIC_PATTY_VM_URLS`. Expo web export is only a bundle sanity check; native preview should be via `npx expo start` / Expo Go or a real simulator if tooling exists. See `references/mobile-patty-standalone-assistant-ui.md` for the standalone architecture, assistant-ui notes, and verification pattern.

When an embedded module can expand to `/patty`, preserve continuity by linking to `/patty?session=<highlightedSessionId>` after the inline chat has a session. Teach the full `/patty` page to read the `session` query param, call `chat.handleSelectSession(sessionId)` after sessions/business context are ready, then remove the query from the URL.

Embedded chat modules must also wait for `usePattySelectedBusiness()` to resolve before allowing sends. Disable the input and suggestion/prompt buttons while `selectedBusinessId` is null, and guard direct suggestion handlers too. Multi-business users can otherwise submit before scope resolves, causing `/api/patty/chat` to reject with the single-active-business scope error.

UI pitfall: if a wrapper tile/card has both `actionHref` and whole-card navigation, using `actionHref` for the header expand link may also make the entire card redirect. Add an explicit opt-out like `enableCardNavigation={false}` for interactive embedded chat tiles. Avoid rendering a second manual "Expand to full chat" link inside the tile when the shared tile header already renders one. Put suggestion prompts below the chat box when users need the module to feel like a chat surface, not a redirect card.

Sizing pitfall: inline Patty must not force the home grid row to grow permanently. Remove hard module `min-h-*` wrappers, make the tile body `h-full min-h-0`, keep the chat viewport `min-h-0 flex-1 overflow-hidden`, and let only the message pane/input scroll internally. In `ChatInputBox`, the JS auto-resize cap (`Math.min(scrollHeight, maxTextareaHeight)`) is not enough by itself; the `<textarea>` needs `overflow-y-auto` plus `max-h-*` so long drafts scroll inside the input instead of expanding the module. For the home grid, prefer fixed `gridAutoRows: "${ROW_HEIGHT}px"` over `minmax(..., auto)`; `auto` lets oversized content stretch the entire row. If making inline Patty the default home experience, update the module catalog default/min size as well (for example Ask Patty `default: { w: 2, h: 4 }`, `min: { w: 2, h: 3 }`) so fresh/reset layouts match the UI.

## Branch/source-of-truth pitfalls

- `patty-agent-service` may be absent, blank, or untracked on ordinary Pathway branches. Do not assume the current branch contains the wrapper. The source-of-truth branch for the Hermes wrapper has been `codex/patty-hermes-agent`; verify with `git ls-tree -r --name-only codex/patty-hermes-agent patty-agent-service` before telling the user to deploy it.
- If staying on another branch, bring the wrapper over explicitly from the source branch, e.g. `git checkout origin/codex/patty-hermes-agent -- patty-agent-service`, then review diffs. Also check whether `my-app/src/app/api/patty/chat/route.js`, `render.yaml`, and tests need the corresponding routing changes.
- Do not describe `patty-agent-service` as present on `main`/the current worktree unless Git confirms it is tracked there. If `git status` shows `?? patty-agent-service/`, it is local/untracked, not branch state.
- When asked “where is the branch?”, answer with the canonical pushed/tracked branch, not merely the local worktree where a test happened. Check `git worktree list`, `git branch -a -vv --list '<name>'`, `git branch -a --contains <commit>`, and equivalent commits across branches before finalizing. For E+Rose Smart Mode, `telegram-smart-mode-connection` was a local test kitchen/worktree, while `feat/patty-hermes-web-routing-config` was the proper pushed routing branch containing the equivalent Smart Mode business-routing commit.

## Scheduled SQL reports / test emails

When a user asks whether a recurring restaurant report changed, whether a remembered report tweak landed on main, or asks for a test email, treat it as two separate checks: report code/template state and underlying source-data changes. For SQL-backed scheduled reports in `pathway-agents/menu-manager-sdk`, inspect `scheduled_reports`, `services/sql_reports/<script>.sql`, `services/sql_reports/<script>.py`, and PR/branch state before sending. If a fix is pushed but not merged, send the test email from a temporary worktree at that fix branch and override recipients to the internal/user-only address; do not send from main and imply it verifies the unmerged fix. See `references/pathway-scheduled-sql-report-triage.md`.

Pitfalls from Ggiata bread internal-preview work:
- Reuse the existing non-agentic SQL report pipeline (`run_sql_report` → `rows_to_csv` → `_load_analysis` → `_render_sql_report_email` → `EmailService.send_html_email_with_attachments`) instead of adding a parallel internal endpoint. For internal previews, add proof/agentic preview flags to the renderer path; do not build a second send route unless the user explicitly asks for one.
- If the user says the preview must use “hosted Patty,” verify the call is actually going through the deployed service. A local `MenuManagerAgent` test is useful for development, but do not describe it as Render/Hermes-hosted Patty. Be explicit about local vs hosted runtime.
- Internal-preview proof checks should include deterministic continuity: this report’s “Previous Week” must equal the previous report’s “Last Week” (`latest_week - 7 days`). Fail loudly if the second-newest week is missing or skipped.
- Agentic QA should investigate warnings, not summarize them. Prompt Patty to query available read-only purchase data for invoice counts, purchase row counts, invoice-date/day coverage, vendor/SKU leakage, credits/backfills, and per-location/per-bread-type jumps. Require at least 95% confidence before suggesting a cause; otherwise say the cause is unknown and name the specific follow-up check.
- Format proof-check and Patty analysis for email skimming: dashboard-style cards, short bullets, no markdown blobs, no `<working>` notes, no long paragraphs, and no nested bullets. User specifically disliked wall-of-text analysis in this report context.
- When a SQL report is ordered oldest→newest, pass the latest rows to Patty’s prompt, not the first rows. Otherwise Patty may analyze stale historical context and complain it cannot see the latest week.

For internal SQL report previews, do not use the normal customer-send path (`_execute_sql_report`) when the user asks to test preview/proof-check/Patty QA behavior. Use `ReportExecutor.render_sql_report_preview(..., include_proof_check=True, include_agentic_review=True)` and pass a real started `MenuManagerAgent`; `agent=None` correctly produces "No Patty agent was provided" and does not verify agentic analysis. For deployable preview sends, expose/call a hosted internal endpoint that creates the agent inside the hosted service and passes it into the renderer, rather than running a local one-off script. See `references/sql-report-internal-preview-qa.md` for the concrete pattern and pitfalls.

Internal preview readability matters. Agentic QA should render like the dashboard cards below it, not as a collapsed markdown paragraph. Ask Patty for a short, skimmable review with bounded bullets, a separate "Warning explanations" section, and no `<working>` narration. Patty may propose reasons for deterministic warnings only when evidence makes them at least 95% likely; otherwise it should say the reason is unknown and name the missing check. The deterministic proof-check should include continuity checks such as: the new report's Previous Week must equal the prior report's Last Week (deterministically, latest week minus 7 days) so missing/duplicated weeks are caught before customer send.

For internal SQL-report previews, use `ReportExecutor.render_sql_report_preview(...)`, not `_execute_sql_report(...)`. If the preview includes an agentic Patty review, pass a started `MenuManagerAgent` via `agent=...`; otherwise the preview correctly renders "No Patty agent was provided". Hydrate the agent with a real internal user/business/location context, start it before rendering, and always stop it in `finally`. If local env only has `SUPABASE_SERVICE_ROLE_KEY`, set `SUPABASE_KEY=$SUPABASE_SERVICE_ROLE_KEY` for the SDK/MCP services so Patty's tools can query data.

Preview QA/prompt pitfalls the user explicitly cares about:
- The deterministic proof-check must include a continuity handoff: new report `Previous Week` should equal prior report `Last Week` (`latest_week - 7 days`). Fail if the second-newest week is missing/skipped.
- Agentic analysis must be evidence-backed and useful: ask Patty to query/read source purchases when tools exist, compare invoice/purchase/day counts, detect missing days/backfills/duplicates/vendor leakage, and explain deterministic warnings only when the cause is at least ~95% supported. If not, say the cause is unknown and name the exact follow-up check.
- Do not feed Patty stale report rows. Many CSV reports are ordered oldest→newest; bounded prompt context should include the latest rows/tail.
- Format internal analysis like dashboard cards, not a text wall. Render Patty sections as compact cards (Summary, Evidence checked, Warning explanations, Concerns, Recommended next check), strip markdown markers, preserve bullets, and keep the prompt concise: short summary, max 3–4 bullets per section, no `<working>` narration.

See `references/pathway-scheduled-sql-report-triage.md` and `references/ggiata-bread-internal-preview-qa.md`.

### Internal preview QA expectations

For internal preview versions of scheduled SQL reports, do not use the ordinary customer-send path and call it verified. Use the explicit preview renderer (for example `ReportExecutor.render_sql_report_preview(...)`) and pass a started Patty/MenuManager agent when agentic QA is expected; `agent=None` correctly produces an unavailable review and is not a real Patty check. If the scheduled report row lacks usable creator/user context, hydrate the agent from an internal Pathway user scoped to the business and load all business restaurants.

Preview proof-checks should be legible and structured: status/coverage metrics, a colored findings block with bullet reasons, detail tables for specific checks, and a separately formatted Patty review block. Do not dump markdown-ish `**Status:** ... **Summary:** ...` text into one paragraph; email clients collapse raw newlines and make the result unreadable.

Agentic Patty QA should do more than summarize the CSV. Prompt Patty to use read-only purchase tools when available and compare the latest report week against prior comparable weeks for purchase row count, unique invoice count, invoice-date/day coverage, location/bread-type coverage, late/backfilled invoices, credit notes, duplicate-looking invoices, vendor leakage, and large per-location/per-SKU jumps. Because these reports are usually ordered oldest → newest, pass Patty the latest rows (tail), not the first stale historical rows.

When Patty proposes reasons for warnings, require evidence discipline: only suggest a cause when the queried evidence makes it at least ~95% likely; otherwise say the reason is unknown and name the exact data/check needed. Separate observed facts from interpretations (`evidence shows...` vs `likely because...`). Add deterministic continuity checks when relevant, e.g. the current report’s `Previous Week` should equal the prior report’s `Last Week` (`latest_week - 7 days`) so missing or duplicated weekly reports are caught before customer send.

For internal SQL report previews, do not confuse the normal customer send path with `ReportExecutor.render_sql_report_preview()`. The preview path should include deterministic proof-checks and, when requested, a started `MenuManagerAgent` passed as `agent=...`; otherwise Patty QA is correctly unavailable. Patty review must investigate source data (invoice counts, purchase row counts, invoice-date/day coverage, vendor leakage, big location/type jumps) rather than merely summarize the CSV. For Ggiata bread report specifics, including Bread Artisan-only filtering, previous-report handoff checks, latest-row prompt sampling, and email formatting of Patty's markdown-ish output, see `references/ggiata-internal-preview-qa.md`.

### Internal preview + Patty QA pitfalls

For internal report previews, do not use the normal customer send path (`_execute_sql_report`) and call it verified. Internal preview changes live behind `ReportExecutor.render_sql_report_preview(...)`, which enables proof-check and optional agentic review. To test the internal preview, render that preview path, then send the resulting HTML/plain/CSV with `EmailService.send_html_email_with_attachments` to internal recipients only.

If the preview shows "No Patty agent was provided," that is not a model failure. `render_sql_report_preview(...)` defaults `agent=None`; create and start a `MenuManagerAgent`, pass it as `agent=agent`, and stop it afterward:

```python
agent = MenuManagerAgent(
    phone_number=phone_number,
    auth_user_id=internal_user_id,
    business_id=business_id,
    restaurants=restaurants,
)
await agent.start()
try:
    html, plain, csv_text = await executor.render_sql_report_preview(
        script_name="ggiata_bread_weekly",
        report_name="Ggiata Weekly Bread Purchases — INTERNAL PREVIEW",
        agent=agent,
        include_proof_check=True,
        include_agentic_review=True,
        report_timezone="America/Los_Angeles",
    )
finally:
    await agent.stop()
```

Make Patty's agentic preview review do real send-safety work, not a shallow summary. The prompt should require read-only investigation of underlying purchases when tools are available: compare latest week vs prior weeks for purchase row count, unique invoice count, invoice-date/day coverage, location coverage, bread-type coverage, vendor leakage, late/backfilled invoices, duplicate-looking invoices, credit notes, and large per-location/per-type jumps. Ask Patty to explain whether jumps are operationally plausible (for example a newly opened location ramping up) or likely data bugs.

For report CSVs ordered oldest → newest, do not feed the first N rows to Patty. Use the latest/tail rows in prompt context, otherwise Patty reviews stale historical rows and misses the current-week anomaly. Also include the deterministic proof-check findings text in the agent prompt, not just the status metrics card, so Patty can investigate the actual warnings.

Local env note for connected Patty QA: many menu-manager-sdk services expect `SUPABASE_KEY`; if the environment only has `SUPABASE_SERVICE_ROLE_KEY`, export `SUPABASE_KEY=$SUPABASE_SERVICE_ROLE_KEY` for the preview process so MCP services can query source data.

Internal previews are not the same as customer sends. For Ggiata bread internal preview/proof-check work, use `ReportExecutor.render_sql_report_preview(...)`, not `scripts/send_ggiata_test.py` / `_execute_sql_report(...)`. Pass a real `MenuManagerAgent` if Patty QA should run; otherwise the preview correctly renders agent review unavailable. When building the agent locally, bridge `SUPABASE_SERVICE_ROLE_KEY` to `SUPABASE_KEY` if needed, and hydrate context from a known internal user/business if the scheduled report row cannot supply `user_restaurants`/`restaurant_ids`. See `references/ggiata-internal-preview-proofcheck.md`.

## exe.dev private wall + machine auth (keep VM private, still let Vercel in)

exe.dev puts TWO independent gates in front of a private VM, and confusing them wastes hours:

- Door 1 = exe.dev's HTTPS auth proxy ("private" mode). Built for BROWSERS — it bounces unauthenticated requests to `/__exe.dev/login` (you'll see `GET / -> 307` and `POST -> 401 invalid or missing authentication` with header `www-authenticate: Bearer, Basic`). A raw server-to-server POST with only your app's JWT gets 401'd HERE, before the container is ever reached.
- Door 2 = your app's own auth (`PATTY_INTERNAL_JWT_SECRET`), enforced inside the container.

Telegram works while `/patty` fails because Telegram is OUTBOUND (container dials Telegram, never touches Door 1). `/patty` is INBOUND (Vercel dials in, hits Door 1). So "works on Telegram, fails on web" for a private VM is almost always Door 1.

You do NOT have to go public to get a server through Door 1. exe.dev supports a **VM-scoped bearer token** that its proxy honors for machine callers:

- Mint it from the lobby: `ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=<label> --json` (capture the `token` field; namespace must read `v0@<vm>.exe.xyz`). A token minted for the WRONG vm (e.g. the shared `hermes-patty` instead of `hermes-patty-erose`) is rejected by the target wall — this was the real bug in the E+ROSE session.
- The routing branch sends it as header `X-Exedev-Authorization: Bearer <token>` via `my-app/src/utils/exedev-auth.js` (`addExeDevAuthorizationHeader`). Note `if (!token) return headers` — a blank/missing token SILENTLY omits the header, so the wall 401s. Empty env = same symptom as no token.
- MULTI-BUSINESS: exe.dev VM tokens are SCOPED TO ONE VM (namespace `v0@<vm>.exe.xyz`), so a single shared `EXEDEV_VM_TOKEN` can NEVER serve more than one direct-Hermes business — each business is a different VM and needs its own token. Use a per-business JSON map `EXEDEV_VM_TOKENS='{"<business-id>":"exe1...<vm-scoped-token>"}'`; `addExeDevAuthorizationHeader(headers, businessId)` resolves the map by `businessId`, falling back to the single `EXEDEV_VM_TOKEN` for backward compat. This mirrors the per-business shape of `PATTY_HERMES_DIRECT_URLS` and `PATTY_HERMES_DIRECT_KEYS` — keep all three keyed by `business_id` so adding the Nth business is just three map entries. Both chat-route call sites must pass `pattyUserContext.selectedBusinessId`.
- Set `EXEDEV_VM_TOKEN` where the running app actually reads env:
  - Deployed Vercel PREVIEW → Vercel dashboard env (Preview scope). `.env.local` on your laptop does NOTHING for a deployed preview.
  - Local `next dev` → the `.env.local` of the SPECIFIC worktree whose dev server is running. Pathway has many worktrees; put it in the one whose `next dev` process is live (`ps aux | grep 'next dev'`), not a sibling checkout.
  - `share add-link` produces a BROWSER session link (`?share=...` sets a cookie after redirect); it does NOT authenticate a raw machine POST. Don't use it as the API credential.

Verify the token at the wall directly (read-only): `curl -sS -o /dev/null -w '%{http_code}' -H "X-Exedev-Authorization: Bearer $TOK" https://<vm>.exe.xyz/`. `401` = wall still rejecting (wrong/blank/mis-scoped token); `307` = wall would redirect a browser but you're unauthenticated; anything else (200/501/503) = token PASSED Door 1 and you're hitting the backend. A `503` after the token works flips the problem to the proxy-port / upstream layer, not auth.

Decisive proxy-port mismatch signal (Door-1-passed but still 503): hit a known-good path BOTH ways. `GET /health` on the box locally (`ssh <vm>.exe.xyz 'curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8080/health'`) vs through the authed proxy (`curl -H "X-Exedev-Authorization: Bearer $TOK" https://<vm>.exe.xyz/health`). If local = `200` but proxy = `503`, the exe.dev proxy is forwarding to a DEAD port — fix with `ssh exe.dev share port <vm> <live-port>`. Trust this empirical 200-local-vs-503-proxy signal over any config field: `share show --json` `port` can disagree with the dashboard UI, and the user may insist the port is fine; the curl evidence settles it. Confirm the real listening port with `docker ps --format '{{.Ports}}'` (e.g. `127.0.0.1:8080->8080/tcp`) — that, not the share field, is ground truth for where the container actually answers.

### Fixing the port WITHOUT touching exe.dev (move the container, not the proxy)

If the user refuses to change the exe.dev proxy port (legit — other things may be wired to that host:port), fix the mismatch from the OTHER side: re-bind the container to the port the proxy already targets. The compose maps `"127.0.0.1:${PATTY_HOST_PORT:-8080}:8080"`, so recreate with `PATTY_HOST_PORT` set to the proxy's port:

```
cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev
PATTY_DEPLOYMENT=<business> PATTY_HOST_PORT=<proxy-port> docker compose -p <business> up -d --force-recreate
```

CRITICAL pitfalls:
- ALWAYS pass `-p <business>` (the compose project name, e.g. `-p erose`). Omitting it makes compose derive the project from the directory (`exe-dev`) and spin up a SECOND container (`exe-dev-hermes-patty-1`) ALONGSIDE the existing `<business>-hermes-patty-1`. Two containers then BOTH poll Telegram with the same bot token (getUpdates 409 conflicts) — that violates "don't touch Telegram." Confirm exactly one container after: `docker ps --format '{{.Names}} {{.Ports}}'`. If a stray exists, `docker rm -f exe-dev-hermes-patty-1` then re-up with `-p <business>`.
- `PATTY_HOST_PORT` is a DOCKER-COMPOSE var on the VM. Setting it in pathway-web's `.env.local` does NOTHING — the web app never reads it. Users will try this and report "still failed"; redirect them to the VM redeploy.
- This recreate only re-binds the host port; it does NOT rebuild the image and does NOT touch the container's internal port (`PORT: "8080"` / env `PORT=8080` stay as-is) or the outbound Telegram connection. Verify `curl http://127.0.0.1:<proxy-port>/health -> 200` locally, then the authed proxy `GET /health -> 200`.
- DURABILITY: ad-hoc `PATTY_HOST_PORT=<n>` does not survive `deploy-business.sh`, which hardcodes `export PATTY_HOST_PORT="${PATTY_HOST_PORT:-8080}"` (~line 116). To make it permanent, edit that default. `deploy-business.sh` lives in the patty deploy repo (separate from pathway-web), not the web routing branch.

Next.js env is read at STARTUP. If you add the token to `.env.local` while `next dev` is already running, the live process never loaded it — restart the dev server. Compare the dev-server start time (`ps -o lstart= -p <pid>`) to the env file mtime; if the server is older, that alone explains "STILL FAILED" after the token looks correct.

See `references/exe-dev-private-wall-vm-token-auth.md` for the full E+ROSE debugging transcript and the empirical probe sequence.

### CRITICAL: a per-business VM may run RAW Hermes gateway, NOT the patty-agent-service wrapper

After token + proxy-port are correct and the authed proxy reaches the container, you can STILL fail with `501 Unsupported method` on `POST /api/chat/stream`. This is NOT another port bug — it usually means the deployed image is the raw Hermes gateway (Telegram + cron + a tiny GET-only health server), with NO `/api/chat/stream` adapter anywhere. The E+ROSE box (`hermes-patty-erose`) was exactly this: `python -m hermes_patty.start` runs `start_health_server(config.port)` (an `http.server` GET-only handler on 8080 → 501 on any POST), plus `hermes gateway run` (Telegram) and `hermes_patty.mcp_server`. The Hermes API server platform IS enabled but speaks OpenAI shapes (`POST /v1/chat/completions`, `/v1/responses`, `/api/sessions/{id}/chat/stream`) on `HERMES_API_SERVER_PORT` (e.g. 8765), bound to `127.0.0.1` and NOT published to the host. pathway-web's `coerceToStreamUrl` always builds `<url>/api/chat/stream` with body `{phone_number, message}` → NDJSON — a path/protocol the raw Hermes build does not serve.

Decisive probes (run INSIDE the container with `docker exec <cid> sh -c '...'`):
- `ps aux` shows `hermes_patty.start` + `hermes gateway run` + `mcp_server` but NO web/uvicorn chat app.
- `grep -rln 'chat/stream|@app.post|@router.post|FastAPI(|APIRouter(' /app` returns NOTHING → no custom Patty web adapter exists.
- `health.py` is `BaseHTTPRequestHandler` with only `do_GET` for `/`,`/health`,`/ready` → that's the 501-on-POST server.
- `GET :<api_port>/v1/models -> 401` (endpoint EXISTS, wants `API_SERVER_KEY`) vs `404` everywhere on the health port → confirms the real chat API is the OpenAI-style api_server, on a different port, behind its own key.
- `docker port <cid>` shows e.g. `8080/tcp -> 127.0.0.1:8000` → the proxy reaches the HEALTH server, and the api_server (8765) isn't published to the host at all.

What this means: making `/patty` → this VM work is a BUILD task, not config. There is no flag that makes the existing api_server answer `/api/chat/stream`. Two honest paths (pick WITH the user — do not silently start changing bindings on a team VM):
1. Adapt the web route to Hermes-native: when the target is a Hermes VM, POST `/v1/chat/completions` with `{model, messages}`, parse OpenAI/SSE, send `API_SERVER_KEY`; AND publish the api_server on the proxied host port bound to `0.0.0.0`.
2. Add a custom `/api/chat/stream` adapter (aiohttp) into `hermes_patty` speaking the `{phone_number, message}` → NDJSON contract; web route unchanged.

The skill's older "run patty-agent-service wrapper on the VM" guidance assumes the wrapper IS deployed. Verify which is actually running before promising `/patty` will work — wrapper (`/api/chat/stream` native) vs raw Hermes gateway (`/v1/...` only, gateway-only) are different worlds, and Telegram working tells you NOTHING about which one it is. Render is NOT required as a fallback if the user insists on exe.dev; both paths above keep it on the VM.

#### PROVEN solution: Path 1 (native Hermes api_server) — the exe.dev-recommended way

This was executed end-to-end for E+ROSE and is the recommended path: expose Hermes's built-in `api_server` platform (standard OpenAI server, already shipped/tested) and adapt the web route to speak it. Steps (all reversible — back up env + compose first):

VM side (edit the per-business env file `/srv/patty/env/<business>.env`, the source of truth; do NOT rely on compose `environment:` overrides which use stale `HERMES_API_SERVER_*` names):
1. Enable + bind the api_server. The gateway reads the UN-prefixed names (`gateway/config.py`): `API_SERVER_ENABLED=true`, `API_SERVER_HOST=0.0.0.0`, `API_SERVER_PORT=8765`, `API_SERVER_KEY=<strong-random>`. SAFETY GUARD: `api_server.py` refuses to bind a network-accessible host (`0.0.0.0`) UNLESS `API_SERVER_KEY` is set (`if is_network_accessible(self._host) and self._api_key`) — so the key is mandatory, not optional. These are the canonical, DOCUMENTED vars — official table at https://hermes-agent.nousresearch.com/docs/user-guide/features/api-server : `API_SERVER_ENABLED` default `false` (Enable the API server), `API_SERVER_PORT` default `8642` (HTTP port), `API_SERVER_HOST` default `127.0.0.1` (localhost only by default — we override to `0.0.0.0` for the container+proxy), `API_SERVER_KEY` `(required)` Bearer token, `API_SERVER_CORS_ORIGINS` for browser callers. The docs confirm the protocol: `POST /v1/chat/completions`, model `hermes-agent`, `Authorization: Bearer ***, `X-Hermes-Session-Id`/`X-Hermes-Session-Key` headers — exactly what the route adapter uses. So nothing here is bespoke; it's the shipped OpenAI-compatible API server, the exe.dev-recommended way (run a normal HTTP server, token-gate via the exe.dev VM token).
2. Publish the api_server port to the proxied HOST port in `docker-compose.yml` ports: keep health (`127.0.0.1:8080:8080`) and ADD `127.0.0.1:<proxy-port>:8765` (e.g. `127.0.0.1:8000:8765`). Remove the stale `HERMES_API_SERVER_HOST/PORT` compose `environment:` lines so the env file wins.
3. Recreate with the project name: `PATTY_DEPLOYMENT=<business> docker compose -p <business> up -d --force-recreate` (the `-p <business>` rule from above still applies — avoid a stray second container fighting Telegram).
4. Verify in-container/host: `GET host:<proxy-port>/v1/models` with `Authorization: Bearer *** → 200 (401 without key proves auth works); a real `POST /v1/chat/completions {model:"hermes-agent",stream:true,messages:[...]}` streams `text/event-stream` chunks and the agent replies. Telegram stays alive (verify with `getMe` against the bot token: `curl https://api.telegram.org/bot$TG/getMe` → `ok:true`).

DURABILITY WARNING (this regressed mid-session): the entire VM-side setup — the `API_SERVER_*` lines in `/srv/patty/env/<business>.env` AND the compose port-publish — is HAND-APPLIED and does NOT survive `deploy-business.sh`. That script re-clones the deploy checkout from git and regenerates the env from Doppler, overwriting your manual edits; a redeploy in the background silently reverted everything and produced a fresh `503` that LOOKED like a code regression but was the VM losing its api_server config. If a previously-working `/patty` starts 503ing again, FIRST check the VM is still configured: `docker ps --format '{{.Ports}}'` should show `127.0.0.1:<proxy-port>->8765/tcp` (not just `8080->8080`), and `grep -c API_SERVER_ENABLED /srv/patty/env/<business>.env` should be `1`. If gone, re-apply env+compose and `docker compose -p <business> up -d --force-recreate`. The permanent fix is a PR to the patty deploy repo (github.com/pathway-intelligence/patty) baking `API_SERVER_*` into `deploy-business.sh`'s env generation and the committed `docker-compose.yml` — until that lands, every E+ROSE redeploy breaks `/patty`. Keep backups: `cp <file> <file>.bak.$(date +%s)` before editing.

PERSISTENCE FIX (the concrete patty-repo change, done this session):
- `deploy-business.sh` builds `<business>.env` by `copy_env_keys` from Doppler against fixed key lists (`shared_env` VM-wide, `business_env` per-business required, `optional_business_env` per-business optional). Add the four UN-prefixed `API_SERVER_ENABLED`/`API_SERVER_HOST`/`API_SERVER_KEY`/`API_SERVER_PORT` to **`optional_business_env`** (NOT required `business_env` — optional means Telegram-only businesses that lack them in Doppler still pass the completeness check and keep api_server disabled). Also `export PATTY_API_HOST_PORT="${PATTY_API_HOST_PORT:-8000}"` next to the existing `PATTY_HOST_PORT` export.
- `docker-compose.yml`: REMOVE the stale `HERMES_API_SERVER_HOST: 127.0.0.1` / `HERMES_API_SERVER_PORT: "8765"` env lines (they force localhost and shadow the env-file values the gateway actually reads), and ADD a second ports publish `- "127.0.0.1:${PATTY_API_HOST_PORT:-8765}:8765"` alongside the `:8080` health publish. Publishing 8765 unconditionally is SAFE for Telegram-only businesses: when `API_SERVER_ENABLED` is unset nothing binds inside the container, so the host port simply isn't answered. No compose profile/gating needed.
- DOPPLER is the source of truth for the VALUES. The code change makes deploy READ them; you must SET them in Doppler or the next deploy regenerates the env WITHOUT them. Add the four to the business's PER-BUSINESS (branch) Doppler config, NOT the root `prd` config: `API_SERVER_KEY` is a per-VM secret (each business's VM has its own key) so it MUST be branch-level, and enabling per-business means you opt businesses INTO `/patty` explicitly instead of accidentally exposing an HTTP agent endpoint on every Telegram-only business (which a root `API_SERVER_ENABLED=true` would do). Doppler "branch configs" (e.g. `prd_erose`) are per-business overrides inheriting from a root (`prd`) — they are NOT tied to git branches. Identify the right one: the VM's per-business Doppler service token (`/srv/patty/doppler-tokens/<business>.token`, prefix `dp.st.pr...`) is scoped to exactly one project+config; look that token up in the Doppler dashboard to find which config to edit. The `API_SERVER_KEY` value MUST match what pathway-web sends (`PATTY_HERMES_DIRECT_KEYS`/`PATTY_HERMES_API_KEY`) — reuse the existing key, don't regenerate, or you'll 401.

Web side (the routing branch `feat/patty-hermes-web-routing-config`, in `my-app/src/app/api/patty/chat/route.js`):
- DO NOT overload `PATTY_HERMES_SERVICE_URLS` for direct-Hermes VMs. That env var has an ESTABLISHED contract: it maps to Render `patty-agent-service` WRAPPERS that speak `/api/chat/stream` with the Patty JWT and need NO Hermes key (`patty-agent-service/docs/DEPLOYMENT.md` literally says "No Hermes API key is needed by Vercel"). Repurposing it to point at a raw Hermes api_server (which speaks `/v1/chat/completions` and needs a key) breaks the existing vitest test (`tests/api/patty-chat.test.js` asserts mapped URLs hit `/api/chat/stream`) AND contradicts the PR's own docs. Patrick's review blocked exactly this. Instead, add a SEPARATE, explicit env var `PATTY_HERMES_DIRECT_URLS` (JSON `business_id -> https://<vm>.exe.xyz`) for direct-Hermes targets. Resolution precedence: `PATTY_HERMES_DIRECT_URLS` (direct `/v1`) > `PATTY_HERMES_SERVICE_URLS` (Render wrapper `/api/chat/stream`) > the legacy fallback chain. Key from `PATTY_HERMES_DIRECT_KEYS` (per-business map) falling back to `PATTY_HERMES_API_KEY`. When you do this, the live `.env.local`/Vercel entry for the exe.dev business must MOVE from `PATTY_HERMES_SERVICE_URLS` to `PATTY_HERMES_DIRECT_URLS` — leaving it under the old var routes it to `/api/chat/stream` and fails.
- Mark direct-target (`PATTY_HERMES_DIRECT_URLS`) entries as `kind:'hermes'` and build `<origin>/v1/chat/completions` (NOT `/api/chat/stream`).
- Body: `{model:"hermes-agent", stream:true, messages:[...]}`. The model name MUST be `hermes-agent` (confirm via the VM's `GET /v1/models`) — a wrong model name (e.g. a coding-agent name that leaks from subagent context) silently fails. Map `page_context` to a leading `system` message; pass `sessionId` as header `X-Hermes-Session-Id`.
- Auth: `Authorization: Bearer *** (NOT the Patty JWT — the api_server doesn't use it) PLUS `X-Exedev-Authorization: Bearer <EXEDE...EN>` for the wall. Read the key from a new env `PATTY_HERMES_API_KEY` (or per-business map `PATTY_HERMES_API_KEYS`); never hardcode.
- Translate SSE→NDJSON for the UI hook (`use-patty-chat.js`): emit `{"type":"token","text":delta}` per chunk; the hook APPENDS `assistant`/`message` text on top of accumulated tokens, so do NOT also emit a final full-text `assistant` event after streaming tokens (it duplicates) — only emit `assistant` as the non-streaming fallback when zero token deltas occurred.
- Keep the legacy `/api/chat/stream` passthrough unchanged for non-hermes targets. File uploads on hermes targets are unsupported (text-only) for now — and do NOT silently drop them: reject ANY request with files (text+file OR file-only, not just file-only) on a direct-Hermes target with a clear NDJSON `{"type":"error","error":"File uploads are not supported for this business yet."}` and do not call upstream. Guarding only `hasFiles && !hasMessage` leaks the attachment on text+file messages (the legacy path forwards files via multipart; the OpenAI body does not).
- PR-REVIEW DISCIPLINE for any routing change: RUN THE EXISTING TEST SUITE before declaring done (`cd my-app && npx vitest run tests/api/patty-chat.test.js`). The suite has ~6 tests asserting `PATTY_HERMES_SERVICE_URLS -> /api/chat/stream`; a sloppy change silently breaks them. Add tests for the new direct path (endpoint is `/v1/chat/completions`, Authorization carries the api key not the Patty JWT, missing key -> 500, text+file -> error event + upstream NOT called). When a review fires multiple items, triage: apply the real security ones (error-body leakage -> gate `details` behind `NODE_ENV!=='production'`; SSRF -> validate operator URLs with an `isSafeUpstreamUrl` that rejects loopback/`0.0.0.0`/`169.254.169.254`/RFC1918/link-local/bad-ports but PASSES public `*.exe.xyz`), and explicitly DEFER cosmetic/out-of-scope ones (pre-existing multipart boundary length; rate-limiting is an edge/middleware concern) with a reasoned PR comment rather than blindly applying all four.

Prove it E2E through the REAL public proxy with BOTH headers before declaring done: `POST https://<vm>.exe.xyz/v1/chat/completions` with `X-Exedev-Authorization` + `Authorization: Bearer *** and reconstruct the SSE deltas — the agent should return your exact requested phrase. See `references/exe-dev-raw-gateway-vs-wrapper.md`.

## Debugging discipline for "/patty fails" (style the user enforced)

This user wants you to MEASURE, not theorize, and to correct yourself fast when evidence contradicts a hypothesis:
- Match log timestamps to the failing message BEFORE blaming any error. A loud old error (stale `execute_sql` `%`-placeholder) minutes before your "hi" is a red herring; if YOUR message produced zero log lines, the request never arrived and the break is upstream.
- Don't propose infra surgery (port changes, redeploys, set-public) until you've proven which gate is failing. The user pushed back hard on touching exe.dev and Telegram — when a constraint like "don't touch X FOR SURE" is stated, honor it and find the path that leaves X untouched (VM token, not set-public).
- When the user says "explain" or "simplify," drop the kitchen theatrics and give the 3-line root cause, then the fix. They escalate ("STILL FAILED", "explain") when you're being verbose or chasing the wrong layer.
- Be willing to say "I was wrong" when a probe disproves you (e.g. "no token-only path exists" was wrong — the VM token IS that path). The user surfaced `EXEDEV_VM_TOKEN` themselves; trust user-supplied env-var names as strong leads and go read the code that consumes them.

- Restaurant/business source data: Supabase.
- Web chat transcript: Supabase `chat_conversations` for web requests.
- Hermes profile/session/native memory: Render persistent disk under `HERMES_HOME` unless bridged.
- User workspace/generated files: Supabase Storage bucket `patty-workspaces`, path like `businesses/<business>/users/<user>/workspace/reports/<file>.pdf`.
- Business `/reports` archive files: Supabase Storage bucket `patty-workspaces` unless `PATTY_WORKSPACE_BUCKET` overrides it, path `businesses/<business>/business/reports/<file>`.
- For Patty access to business report archive storage, make/use Patty MCP tools rather than a skill: one upload tool and one fetch/link tool scoped to `state.business_id`. Do not accept `business_id` as a tool argument.
- Uploaded files in the current Hermes wrapper may only be parsed as metadata unless upload persistence is explicitly implemented.
- See `references/patty-business-report-storage-tools.md` for the `/reports` endpoint/storage contract, tool shape, and cross-business access regression pattern.

- Uploaded files in the current Hermes wrapper may only be parsed as metadata unless upload persistence is explicitly implemented.

- Uploaded files in the current Hermes wrapper may only be parsed as metadata unless upload persistence is explicitly implemented.

## Browser automation over invoice/email attachments

When debugging Patty/Hermes browser tasks that need to click a vendor email button (for example Terrasoul "View your order"), do not start by treating the invoice bucket object as a real PDF. First trace the pipeline job to its original artifact:

1. Look up `jobs.id` and inspect `jobs.manifest_path`.
2. If the manifest path is under `email-attachments/.../body.html`, fetch that object from Supabase Storage bucket `artifacts` and extract anchors from the HTML.
3. Use the vendor href directly in Browserbase/Hermes browser automation, or make the app/server expose the resolved href. Do not rely on a `.pdf`-named invoice object preserving clickable links.
4. Check whether the Vercel route being handed to Browserbase is authenticated. A fresh Browserbase cloud session will not inherit the user's Pathway login cookies; a 401 on `/api/pipeline-review/jobs/:id/attachment-url` is an app-auth problem, not a vendor stealth problem.
5. Only investigate stealth/proxies after proving Browserbase can access the right artifact/link and after observing a real vendor-side bot block/CAPTCHA/login gate.

Pitfall: Some invoice bucket objects have `.pdf` filenames and `application/pdf` metadata but contain text/html-ish email bodies, JPEG bytes, or link-stripped text. `file`, `pdfinfo`, `pdftotext`, and raw HTML link extraction answer different questions; use all of them before concluding Browserbase cannot click the vendor button. See `references/invoice-email-clickthrough-debugging.md` for the exact Terrasoul/Vercel/Supabase investigation pattern.

## Hermes team-agent wrapper cloning

When cloning a Pathway Hermes runtime wrapper such as `hermes-patricia/` into a sibling agent (`hermes-patrick/`, etc.), treat it as a thin Hermes Gateway product wrapper: rename service/package/env identifiers, update the SOUL/persona deliberately, provision separate VM/Doppler/Honcho/Slack identity, and verify config generation plus deploy-script syntax before reporting done. See `references/hermes-team-agent-wrapper-cloning.md` for the concrete checklist.

### Patrick Slack slash-command manifest refresh

When Patrick's Slack `/` autocomplete is missing Hermes commands, do not assume the gateway is broken. Hermes may already handle the commands; Slack only exposes commands present in the installed Slack app manifest. Generate Patrick's current Hermes manifest from the VM/container, then MERGE the generated `features.slash_commands` and required scopes/events into the existing Slack app manifest. Do not blindly replace the whole app manifest: preserve app-specific scopes/settings such as `chat:write.public`, `mpim:*`, `message.mpim`, `reactions:write`, user scopes, custom display metadata, and `is_mcp_enabled`. If adding `assistant:write`, include `features.assistant_view` as well. If direct Slack app-manifest URLs 404, use `https://api.slack.com/apps` → Patrick → Features → App Manifest → Edit. In Slack threads, native slash commands still do not work; use Hermes' `!` prefix (`!skill`, `!stop`, `!queue`, etc.). See `references/patrick-slack-manifest-refresh.md` for the exact merge checklist and example `assistant_view` block.

### Patrick OpenRouter token-budget triage

When Patrick throws OpenRouter HTTP 402s after model/provider moves into Doppler, distinguish output reservation failures from prompt-budget failures. `This request requires more credits, or fewer max_tokens` means cap `PATRICK_MAX_TOKENS` and redeploy; `Prompt tokens limit exceeded` means the input prompt/session/tool context is too large, so start a fresh session (`/new`), trim Patrick context/toolsets/skill bloat, switch to a cheaper model such as `qwen/qwen3.7-plus`, or raise the OpenRouter key limit. Doppler changes do not affect the live wrapper until redeploy. See `references/patrick-openrouter-token-budget.md` for the exact error shapes, Doppler knobs, and GitHub Actions redeploy commands.

### Patrick Slack slash command refresh

When Patrick's Slack app cannot use native Hermes commands (`/btw`, `/stop`, `/new`, `/model`, `/help`, etc.), first refresh the generated Slack manifest rather than debugging message handling. Generate it inside the running Patrick container with `/opt/hermes/.venv/bin/hermes slack manifest --write --name Patrick`, verify `features.slash_commands` contains the expected commands, then paste the manifest into Slack App Manifest and reinstall if prompted. Legacy `/hermes <subcommand>` remains a fallback for stale manifests. Slack blocks native slash commands in thread replies, so use the Hermes `!` command prefix there (`!queue`, `!stop`, `!model ...`). If current Slack tokens return `missing_scope` for manifest APIs, hand the generated manifest to an app admin; do not block on programmatic update. See `references/patrick-slack-slash-command-refresh.md` for the exact VM probes and copy commands.

### Patrick OpenRouter max-token / credit-limit failures

When Patrick returns OpenRouter 402 errors saying the request needs more credits or fewer `max_tokens`, treat it as an OUTPUT-token cap problem first, not a context-window problem. Patrick may need an explicit generated Hermes config value `model.max_tokens: 10000`, sourced from `PATRICK_MAX_TOKENS` (fallback `HERMES_MAX_TOKENS`). Doppler changes alone need a manual GitHub Actions deploy. See `references/patrick-openrouter-token-cap.md`.

### Patrick OpenRouter token-budget troubleshooting

When Patrick fails with OpenRouter 402s (`requires more credits, or fewer max_tokens`, `requested up to ... tokens`, or `Prompt tokens limit exceeded`), treat it as a token-budget/model-cost issue before chasing auth. `model.max_tokens` is the output reservation, not the context window. For Patrick, wire `PATRICK_MAX_TOKENS` / `HERMES_MAX_TOKENS` into generated `config.yaml` as `model.max_tokens`, start around `4000` if the key can only afford ~4–7k, and switch expensive models to the Patty-style `qwen/qwen3.7-plus` if prompt-token 402s persist. Doppler changes require a Patrick redeploy/restart; trigger `.github/workflows/deploy-hermes-patrick.yml` manually when only Doppler changed. See `references/patrick-openrouter-token-budget.md` for the exact troubleshooting pattern.

### Patrick OpenRouter token-budget checks

When Patrick hits OpenRouter HTTP 402s, distinguish output-cap failures (`requested up to N tokens, can only afford M`) from prompt-size failures (`Prompt tokens limit exceeded`). Lower `PATRICK_MAX_TOKENS` only fixes the first. For prompt-size failures, trim Patrick toolsets/context/session bloat, switch to a cheaper model such as `qwen/qwen3.7-plus`, raise the key limit, and start a fresh Patrick session. Beware Doppler/secret-redaction mistakes that literally write `***` as a secret value; verify numeric secrets by byte shape and check the live container's generated `config.yaml`. Full probe recipe: `references/patrick-openrouter-token-budget.md`.

### Patrick / team-agent Supabase access checks

When asked how Patrick or a sibling Hermes team agent accesses Supabase, do not infer from repo env examples. Verify the live wrapper shape:

1. Inspect the deployment env source for set/not-set keys only, never print secrets. For Patrick this is typically `/srv/patrick/env/patrick.env` on `hermes-patrick.exe.xyz`, populated from Doppler by `deploy/exe-dev/deploy-patrick.sh`.
2. Inspect `docker-compose.yml`: `env_file` may inject `SUPABASE_URL`, `SUPABASE_DB_URL`, `PATTY_DATABASE_URL`, and `SUPABASE_SERVICE_ROLE_KEY` into the container even when the Hermes agent cannot directly use them through tools.
3. Inspect generated Hermes `config.yaml` inside the running container. The decisive gate for terminal tool access is `terminal.env_passthrough`; if `SUPABASE_*` / `PATTY_DATABASE_URL` are absent, normal Hermes terminal subprocesses should not receive those secrets.
4. Check MCP/tool exposure separately. Patrick's wrapper intentionally has no custom Supabase MCP/tool adapter unless code has changed; README currently states no custom Linear/Gmail/Supabase/AgentMail adapters. Container-level env is not the same as an agent-facing Supabase tool.
5. Check whether the mounted env directory is readable by the container's Hermes user. If it is not readable, do not claim Patrick can simply read the env file from file tools.

Report the distinction crisply: "container has Supabase env" vs "Hermes terminal/tools can access Supabase" vs "wrapper process code can access env directly." This prevents the bloody security analysis from becoming mush.

## exe.dev VM setup pitfalls

When running Patty/Hermes on an exe.dev VM for `pathway-web` Smart Mode:

- Do not make a GitHub SSH key per VM just to clone private repos. Prefer streaming the branch contents from the local repo:
  `git archive origin/feat/patty-hermes-web-routing-config patty-agent-service | ssh hermes-patty.exe.xyz 'mkdir -p ~/pathway-web && tar -x -C ~/pathway-web'`
  Or use `ssh -A <vm>.exe.xyz` for temporary agent forwarding.
- Fresh exe.dev VMs may not have Node/npm. Install Node 22 with NodeSource (`curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt-get install -y nodejs`) or use the no-sudo Node tarball fallback before running `npm ci`.
- `patty-agent-service/src/start-hermes.mjs` reads `process.env` directly; it does not auto-load `.env`/`.env.local`. Before `npm start`, export env in the same shell:
  `set -a && source .env.local && set +a && npm start`
  Missing `PATTY_INTERNAL_JWT_SECRET` usually means the env file was not sourced, not that the variable is absent from disk.
- The public exe.dev port should expose the Patty wrapper on `PORT=8080`, while Hermes API stays local (typically `HERMES_API_SERVER_PORT=8765`). If `GET /health` works but `POST /api/chat/stream` returns `501 Unsupported method`, the wrong/incomplete Python health wrapper is listening on 8080; stop it and run the Node `patty-agent-service` wrapper instead.
- Verify the VM share points at the actual wrapper port: `ssh exe.dev 'share show hermes-patty'` and, if needed, `ssh exe.dev 'share port hermes-patty 8080'`.

## References

- `references/exe-dev-smart-mode-vm.md` — run Patty/Hermes on an exe.dev VM, expose it through `https://<vm>.exe.xyz`, and wire `pathway-web` Smart Mode via `PATTY_AGENT_SERVICE_URL`.
- `references/exe-dev-web-wrapper-provisioning.md` — provision and debug exe.dev-hosted `patty-agent-service` for web Smart Mode, including Telegram coexistence, port/share mapping, env requirements, Hermes binary path, provider selection, and common 503/501/ENOENT/Daytona pitfalls.
- `references/erose-hermes-pilot.md` — concrete URLs, env, and debugging details from the E+Rose pilot.
- `references/patty-single-business-routing-triage.md` — debug "/patty works everywhere except ONE business" (E+ROSE case): per-business routing vs dead backend, `main` ignoring `PATTY_HERMES_SERVICE_URLS`, exe.dev VM hostname/word-order traps, and the separate `execute_sql` `%`-placeholder bug.
- `references/exe-dev-private-wall-vm-token-auth.md` — keep an exe.dev VM PRIVATE yet let Vercel `/patty` in via `EXEDEV_VM_TOKEN` / `X-Exedev-Authorization`: the two-gates model, minting a correctly-scoped VM token, where the token must live (Vercel preview vs the right worktree's `.env.local`), the next-dev-started-before-token trap, and the read-only wall probe (401 vs 307 vs 503).
- `references/exe-dev-raw-gateway-vs-wrapper.md` — when a per-business VM runs RAW Hermes gateway (Telegram + GET-only health server + OpenAI `/v1/...` api_server) instead of the `patty-agent-service` wrapper, so `POST /api/chat/stream` 501s even after token+port are correct: the four-layer debug, the in-container probe sequence, and the two build paths to make `/patty` work on the VM without Render.
- `references/patty-hermes-direct-routing-contract.md` — the CORRECTED, tested routing shape after Patrick's PR review: use a SEPARATE `PATTY_HERMES_DIRECT_URLS` env for raw-Hermes-VM targets (do not overload `PATTY_HERMES_SERVICE_URLS`), the two-contract comparison table, resolution precedence, SSE→NDJSON append gotcha, file-upload rejection, the live-proxy E2E proof recipe, and the must-run vitest gate.
- `references/exe-dev-multi-business-env-and-persistence.md` — scaling past ONE direct-Hermes business: the per-business `EXEDEV_VM_TOKENS` map (VM tokens are VM-scoped, a shared token can't work for >1 VM), the patty-repo persistence fix (`optional_business_env` + compose port-publish so `deploy-business.sh` stops wiping the api_server config), WHERE the values go in Doppler (per-business branch config, not root), and the redeploy-wiped-config regression reflex.
- `references/erose-hermes-pilot.md` — concrete URLs, env, and debugging details from the E+Rose pilot.
- `references/invoice-email-clickthrough-debugging.md` — how to trace Pathway pipeline-review jobs to raw email HTML artifacts and distinguish auth/artifact problems from Browserbase stealth problems.