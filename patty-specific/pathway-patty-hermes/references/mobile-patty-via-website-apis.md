# Standalone Patty mobile app that REUSES website APIs (the "separate UI, shared transport" shape)

This is the alternative to the direct-to-VM standalone shape documented in the
main SKILL. Use it when the user says "completely separate mobile app, don't link
to the website" but clarifies they mean **not a port/redirect of the website** —
reusing the website's HTTP APIs is fine.

## Disambiguate FIRST (clarify, don't assume)

"Completely separate" has two readings. Ask which:
- **Separate UI, shared transport** (this doc): native chat UI; reuse pathway-web
  `/api/*` for identity + chat. Simplest, no secrets on device.
- **Fully decoupled at runtime**: app talks directly to each business's exe.dev VM
  `/v1/chat/completions`. Requires per-VM URL + key + exe.dev VM token ON DEVICE,
  and re-implements the routing pathway-web already does (PR#554). Usually worse.

The user in the grill session picked shared-transport explicitly: *"Use any APIs
and stuff from there you want, the app shouldn't just be a mobile port/redirect."*

## Why shared transport needs ZERO new server code (verified vs pathway-web main)

1. Mobile bearer auth already exists. `my-app/src/middleware.js` has a dedicated
   path: if `Authorization: Bearer <jwt>` on `/api/*`, it validates with
   `supabase.auth.getUser(token)`, builds `getUserContext(user.email)`, injects
   the `x-user-context` header the routes read, and SKIPS CSRF. So the mobile
   app's existing `apiFetch` (anon Supabase client + SecureStore) just works.
2. Identity bootstrap: `GET /api/user/context` returns
   `{ userId, email, role, isSuperAdmin, businessId, businessName,
   selectedBusinessId, selectedBusinessName, gatedPages }`. No `/api/me` needed.
3. Superadmin switch list: `GET /api/businesses` →
   `{ businesses: [{business_id, business_name}] }`; already 403s non-superadmins.
4. Chat: `POST /api/patty/chat` (Bearer). Body
   `{ message, session_id?, selected_business_id?, page_context? }` (also supports
   multipart `files` ≤5, ≤10MB). Response is `application/x-ndjson`
   (`{type: token|assistant|error}`), NOT OpenAI SSE. `selected_business_id` is
   the superadmin switch mechanism, scoped by `getPattyScopedUserContext` (403 if
   out of scope). Route resolves business→VM + translates SSE→NDJSON server-side.

## The on-device-secret constraint (the thing that forces a server)

`isSuperAdmin` + the user's businesses are derived in `getUserContext` via the
service-role `createAdminClient`. A mobile binary must NEVER ship the service-role
key. So role/business resolution MUST happen server-side. Three sources, in order
of "least new work": (C) reuse the website API [zero new code], (A) Supabase
RLS/RPC so the user's own JWT reads its own role+businesses [DB work, truly
website-free], (B) the VM [chicken-and-egg for the superadmin switcher — the
business list is needed BEFORE a VM is chosen — so B doesn't work for switching].

## assistant-ui native (@assistant-ui/react-native, v0.1.x)

- `useLocalRuntime(adapter)` + `AssistantRuntimeProvider` + native `Thread` /
  `Composer` / `Message` primitives (unstyled).
- `ChatModelAdapter = { async *run({ messages }) { yield { content:[{type:'text',
  text}] } } }`. Write an adapter that POSTs to `/api/patty/chat`, parses the
  NDJSON envelope, and yields accumulated text. No `@assistant-ui/react-ai-sdk`.
- Metro: `metro.config.js` with `config.resolver.unstable_enablePackageExports =
  true`; add `assistant-cloud` as a direct dep (core imports it). See main SKILL.

## V1 decision set resolved in the grill (good defaults)

- Gut the existing `mobile-app/` IN PLACE; keep login/auth/supabase/theme/ui +
  `apiFetch`; delete `(tabs)/` (order-guide/inventory/waste) + inventory
  components + the bottom-tab nav. One chat screen only.
- Login: keep email/password + Google OAuth; DROP self-serve Sign Up (provisioned
  accounts only — signup dead-ends at 403 "User not authorized").
- Superadmin switcher: in-chat HEADER dropdown/sheet; switch flips
  `selected_business_id` + resets thread.
- Sessions: fully ephemeral V1 (new uuid `session_id` per launch, nothing
  persisted); reset on business switch so VM contexts never bleed.
- UI: minimal/clean, flat/sharp per user taste (no pills/gradients/cards). Text
  chat only; NO attachments/markdown/branch/edit/actionbar in V1 (YAGNI).
- Keep ONE `API_BASE_URL` pointing at the website — the sanctioned reuse link.

## Process note (grill-with-docs discipline that worked here)

This was a grill-with-docs session: ask one question at a time with a
recommendation, and RESOLVE design questions by reading the actual codebase
instead of asking (middleware bearer path, `/api/user/context`, `/api/patty/chat`
contract, the assistant-ui types). Several "questions" dissolved once the code was
read (no `/api/me` needed; mobile bearer auth already wired). Do NOT start
deleting/coding until the user explicitly says "build it" — repeated automated
"continue toward goal" nudges are NOT user confirmation, and questions ≠ commands
for this user.
