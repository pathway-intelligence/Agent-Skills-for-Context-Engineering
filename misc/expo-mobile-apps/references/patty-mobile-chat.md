# Patty mobile chat app (pathway-web/mobile-app)

Standalone Expo chat app — NOT a port/redirect of the website. Per the user's
clarified rule: reusing website APIs is fine; webview/redirect of the site is not.
THE ONLY product surface is the Patty chatbot.

## Where it lives

- Worktree: `/Users/akash/.herdr/worktrees/pathway-web/mobile-patty-chat/mobile-app`
  on branch `feat/mobile-patty-chat` (uncommitted WIP — user's AGENTS.md forbids
  committing without explicit permission).
- A SECOND copy exists at `Desktop/pathway/pathway-web/mobile-app` — the running
  Expo server uses the worktree copy; edits to the other one silently do nothing.
- Design glossary: `mobile-app/CONTEXT.md` (written during the grill session).

## File map (after the gut)

- `app/(auth)/login.tsx` — email/password + Google OAuth, NO self-signup
  (accounts are provisioned; signup would dead-end 403).
- `app/index.tsx` — the single chat screen. Header business switcher renders
  ONLY for superadmins (bordered control under "Patty" title → bottom-sheet
  list, checkmark on active, switch resets thread). Regular users see plain text.
- `app/_layout.tsx` — AuthGate (session → chat, else login).
- `src/hooks/usePattyRuntime.ts` — ChatModelAdapter → useLocalRuntime, keyed on
  businessId.
- `src/hooks/usePattyContext.ts` — identity resolution.
- `src/lib/pattyStream.ts` — the transport (see below).
- `src/constants/api.ts` — env-derived config. `src/constants/theme.ts` reused.
- Deleted: all `(tabs)/` (order-guide/inventory/waste), `components/inventory/`.

## TWO transports (the code has flipped between them — know which is live)

1. **Via website** (production-intended, chosen in the grill as "Option 2"):
   POST `{API_BASE}/api/patty/chat` with the user's Supabase Bearer token +
   `selected_business_id`. Website middleware ALREADY accepts mobile Bearer
   tokens on /api/* (validates via supabase.auth.getUser, builds x-user-context,
   skips CSRF). Identity: GET `/api/user/context` (returns userId/email/role/
   isSuperAdmin/businessId/businessName) + GET `/api/businesses` (superadmin
   list, 403s others). Response is NDJSON lines:
   `{session_id}` first, then `{type:'token',text}`, `{type:'assistant',text}`
   (non-streaming fallback — do NOT double-render after tokens), `{type:'error',error}`.
   App holds ZERO VM secrets. REQUIRES pathway-web PR#554 routing deployed.
2. **Direct-to-VM** (current trial wiring): POST
   `https://hermes-patty-<biz>.exe.xyz/v1/chat/completions` (OpenAI SSE,
   model MUST be `hermes-agent`) with BOTH headers:
   `Authorization: Bearer <API_SERVER_KEY>` (Doppler patty/prd_prod_<biz>) and
   `X-Exedev-Authorization: Bearer <token>` (pathway-web/prd EXEDEV_VM_TOKENS
   map, keyed by business_id). Identity direct from Supabase with the user's own
   token (needs RLS on users/user_restaurants/restaurant_businesses).
   Keys live in EXPO_PUBLIC_* env = extractable; trial only.

E2E probe proving the direct path (run before blaming the app):
read keys from the app .env, POST /v1/models then /v1/chat/completions with a
Python urllib script (never inline curl — shell quoting + secret masking mangle
the Bearer header). Expected: models → ['hermes-agent']; chat → reply ~9s.

## Identity model (website side, from real code)

- Superadmin = `users.role === 'superadmin'` via service-role DB lookup
  (`getUserContext(email)` in my-app/src/utils/user-context.js). NOT a JWT claim.
- Regular user's businesses = `user_restaurants.business_id` rows.
- All /api/* routes read identity from the middleware-injected `x-user-context`
  header — they do NOT parse Bearer tokens themselves; the middleware does.

## Session/UX decisions (grilled and locked)

- Sessions fully ephemeral: new session per launch, nothing persisted; business
  switch resets thread (per-business VMs must never share context).
- V1 chat is text-only: no markdown rendering, attachments, branch picker, edit.
- Login keeps both sign-in methods, drops self-serve signup.
- `/v1/chat/completions` is stateless and carries no user identity — the agent
  greets whoever the VM's USER.md names. Inject identity via a system message
  if per-user greeting matters.

## Supabase projects seen in this repo (don't mix them)

- `iuprdbucchsspqebmkmx` = PROD (website .env.local, mobile prod config).
- `dsxpiiljcrbxzkffcslw` = a prod-copy/dev project in my-app/.env.development.local
  (Next loads .env.development.local OVER .env.local in dev — known footgun).
- `fojilybqztaztvustouk` = staging the user created mid-session (anon key only
  on disk; no staging website exists, so full-staging via website transport is
  impossible — token issuer and validator must be the same project or /api/* 401s).
