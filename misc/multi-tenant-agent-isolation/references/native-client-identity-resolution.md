# Resolving tenant identity from a NATIVE CLIENT (no server-derived auth in reach)

Context that surfaces this: a **standalone mobile app** (Expo/React Native, e.g.
the Pathway "Patty chat" app) that authenticates with Supabase Google OAuth and
then must answer two questions on-device:

1. Is this user a **superadmin** (can switch businesses) or a regular user
   (locked to their own business)?
2. For a superadmin, **what is the list of businesses** to switch between?

In a web app these are answered server-side (Next.js `createAdminClient()` +
`getUserContext(email)`): role is a DB lookup (`users.role === 'superadmin'`),
business scope is `user_restaurants` rows, and the superadmin business list comes
from `GET /api/businesses` gated by `isSuperAdmin`. All of that runs under the
**service-role key**. A native client changes the constraints.

## The hard constraint: a mobile binary CANNOT hold the service-role key

`SUPABASE_SERVICE_ROLE_KEY` is god-mode (bypasses RLS — see SKILL.md trap #1).
Anything shipped in an app bundle is extractable. So the web app's whole
identity-resolution path (`createAdminClient` admin lookups) is OFF-LIMITS on
device. The role + business list must come from somewhere that is NOT the device's
own admin credentials.

## CHECK THE CODE FIRST — the plumbing may already exist (Pathway: it does)

Before picking an option below, READ the web app's middleware and auth utils.
"Don't link to the website" usually means "don't ship a webview/redirect port of
the site" — NOT "never call a single site API." Confirm what the user means
(Pathway user, 2026: "use any APIs you want, the app just shouldn't be a mobile
port/redirect"). Reusing a couple of Bearer-authed JSON endpoints is fine; it is
NOT coupling in the forbidden sense.

As-built in Pathway pathway-web (`my-app/src/middleware.js`, source-verified):
the middleware ALREADY has a Bearer-token branch for mobile clients. It reads
`Authorization: Bearer <supabase access_token>`, validates with
`supabase.auth.getUser(token)`, calls `getUserContext(user.email)`, injects the
`x-user-context` header the API routes expect, AND skips CSRF for these requests.
So a native client sending its Supabase user JWT can call existing endpoints
directly — NO new endpoint, NO RLS/RPC, NO service key on device:

- `GET /api/user/context` → `{ userId, email, role, isSuperAdmin, businessId,
  businessName, selectedBusinessId, selectedBusinessName }`. This is the launch
  bootstrap: who am I, am I superadmin, my single business. (Don't build `/api/me`
  — this already is it.)
- `GET /api/businesses` → superadmin's full switch list (already 403s
  non-superadmins). Populates the switcher.
- `POST /api/patty/chat` (Bearer-authed, mobile-ready via the same middleware
  branch) → pass the selected `business_id`; the web layer resolves the right
  per-business Hermes VM (PATTY_HERMES_DIRECT_URLS) and streams back, reusing the
  SSE→NDJSON translation already shipped. Preferred chat transport: keeps zero VM
  URLs/keys in the binary and reuses routing you already debugged. Talking the app
  DIRECTLY to each VM's `/v1/chat/completions` re-puts secrets in the binary and
  duplicates routing — avoid unless a hard standalone mandate forbids the hop.

Note the auth source of truth is the SAME as web: `users.role === 'superadmin'`,
DB lookup keyed by email via `getUserContext`. The native app inherits it for free
through the Bearer branch. Identity layer = DONE server-side, zero new code.

DON'T be the donkey who assumes "mobile Bearer → these routes will 401" or
"we need RLS/RPC" without reading the middleware. Both were false in Pathway —
the middleware Bearer branch and the reused endpoints made the whole identity +
chat bootstrap require no new server code.

## The three options (use ONLY when the endpoints above don't already exist)

When the web layer genuinely has no mobile-Bearer path and you must build from
scratch, here's the ranking — and why A wins for a TRULY standalone app:

- **A — Resolve in Postgres directly under the USER's JWT (recommended).**
  Add RLS policies / a `SECURITY DEFINER` RPC so the logged-in user's own token
  can read: their own `users.role`, their own `user_restaurants` rows, and — for
  superadmins only — all `restaurant_businesses`. Mobile calls Supabase directly
  with the user token. No service key on device, no website dependency, and the
  superadmin gets the business list BEFORE any VM is chosen. This is the only
  option that is genuinely a separate app. Cost: a little RLS/RPC work, which
  lives in the DB, not the website.
- **B — Resolve on the per-tenant VM.** Broken by chicken-and-egg: if each
  business = a separate VM (the exe.dev-per-business topology), a superadmin needs
  the business list to PICK a VM, but B only knows scope AFTER you've hit a VM.
  Fine for confirming scope once inside a business; useless for the switcher.
- **C — Reuse the web app's `/api/me` + `/api/businesses`.** Fastest, but it is
  exactly the "link to the website" coupling a separated-app mandate forbids.
  Reject when the requirement is a truly standalone app.

## The per-tenant-VM topology gotcha (why this lives in THIS skill)

This is the isolation skill's per-VM/per-process pattern seen from the client:
when "each business = separate VM" (one Hermes-loaded exe.dev VM per business,
listening for API calls), the client must resolve *which* tenant/VM applies
**before** it can route a request. Identity resolution therefore CANNOT depend on
the tenant VM — it must come from a shared identity plane (Supabase under the user
JWT). Keep the identity/authorization decision (who am I, what can I see) on the
shared plane; keep the data/agent execution on the per-business VM. Don't collapse
the two or you reintroduce the chicken-and-egg.

## What the WRONG architecture looks like in actual committed code

A native-client WIP that violates this lands as a recognizable signature. Seen
live in Pathway's `mobile-app` (the `feat/mobile-patty-chat` worktree) — a prior
agent had built the rejected design and it compiled fine, so tsc/lint won't flag
it. Recognize and rip out:

- `constants/api.ts` exporting a per-business VM URL map baked into the bundle
  via `EXPO_PUBLIC_PATTY_VM_URLS` / `EXPO_PUBLIC_PATTY_DEFAULT_VM_URL` plus a
  `getPattyVmUrlForBusiness()` helper. → VM URLs (and, worse, the path to needing
  VM keys) on device. This is per-VM-per-user wearing a mobile jacket.
- A `usePattyBusinessContext` hook that queries Supabase DIRECTLY from the client
  (`supabase.from('user_restaurants').select('...restaurant_businesses(...)')`) to
  resolve role/business. → client-side tenant resolution; also typically THROWS on
  multiple businesses ("one business per login"), which silently KILLS the
  superadmin switcher.
- A `pattyStream` that POSTs straight to the VM's `/v1/chat/completions`.

The fix (this session): delete all of the above; replace with
`API_BASE_URL`-only config, an `apiFetch` Bearer wrapper, a `usePattyContext`
that calls `GET /api/user/context` (+ `GET /api/businesses` for superadmins), and
a `pattyStream` that POSTs to `POST /api/patty/chat` with `selected_business_id`
and parses the website's NDJSON envelope. Net: the binary carries ONLY the user's
Supabase token; all VM auth (both the exe.dev proxy token AND the Hermes
api_server key) stays server-side in the website's Doppler/env. Verified clean
with `npx tsc --noEmit` + `eslint`, and a grep proving zero leftover refs to the
deleted direct-VM/direct-DB symbols.

### assistant-ui native chat seam (the integration point)

`@assistant-ui/react-native` exposes `useLocalRuntime(adapter)` +
`AssistantRuntimeProvider` + native `Thread`/`Composer`/`Message` primitives. The
isolation-safe seam is a custom `ChatModelAdapter` whose `async *run({ messages })`
calls the SERVER chat endpoint (not a VM) and yields accumulated text — so YOU
parse the NDJSON and the app never speaks the VM protocol or holds VM secrets.
Reset the thread + ephemeral `session_id` on business switch by re-keying the
runtime/provider on `selectedBusinessId` (`<AssistantRuntimeProvider key={selectedBusinessId}>`)
so one business's conversation can never bleed into another's VM context.

### Pathway NDJSON envelope (from `/api/patty/chat` SSE→NDJSON translator)

One JSON object per line: `{ session_id }` first (persist for the turn),
`{ type:'token', text }` (streaming delta, accumulate), `{ type:'assistant', text }`
(non-streaming full fallback), `{ type:'error', error }`.

## The trap that makes a GENUINELY native app FEEL like a website port

The loudest "this is just a port of the website!" complaint is usually NOT an
architecture flaw at all — it's the **Supabase OAuth redirect landing on the
website**. Symptom, verbatim from a Pathway user: "I finished Google OAuth and it
opened a mini browser that goes to workwithpathway.com — I'm interacting with
Patty on the website itself, what's the point of the app." The native chat screen
is correct; the user just never REACHES it because the OAuth return leg hijacks
them onto the web app.

Mechanism: `supabase.auth.signInWithOAuth({ provider:'google', options:{
redirectTo: 'patty://auth/callback' }})` only honors that mobile scheme if
`patty://auth/callback` (and `exp://...` for Expo Go dev) is in the Supabase
project's **Authentication → URL Configuration → Redirect URLs** allow-list. If
it isn't, Supabase falls back to the project **Site URL** — which on a shared
project is the website (e.g. `${origin}/auth/callback?next=/recipes`). The
in-app browser then follows that to the website and just SITS there, fully
loaded. There is NO WebView in the app and NO error; the auth tab is the leak.

Diagnose, don't rebuild:
- `grep -rn "WebView\|openAuthSession\|Linking.openURL" app/ src/` — if there is
  no WebView and post-login does `router.replace('/')` to a native screen, the
  app code is fine. The problem is config, not architecture. Do NOT flip the chat
  transport to direct-to-VM to "fix" this — that's an unrelated, worse change.
- The website's own login `redirectTo` (e.g. `${origin}/auth/callback?next=...`)
  reveals what the shared Supabase Site URL points at — the smoking gun.

Fix (no app code change):
1. Add `patty://auth/callback` and the dev `exp://<...>.exp.direct` URL to the
   Supabase project's Redirect URLs allow-list. Then Supabase honors the app's
   `redirectTo`, the tab closes, and the app sets its own session locally
   (`setSession` / `exchangeCodeForSession`) and lands on the native chat.
2. To PROVE the app is genuinely standalone right now, sign in with
   email/password (`signInWithPassword`) — that path opens NO browser, NO
   redirect, NO website, ever, and lands straight on the native screen. If that
   reaches the native chat, the app is correct and it's purely the OAuth config.
3. Optional hardening: in the OAuth callback handler, refuse to follow a return
   URL whose scheme isn't the app's own, so a misconfigured project fails loudly
   instead of silently browsing the website.

## anon key vs service key on the device — never the service key

Recurring user question: "should I use the service key instead of the anon key
in the app?" NO, never. The anon key is PUBLIC by design, meant to ship in
clients, and respects RLS (user only touches what their own token allows). The
service key bypasses ALL RLS (SKILL.md trap #1) and is trivially extractable from
a bundle — shipping it hands over every tenant's data. Anything behind the
`EXPO_PUBLIC_` prefix is INLINED into the shipped JS bundle, so
`EXPO_PUBLIC_SUPABASE_SERVICE_KEY` is the same as printing it on the launch
screen. Mobile `.env` carries ONLY `EXPO_PUBLIC_SUPABASE_ANON_KEY`; the service
key stays server-side (website Doppler/`createAdminClient`).

## Mobile env config (Expo): where staging/prod values live

The Expo app does NOT read Doppler — it reads `EXPO_PUBLIC_*` from its OWN local
`.env` in the app dir. Three vars decide which backend it hits:
`EXPO_PUBLIC_SUPABASE_URL`, `EXPO_PUBLIC_SUPABASE_ANON_KEY`, and
`EXPO_PUBLIC_API_BASE_URL` (the website base for `/api/user/context`,
`/api/businesses`, `/api/patty/chat`; defaults to prod if unset). To point at a
local website backend, `EXPO_PUBLIC_API_BASE_URL` must be the Mac's LAN IP
(`http://<lan-ip>:3000`), NOT `localhost` — the phone can't reach the Mac's
localhost. Pitfall: editing the wrong `.env` copy — confirm which dir the running
`expo start` server serves (`ps aux | grep "expo start"`), since multiple
worktrees each have their own `mobile-app/.env`. Note: Doppler's `pathway-web`
`stg` config can be an empty shell (only `DOPPLER_*` meta vars) — "pull staging
envs" may have nothing to pull; verify with `doppler secrets --config stg
--only-names` before relying on it.

## Checklist for a separated native tenant client

1. Auth: Supabase OAuth on device, user JWT only. Never bundle the service key.
2. Role + scope: FIRST check whether the web middleware already accepts a mobile
   Bearer token and exposes identity endpoints (Pathway: `/api/user/context` +
   `/api/businesses` — reuse them, no new code). Only build RLS/RPC under the user
   JWT (option A) if that plumbing genuinely doesn't exist.
3. Superadmin business list: a policy/RPC that returns all `restaurant_businesses`
   ONLY when `users.role = 'superadmin'`; regular users get only their
   `user_restaurants` businesses.
4. VM routing happens AFTER identity is resolved — never as a precondition for it.
5. Mirror the web app's source of truth for "superadmin" (`users.role`,
   DB lookup keyed by email) so the two front doors agree.
