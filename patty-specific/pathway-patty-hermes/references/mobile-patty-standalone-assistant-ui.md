# Mobile Patty standalone assistant-ui app

Session lesson from rebuilding `mobile-app/` as a Patty-only mobile client.

## Core product boundary

When the user asks for the mobile app to be separate, treat it as a native mobile app, not a web preview:

- Do not add or depend on `my-app` routes.
- Do not route mobile through `workwithpathway.com` or the Next `/api/patty/chat` web proxy.
- Do not keep `API_BASE_URL`, `EXPO_PUBLIC_API_BASE_URL`, or shared web fetch helpers.
- Do not present `localhost:<metro-port>` in Vivaldi as if it were the mobile app UI.
- Vivaldi is acceptable only as a QR/launcher page for Expo Go, not as the app itself.

Standalone shape:

1. Mobile authenticates directly with Supabase.
2. Mobile resolves the signed-in user's linked `business_id` directly from Supabase, normally `user_restaurants` plus `restaurant_businesses` for display.
3. Mobile uses env-provided Patty VM config:
   - `EXPO_PUBLIC_PATTY_VM_URLS='{"<business_id>":"https://<vm-or-wrapper>"}'`
   - optional `EXPO_PUBLIC_PATTY_DEFAULT_VM_URL` for local/pilot fallback only.
4. Mobile sends directly to the configured VM/wrapper, normally coercing to `/api/chat/stream` if the URL is a wrapper root.
5. Mobile renders with `@assistant-ui/react-native` via `useLocalRuntime` and a custom `ChatModelAdapter` that converts Patty NDJSON events into assistant-ui text updates.

## assistant-ui native with Expo SDK 54

For Expo SDK 54 / Expo Go compatibility, make the app SDK 54 clean before giving the user a QR:

- `expo: ~54.0.0`
- `react: 19.1.0`
- `react-native: 0.81.5`
- `expo-router: ~6.0.x`
- `react-native-reanimated: ~4.1.x`
- `react-native-worklets` installed directly
- `react-native-safe-area-context: ~5.6.x`
- `react-native-screens: ~4.16.x`
- `@types/react: ~19.1.10`
- `typescript: ~5.9.2`

Run and require:

```bash
npx expo-doctor
npm run typecheck
npm run lint
```

If npm peer resolution blocks SDK 54 upgrades, check for stale React 18-only dependencies. In this session `lucide-react-native@0.344.0` only peered React 18, so upgrading to a React-19-compatible current version fixed the blocker.

## Expo Go launch discipline

For native Expo Go review:

- Stop stale Expo processes before starting a new server.
- Prefer tunnel when LAN/localhost confusion appears:
  `npx expo start --tunnel --port <port> --clear`
- If Expo asks for `@expo/ngrok` in non-interactive mode, install it explicitly:
  `npm install --save-dev @expo/ngrok@^4.1.0`
- Query ngrok's local API for the actual tunnel URL when Expo CLI does not print it:
  `curl http://127.0.0.1:4040/api/tunnels`
- Convert the HTTP tunnel URL to Expo Go form:
  `http://abc.exp.direct` -> `exp://abc.exp.direct`
- Verify tunnel health:
  `curl http://abc.exp.direct/status` should return `packager-status:running`.

Do not tell the user to open `http://localhost:<port>` in Vivaldi as the app. That is Metro/Expo's server shell and can be blank by design after web support is removed. If the user wants Vivaldi involved, open a tiny local QR page that clearly says it is only an Expo Go launcher.

## Grep guard before final

Before saying the mobile app is separate, run a grep over `mobile-app` excluding lockfiles and verify no website/web-proxy references remain:

```bash
git grep -n "workwithpathway\|API_BASE\|my-app\|/api/patty\|EXPO_PUBLIC_API\|expo start --web\|expo-web-browser\|react-native-web\|\"web\"" -- mobile-app ':!mobile-app/package-lock.json'
```

Expected: no matches, except intentional unrelated documentation if added later.
