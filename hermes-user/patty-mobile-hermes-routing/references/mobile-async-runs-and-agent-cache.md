# Mobile async runs + API-server AIAgent cache

Use this reference when Patty mobile chat needs to run in the background instead of requiring the app to keep an HTTP stream open.

## Correct end-to-end shape

Authenticated mobile default path should be:

1. Mobile sends `POST /api/patty/mobile/chat` with `async: true` and optional `session_id`.
2. Pathway gateway validates the Supabase user/business scope server-side.
3. Gateway computes a stable memory scope header:
   `X-Hermes-Session-Key: agent:main:patty-mobile:<businessId>:<userId>`
4. Gateway forwards to the per-business Hermes VM `POST /v1/runs` with:
   - `input: messages`
   - `session_id: <Hermes transcript id>`
   - `X-Hermes-Session-Id: <same session id>`
   - `X-Hermes-Session-Key: <business+user scope>`
5. Hermes returns `run_id` immediately.
6. Mobile may poll a Pathway proxy route such as `/api/patty/mobile/chat/runs/{runId}?business_id=...` while foregrounded.
7. If the app backgrounds, polling can pause; the Hermes run continues server-side.
8. On foreground/resume, remount or reload the active conversation so `history.load()` pulls the completed Hermes transcript.

## Why this matters

`/v1/chat/completions` streams tokens but requires the client request to stay open. `/v1/runs` decouples submission from completion, so the server can continue after React Native is backgrounded or suspended.

Keep the synchronous route available as a fallback/debug path while async is rolling out, but normal mobile UX can default to async.

## AIAgent caching requirement

If API-server caching was added only to `_run_agent`/chat completions, async runs may accidentally regress to fresh-agent-per-run. Ensure `/v1/runs` uses the same cached-agent acquisition path, e.g. `_get_agent_for_turn(...)`, and releases the active cache marker in the run `finally` block.

Cache key/signature principles:

- Primary cache key: `session_id`.
- Include `X-Hermes-Session-Key` in the signature so one user's/business's memory-scoped agent is never reused for another.
- Reuse only when the cached agent is not active. Same-session overlapping requests must bypass the cache or serialize; do not share one live `AIAgent` concurrently.
- Refresh per-request stream/tool callbacks on every reuse so deltas do not write into an old response.

## Mobile foreground refresh

A background run can finish while the app is suspended. The UI should refresh the active session when app state returns to `active`. One safe pattern is to bump the chat epoch/remount the runtime for the current `liveSessionId`, causing the server-backed history adapter to reload the transcript.

Do not rely only on foreground polling. iOS/React Native can pause JS timers and network work while backgrounded.

## Validation checklist

- Hermes: `python -m py_compile gateway/platforms/api_server.py`.
- Hermes targeted API-server tests covering cache reuse/signature invalidation and `/v1/runs` if available.
- Mobile: `npm run typecheck -- --pretty false` in `mobile-app`.
- Web gateway: targeted ESLint on changed Patty mobile API routes; full repo lint may fail from unrelated legacy warnings, so report targeted evidence separately.

## Common pitfalls

- Missing `X-Hermes-Session-Key`: transcript continuity may work, but long-term memory is not separated per user/business.
- Using business id as `session_id`: different users collide into one transcript/cache entry. Session id should identify the conversation/thread; session key should identify stable memory scope.
- Treating async polling as durable run tracking: polling is only foreground convenience. For production polish, add persisted pending-run registry plus push/local notifications.
- Killing the app before the initial submit returns: the server run may not exist yet. The request must reach Hermes and return a `run_id` first.
