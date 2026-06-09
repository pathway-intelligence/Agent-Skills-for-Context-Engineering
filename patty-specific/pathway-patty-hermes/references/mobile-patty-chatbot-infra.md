# Mobile Patty chatbot infrastructure notes

Use this when turning `mobile-app/` into a clean Patty-first mobile experience.

## Current Pathway shape

`mobile-app/` is already an Expo / React Native app with:

- Expo Router entrypoint
- Supabase auth via `src/hooks/useAuth.ts`
- secure session storage in `src/lib/supabase.ts`
- existing mobile Bearer auth support in `my-app/src/middleware.js`
- `/api/patty/chat` in `my-app` that forwards to Patty/Hermes and streams `application/x-ndjson`

That means the mobile app should not own agent state or talk directly to the per-business Hermes services. It should authenticate with Supabase, call the Pathway web API with `Authorization: Bearer <session.access_token>`, and let the existing web route handle business scoping, JWT signing, and Patty/Hermes routing.

## Recommended reuse

Preferred direct dependency:

- `flyerhq/react-native-chat-ui` — https://github.com/flyerhq/react-native-chat-ui
  - Apache-2.0
  - Clean React Native chat UI, not married to Firebase despite optional Firebase examples.
  - Better fit for Pathway because it is UI infrastructure only: message list + composer + attachment-ready surface.

Alternative:

- `FaridSafi/react-native-gifted-chat` — https://github.com/FaridSafi/react-native-gifted-chat
  - MIT, very mature.
  - Watch Expo/RN peer dependency compatibility; newer versions may want `react-native-safe-area-context >=5` while Pathway Expo 52 currently uses 4.x.

Reference-only repos:

- `expo-ai-chatbot/expo-ai-chatbot-lite` — useful architecture reference for Expo AI chat with auth, suggested actions, attachments, history drawer, markdown, and Next.js AI Chatbot compatibility. Do not copy wholesale unless license is clarified.
- `nezort11/chatgpt-mobile` — simple MIT Expo ChatGPT-style app; useful for UI ideas only.
- `adityanandanx/quivr-mobile` — useful reference for a mobile client talking to an existing AI backend, but Quivr-specific concepts should not be imported.

## Integration shape

Minimum viable implementation:

1. Keep `useAuth()` and Supabase secure session storage.
2. Replace the inventory/order-guide/waste tab-first mobile surface with a single authenticated Patty chat route.
3. Add a small `pattyMobileClient` that:
   - reads the current Supabase access token
   - POSTs to `${PATHWAY_WEB_API_BASE}/api/patty/chat`
   - sets `Authorization: Bearer <token>`
   - sends `{ message, session_id, selected_business_id }`
   - parses the NDJSON stream incrementally and emits assistant text/events to the UI
4. Use the chat UI library only for rendering and composer behavior.
5. Add attachments/history only after the core authenticated stream works.

## Pitfalls

- Do not build a second mobile-only Patty backend. That forks business scoping and tenant routing.
- Do not connect the app directly to a single `PATTY_AGENT_SERVICE_URL`; mobile must go through the web API so the same business-routing and auth rules apply.
- Do not import a full ChatGPT clone app as the foundation unless its license and architecture are clean. Reuse the chat UI surface, not someone else's auth/backend kitchen.
- Keep the app as “just Patty” unless explicitly asked for operational modules. A mobile app full of unrelated tabs fights the requested clean agent experience.
