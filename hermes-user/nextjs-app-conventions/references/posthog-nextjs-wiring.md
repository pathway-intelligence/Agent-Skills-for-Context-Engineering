# PostHog wiring in pathway-web / my-app

Reference map of how PostHog is integrated, and the root-vs-src bug that silently
disabled all client-side tracking. Useful when auditing or extending analytics.

## File map (all correct as of this writing EXCEPT the location bug)

| File | Role |
|------|------|
| `src/instrumentation-client.js` | Client init — calls `posthog.init()`. MUST be under `src/` (see below). Needs Next 15.3+. |
| `src/lib/posthog-server.js` | Server client via `posthog-node` (`getPostHogClient()`, `shutdownPostHog()`). Used in API routes. |
| `src/components/PostHogIdentify.jsx` | `'use client'` component; on login calls `posthog.identify(email, {...})` and `posthog.group('business', businessId, {...})`. Mounted in `src/components/app-chrome.jsx`. |
| `next.config.mjs` | Reverse-proxy `rewrites()` for `/ingest/*` → `us.i.posthog.com` (and `/ingest/static/*` → `us-assets.i.posthog.com`) to dodge ad-blockers. Also `skipTrailingSlashRedirect: true` (required for PostHog trailing-slash requests). |
| `.env.local` | `NEXT_PUBLIC_POSTHOG_KEY` (phc_...) and `NEXT_PUBLIC_POSTHOG_HOST` (https://us.i.posthog.com). |

Client init config (`instrumentation-client.js`):
- `api_host: "/ingest"` (the reverse proxy, not the raw posthog host)
- `ui_host: process.env.NEXT_PUBLIC_POSTHOG_HOST`
- `defaults: '2026-01-30'`, `capture_exceptions: true`

## The bug (root vs src)

`instrumentation-client.js` was at `my-app/` ROOT while the app lives at
`my-app/src/app`. Next.js silently ignores root-level instrumentation files when
`src/` exists, so `posthog.init()` never ran on the client.

Cascade of consequences:
- No client-side pageviews/events captured.
- `posthog.identify()` / `posthog.group()` in PostHogIdentify.jsx ran against an
  uninitialized global client → silent no-ops.
- ONLY server-side events (e.g. `user_logged_in` via posthog-node in the auth
  callback) actually reached PostHog. This partial-success is what makes the bug
  deceptive: the dashboard shows *some* data, so it looks "mostly working."

Fix (no code change, just location):
```
git mv my-app/instrumentation-client.js my-app/src/instrumentation-client.js
```
Then restart the dev server (Next scans for instrumentation files at startup).

## Verification after fix
1. `npm run dev`, open the app in a browser, log in.
2. DevTools Network tab → look for POST requests to `/ingest/` (the proxy). Their
   presence confirms client init fired.
3. In dev, `debug: true` is set, so the browser console prints PostHog debug logs.
4. PostHog dashboard → live events should now show client-side events
   (pageviews, chat_message_sent, etc.), not just server-side login events.

## Non-bugs (don't chase these)
- `.env.local` values wrapped in double quotes — Next strips surrounding quotes,
  harmless.
- The file contents of instrumentation-client.js / posthog-server.js were correct;
  only the location was wrong.
