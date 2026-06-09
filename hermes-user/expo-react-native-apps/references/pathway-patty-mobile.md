# Pathway Patty Mobile — session knowledge (June 2026)

## Where things live
- Repo: pathway-web. App lives in `mobile-app/` (Expo Router, scheme `patty`,
  bundle `com.pathway.patty`).
- Active worktree: `~/.herdr/worktrees/pathway-web/mobile-patty-chat`
  (branch `feat/mobile-patty-chat`). The Expo server runs from HERE — its
  `.env` is the one that matters, NOT the copy at
  `Desktop/pathway/pathway-web/mobile-app/.env` (user edited that one by
  mistake; cost significant time).
- Design glossary: `mobile-app/CONTEXT.md` (written during the grill).

## Supabase project map (three projects in play — easy to mix up)
- `iuprdbucchsspqebmkmx` = PROD (website my-app/.env.local)
- `dsxpiiljcrbxzkffcslw` = dev/other (my-app/.env.development.local —
  OVERRIDES .env.local when next dev runs)
- `fojilybqztaztvustouk` = staging (user-created for mobile trial)
Issuer must equal validator: app and whatever backend validates its tokens
must point at the SAME project ref.
Doppler `pathway-web` → `stg` config is EMPTY (only DOPPLER_* meta vars);
there is no deployed staging website.

## Website mobile-API surface (already exists on main — no new endpoints needed)
- Middleware accepts `Authorization: Bearer <supabase access token>` on
  `/api/*` for mobile clients: validates via supabase.auth.getUser, builds
  context via getUserContext(email), injects `x-user-context`, skips CSRF.
- `GET /api/user/context` → { userId, email, role, isSuperAdmin, businessId,
  businessName, selectedBusinessId, selectedBusinessName, gatedPages }.
- `GET /api/businesses` → superadmin-only list (403 otherwise).
- Superadmin = `users.role === 'superadmin'` (DB lookup by email, server-side
  with service key). Businesses via `user_restaurants`.

## /api/patty/chat contract (the prod-correct transport)
- POST JSON `{ message, session_id?, selected_business_id?, page_context? }`
  (multipart for files: max 5, 10MB, csv/pdf/txt/xlsx/png/jpg/jpeg/webp).
- Response: streaming `application/x-ndjson`, one JSON per line:
  `{ session_id }` (first), `{ type:'token', text }` (delta),
  `{ type:'assistant', text }` (non-streaming fallback),
  `{ type:'error', error }`.
- Out-of-scope selected_business_id → 403 via getPattyScopedUserContext.
- Per-business VM routing (PATTY_HERMES_DIRECT_URLS) lives on branch
  `feat/patty-hermes-web-routing-config` (PR#554) — check it's deployed in the
  target env before expecting direct-VM behavior; otherwise falls back to the
  legacy Render agent.

## Direct-to-VM transport (trial only)
- Hermes VM endpoint: `POST https://<vm-host>/v1/chat/completions`
  (OpenAI-style SSE, model `hermes-agent`). Example VM:
  `https://hermes-patty-erose.exe.xyz` for business
  `3c773c27-d937-4091-843b-4fa67318609d`.
- TWO auth doors, both required:
  1. `X-Exedev-Authorization: Bearer <exe.dev VM token>` (proxy; VM-scoped —
     one token can never serve two businesses)
  2. `Authorization: Bearer <API_SERVER_KEY>` (Hermes api_server)
- Probe behavior: bare request → HTTP 307 redirect to `__exe.dev/login` =
  proxy door closed; that's how you detect the token is required.
- Trial app env (`mobile-app/.env`):
  `EXPO_PUBLIC_PATTY_VM_URL` (single fallback) or
  `EXPO_PUBLIC_PATTY_VM_URLS` (JSON map by business_id),
  `EXPO_PUBLIC_PATTY_VM_API_KEY`, `EXPO_PUBLIC_EXEDEV_VM_TOKEN`.
  These are EXTRACTABLE from the bundle — trial stopgap only.

## Prod secret placement
- VM keys NEVER ship in the app. Prod = app → website `/api/patty/chat` with
  user's Supabase token; website holds the three per-business JSON maps in
  Doppler `pathway-web` → `prd` (feeds Vercel):
  `PATTY_HERMES_DIRECT_URLS`, `PATTY_HERMES_DIRECT_KEYS`, `EXEDEV_VM_TOKENS`.
- Doppler can feed local dev (`doppler run -- npx expo start`) but EXPO_PUBLIC
  values still end up in the bundle — Doppler changes storage, not exposure.

## App state as of this session
- DEV_BYPASS_AUTH=*** in `app/_layout.tsx` (~line 11) and `app/index.tsx`
  (~line 249) — straight into chat, superadmin switcher demo with mock
  businesses. Flip both to false to restore real login.
- Transport currently = direct-to-VM (`src/lib/pattyStream.ts`). The
  via-website Option-2 implementation exists in this session's git history if
  prod transport needs restoring.
- Identity hook `src/hooks/usePattyContext.ts` reads Supabase directly —
  requires RLS on users / user_restaurants / restaurant_businesses (untested;
  if reads fail, RLS policies are the fix).
- OAuth redirect allow-list NOT yet added on iuprd (the cause of
  "login opens the website"). Needed: `patty://auth/callback` + current
  `exp://<tunnel-host>` entries. Auth config, not DB.
- Superadmin switcher UX: header control under the "Patty" title → bottom
  sheet; switching re-keys the runtime (thread reset).
- Nothing committed (user's hard rule: never commit unasked).
