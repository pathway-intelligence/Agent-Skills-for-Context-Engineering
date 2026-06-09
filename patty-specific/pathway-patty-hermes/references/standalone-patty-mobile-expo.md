# Standalone Patty Mobile Expo App

Use this reference when building or debugging the separate `mobile-app/` Patty mobile experience. This is mobile-only Patty, not a web wrapper.

## Product boundary

- The app should be a clean Patty agent experience: Supabase auth + business-scoped Patty chat.
- Do not link to the Pathway website or route chat through `my-app` unless the user explicitly reverses that constraint.
- Do not add operational tabs, web UI, or website callbacks just because they exist in the old mobile app.
- Use environment-driven Patty VM routing so per-business Hermes/Patty instances can be plugged in later.

## Recommended architecture

- Expo SDK: match the user's Expo Go major version before running. For SDK 54, use Expo 54-compatible package versions.
- Chat UI: `@assistant-ui/react-native` with a local runtime adapter is a good fit when Patty streams NDJSON rather than Vercel AI SDK UI streams.
- Mobile auth: Supabase client with SecureStore persistence. Avoid web/localStorage fallbacks in a strict mobile-only app.
- Business scope: resolve the logged-in Supabase user directly from Supabase tables, then choose the Patty VM URL by business id.
- VM config shape:
  - `EXPO_PUBLIC_PATTY_VM_URLS` JSON object keyed by business id
  - `EXPO_PUBLIC_PATTY_DEFAULT_VM_URL` optional fallback

## Google OAuth for standalone Expo + Supabase

Use native Expo OAuth, not a website route:

1. Install SDK-compatible auth/browser packages, e.g. for Expo SDK 54:
   - `expo-auth-session@~7.0.10`
   - `expo-web-browser@~15.0.9`
2. In the auth hook:
   - import `expo-linking` and `expo-web-browser`
   - call `WebBrowser.maybeCompleteAuthSession()` once at module scope
   - create a mobile callback with `Linking.createURL('auth/callback')`
   - call `supabase.auth.signInWithOAuth({ provider: 'google', options: { redirectTo, skipBrowserRedirect: true, queryParams: { prompt: 'select_account' } } })`
   - open with `WebBrowser.openAuthSessionAsync(data.url, redirectTo)`
   - handle both callback styles:
     - fragment/query `access_token` + `refresh_token` -> `supabase.auth.setSession(...)`
     - query `code` -> `supabase.auth.exchangeCodeForSession(code)`
   - surface explicit cancelled/missing-token errors.
3. Add the redirect URL(s) to Supabase Auth allowlist:
   - Expo Go tunnel: `exp://<tunnel>.exp.direct/--/auth/callback`
   - standalone/dev build custom scheme: `<scheme>://auth/callback`

## Verification discipline

After OAuth or dependency changes, do not stop at editing files:

1. Run `npm run typecheck`.
2. Run `npm run lint`.
3. Run `npx expo-doctor`.
4. Restart the Expo tunnel with `npx expo start --tunnel --port <port> --clear`.
5. Confirm logs show `Tunnel ready` / `Waiting on http://localhost:<port>`.
6. Query ngrok's local API if needed to get the `exp://...exp.direct` URL.
7. Refresh any QR launcher page and give the user the exact Expo Go URL.

## Pitfalls

- If a patch fails because the file changed, re-read and rewrite/patch with current context immediately; do not stop and make the user ask why work halted.
- Do not present Expo web in a browser as the mobile app. Browser pages are only acceptable as QR launchers for Expo Go.
- Expo package peer conflicts after SDK upgrades may require exact SDK-compatible versions and `--legacy-peer-deps`; verify with `expo-doctor` after resolving.
- `@assistant-ui/react-native` may need Metro package exports enabled and `assistant-cloud` installed as a direct dependency because Metro resolves bundled subpath imports strictly.
- Never print Supabase keys or copied `.env` values in summaries.