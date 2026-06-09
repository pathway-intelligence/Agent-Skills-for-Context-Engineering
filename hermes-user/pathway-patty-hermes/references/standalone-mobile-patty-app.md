# Standalone mobile Patty app contract

Use this when the user asks for a **completely separate mobile app** for Patty, not a web companion.

## Hard boundary

If the user says any of:
- "separate mobile app"
- "no website"
- "do not link to the website"
- "just Patty"
- "completely separate"

then do **not** route through `my-app` and do **not** demo as Expo web in a browser.

Avoid:
- `my-app/src/app/api/mobile/...`
- `workwithpathway.com`
- `EXPO_PUBLIC_API_BASE_URL`
- `/api/patty/chat`
- `expo start --web` as the deliverable
- copying website env variables into mobile
- Google/browser OAuth unless explicitly requested
- sign-up links unless explicitly requested

## Correct standalone shape

Mobile owns:
1. Supabase native auth using `@supabase/supabase-js` + `expo-secure-store`.
2. User/business lookup directly from Supabase:
   - get current auth user
   - query `user_restaurants` by `user_id`
   - resolve exactly one linked `business_id`
   - optionally join `restaurant_businesses(business_id, business_name)` for display
3. Patty VM routing from mobile env:
   - `EXPO_PUBLIC_PATTY_VM_URLS='{"<business-id>":"https://<vm>.exe.xyz"}'`
   - optional `EXPO_PUBLIC_PATTY_DEFAULT_VM_URL` for temporary demos
4. Direct VM chat call:
   - build `<vm>/api/chat/stream` unless env already points to `/api/chat` or `/api/chat/stream`
   - send `Authorization: Bearer <supabase_access_token>` only if the VM wrapper is designed to validate it; otherwise add the correct VM-issued auth token scheme when that wrapper contract is finalized
   - include `selected_business_id`/`X-Pathway-Business-Id` to keep tenant scope explicit
   - parse `application/x-ndjson`
5. UI surface:
   - native login
   - Patty chat
   - loading/error states for missing business or missing VM config
   - nothing else

## assistant-ui native notes

For Expo SDK 52 + `@assistant-ui/react-native`:
- Add `metro.config.js`:
  ```js
  const { getDefaultConfig } = require('expo/metro-config');
  const config = getDefaultConfig(__dirname);
  config.resolver.unstable_enablePackageExports = true;
  module.exports = config;
  ```
- Add `assistant-cloud` as a direct dependency. `@assistant-ui/core` imports it from optional cloud runtime paths and Metro still resolves it.
- Do not add `@assistant-ui/react-ai-sdk` unless the backend actually speaks AI SDK UI streams. For Patty NDJSON, use `useLocalRuntime` with a custom `ChatModelAdapter`.

## Demo / run discipline

If the app is native-only, a Vivaldi/browser URL is only acceptable as a QR launcher page, not as the app itself. Be explicit:
- Native app URL: `exp://<lan-ip>:<port>` for Expo Go.
- Browser helper page: QR only.

Before telling the user it is running:
- `npm run typecheck`
- `npm run lint`
- grep source/config for forbidden web coupling:
  `workwithpathway|API_BASE|my-app|/api/patty|EXPO_PUBLIC_API|expo start --web|expo-web-browser|react-native-web`

Do not claim iOS Simulator opened unless `xcrun simctl` and the simulator launch actually succeed.