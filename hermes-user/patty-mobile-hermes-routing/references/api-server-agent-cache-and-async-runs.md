# API-server agent cache + async mobile runs

Session learning from Patty mobile latency work.

## Problem class

Patty mobile routes through Pathway web to a per-business Hermes API-server VM. The native Hermes gateway path caches hot `AIAgent` instances per session, but the API-server path historically created a fresh `AIAgent` per HTTP request. That means mobile could have transcript continuity through `X-Hermes-Session-Id` while still paying repeated agent setup cost: provider/runtime resolution, system prompt/tool schema construction, session DB wiring, callbacks, etc.

## Correct architecture

Mobile direct VM path should maintain two distinct identifiers:

- `X-Hermes-Session-Id`: short-term transcript/session continuity and the primary API-server agent-cache key.
- `X-Hermes-Session-Key`: stable long-term memory scope. For Patty mobile direct chats, prefer `agent:main:patty-mobile:<businessId>:<userId>`.

Do not assume `session_id` alone separates user memory. It separates the transcript/cache entry; the session key separates durable memory/persona scope.

## API-server AIAgent cache pattern

Implement a per-session LRU cache inside the Hermes API-server adapter:

- Cache key: `session_id` when present.
- Cache signature should include model, provider/runtime config, enabled `api_server` toolsets, ephemeral system prompt/instructions, cache-busting config, and `X-Hermes-Session-Key`.
- Reuse only when cached signature matches and the session is not actively mid-turn.
- If the same session is already active, bypass cache and create a fresh uncached agent rather than sharing a mutable `AIAgent` concurrently.
- On reuse, refresh per-request callbacks (`stream_delta_callback`, tool callbacks) and cheap per-turn counters/activity fields.
- Evict with LRU and soft cleanup (`release_clients()`), not destructive teardown of persistent session/tool state.
- Expose `API_SERVER_AGENT_CACHE_SIZE` or equivalent config knob; `0` should disable caching.

Apply this to both `/v1/chat/completions` and `/v1/runs`. A common pitfall is fixing chat completions but leaving async runs on the cold `_create_agent` path.

## Async/background mobile run pattern

When the user should not have to keep the app open on a streaming response:

1. Mobile sends `async: true` to the Pathway gateway.
2. Pathway gateway submits Hermes `/v1/runs` with `session_id`, `input`, and both session headers.
3. Gateway returns `{ session_id, run_id, status }` immediately.
4. Mobile may poll a safe Pathway-owned route such as `/api/patty/mobile/chat/runs/{runId}?business_id=...` while foregrounded.
5. If the app closes, the Hermes run continues server-side and the completed turn is recoverable through Hermes session transcript loading when the user reopens the chat.

Do not expose Hermes API keys, exe.dev tokens, or direct VM URLs to mobile. Poll through Pathway, with normal user auth and business scoping.

## Validation checklist

- Hermes API-server tests include same-session cache hit and signature-change rebuild cases.
- `/v1/runs` path uses the same cached-agent helper as `/v1/chat/completions`.
- Mobile typecheck passes.
- Targeted lint for changed Pathway API routes passes.
- Full repo lint may have unrelated historical warnings; report targeted clean results separately.

## Caveats

- Background runs without push notifications only solve server-side completion. The app can leave/reopen and reload transcript, but it will not notify the user unless a push/local notification layer is added.
- Same-session double-send can still be semantically racy even when Python object corruption is avoided. Ideally queue same-chat sends client-side or serialize by session server-side.
