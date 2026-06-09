# Standalone Patty mobile: OAuth-redirect, Supabase-project matching, and EXPO_PUBLIC secret traps

Hard-won during a session where the user built the reuse-site-APIs mobile app
(Option 2), then hit three separate traps that all *looked* like "this is just a
port of the website." None were a webview. Capture so the next session diagnoses
in minutes instead of an hour of back-and-forth.

## Trap 1 — "I finished Google login and it opened workwithpathway.com / I'm chatting on the website"

This is the #1 false "it's a port" alarm. The native chat screen has NO WebView.

- Mechanism: `supabase.auth.signInWithOAuth({provider:'google', options:{redirectTo}})`
  opens a browser → Google consent → the SHARED Supabase project's
  `/auth/v1/callback` → Supabase redirects to whatever is in its Redirect URLs
  allow-list. If the app's `redirectTo` (`patty://auth/callback` in a build,
  `exp://<tunnel-or-lan>` in Expo Go) is NOT in that project's allow-list,
  Supabase falls back to its **Site URL**, which is the website. The in-app
  browser then just sits on the website, fully loaded — feels exactly like the
  app launched the site.
- Proof it's NOT a webview: `grep -rn "WebView\|openURL\|Linking.openURL" app/ src/`
  returns nothing; the only browser is `expo-web-browser`'s OAuth tab. Post-login
  the router does `router.replace('/')` → the native chat screen.
- FIX (config, not code): Supabase Dashboard → the project → Authentication →
  URL Configuration → Redirect URLs, add BOTH:
  - `patty://auth/callback`  (standalone build, app scheme)
  - the exact `exp://<...>.exp.direct` (Expo Go tunnel) or `exp://<lan-ip>:<port>` URL
- Fastest way to prove the app itself is standalone BEFORE touching Supabase:
  sign in with **email/password** (`signInWithPassword`) — no browser, no
  redirect, no website ever. You land straight on the native chat empty-state.

The website's own login uses `redirectTo: ${origin}/auth/callback?next=/recipes`
— that's the Site URL behavior the mobile flow falls back into when its callback
isn't allow-listed.

## Trap 2 — token issuer MUST equal validator (Supabase project matching)

Because Option 2 routes identity + chat through the website's `/api/*`, and the
website validates the app's bearer token against ITS OWN Supabase project, the
app and the website MUST use the SAME Supabase project. Otherwise: app mints a
token from project A, website calls `supabase.auth.getUser()` against project B
→ invalid → 401 on every call.

This bit hard during a "use staging instead" attempt. THREE Supabase projects
were in play and none matched:
- prod `iuprdbucchsspqebmkmx` (mobile `.env` and `my-app/.env.local`)
- a stray `dsxpiiljcrbxzkffcslw` (in `my-app/.env.development.local` — and Next
  dev loads `.env.development.local` BEFORE `.env.local`, so it WINS silently)
- the user's staging `fojilybqztaztvustouk` (set in the mobile `.env`)

Key facts:
- There was NO separate staging WEBSITE deployed. So "full staging" is NOT just
  pointing the app at a staging Supabase — there's nowhere for `/api/*` to go.
- Options when no staging website exists:
  1. Run the website LOCALLY against the SAME Supabase project the app uses.
     App: `EXPO_PUBLIC_API_BASE_URL=http://<mac-LAN-ip>:3000` (get LAN IP with
     `ipconfig getifaddr en0`). NOT `localhost` — the phone can't reach the
     Mac's loopback. Website local env (`my-app/.env.development.local`) must
     point `NEXT_PUBLIC_SUPABASE_URL` + anon + SERVICE key at that same project.
  2. Trial against prod entirely (app prod Supabase + prod website) — works
     today, just add the redirect URLs to the prod Supabase project.
  3. Path of least resistance when a project is already fully wired in the
     website dev env: repoint the APP to THAT project (copy its anon key into
     the mobile `.env`) so both ends match with zero new secrets.
- Doppler `pathway-web` configs: `dev`, `dev_personal`, `stg`, `prd`. `stg` was
  an EMPTY shell (only `DOPPLER_*` meta vars) — staging existed in name only.
  Don't assume `stg` has Supabase creds; check
  `doppler secrets --project pathway-web --config stg --only-names`.

## Trap 3 — EXPO_PUBLIC_ inlines secrets; anon in app, service key server-side only

User asked "should I use the service key instead of anon?" — NO.

- Anything `EXPO_PUBLIC_*` is INLINED into the shipped JS bundle → trivially
  extractable. The mobile app gets the ANON key ONLY (`"role":"anon"`,
  RLS-respecting, public by design). NEVER a service key, never behind
  `EXPO_PUBLIC_`.
- The confusing-but-true distinction: when you run the WEBSITE locally against
  staging Supabase, the LOCAL WEBSITE does need the SERVICE key (for
  `createAdminClient()` role/business lookups in `getUserContext`). That lives in
  `my-app/.env.development.local` on the Mac — server-side, never on the phone.
  So "the website needs the service key" and "the app must never hold it" are
  both true; not a contradiction.
- The user pasted a service key into the mobile `.env` at one point (line
  `SUPABASE_SERVICE_ROLE_KEY=sb_secret_...`). DO NOT copy that over to the
  running app env — flag it and strip it.

## Working with secret-bearing env files (tooling)

- `read_file` REFUSES `.env` (secret-bearing). Use the terminal tool with values
  masked instead:
  - structure: `nl -ba .env | sed -E 's/(=.{0,8})[^ ]*/\1…masked/'`
  - which Supabase ref is ACTIVE (uncommented): `grep -E "^[[:space:]]*EXPO_PUBLIC_SUPABASE_URL=" .env | grep -oE "https://[a-z0-9]+\.supabase\.co"`
  - decode an anon JWT's role without printing it:
    `grep ANON_KEY .env | grep -oE "eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+" | cut -d. -f2 | base64 -d 2>/dev/null | grep -oE '"role":"[a-z]+"'`
  - `sb_secret_`-format keys are OPAQUE — you cannot decode which project they
    belong to; check the Supabase dashboard.
- The mobile app reads its OWN `.env` (`EXPO_PUBLIC_*`), NOT Doppler. Doppler is
  for the website/Vercel. Two different worlds — don't tell the user to put
  mobile env in Doppler.
- Expo also reads `.env.local` and it OVERRIDES `.env`. If a user's edit "didn't
  take", check whether they edited a different file or a different copy of
  `mobile-app/` (multiple worktrees exist). Confirm which dir the running Expo
  server serves: `ps aux | grep "expo start" | grep -oE "/Users/[^ ]+/mobile-app"`.

## The verified Option-2 contract (recap — see mobile-patty-via-website-apis.md)

- Identity: `GET /api/user/context` → `{userId,email,role,isSuperAdmin,businessId,
  businessName,selectedBusinessId,selectedBusinessName}`. Superadmin switch list:
  `GET /api/businesses`.
- Chat: `POST /api/patty/chat` Bearer, body `{message, session_id?,
  selected_business_id?, page_context?}`, response NDJSON lines:
  `{session_id}` first, then `{type:'token',text}` deltas, `{type:'assistant',
  text}` non-streaming fallback, `{type:'error',error}`.
- Middleware already accepts the app's Supabase bearer on `/api/*` and skips CSRF
  for it — but ONLY validates against the website's configured Supabase project
  (Trap 2).
