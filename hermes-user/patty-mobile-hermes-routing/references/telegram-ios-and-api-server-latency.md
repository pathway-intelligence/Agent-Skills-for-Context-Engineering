# Telegram-iOS / Hermes gateway latency lessons for Patty mobile

Session distilled from a comparison of Telegram-iOS, Hermes native gateway, Hermes API-server, and Patty mobile gateway routing.

## Key finding

Telegram's faster feel is not mainly a UI animation trick. Two structural differences matter:

1. Telegram-style clients are local-first and persistent.
2. Hermes native gateway reuses cached `AIAgent` instances per session, while Hermes API-server currently creates a fresh `AIAgent` per request.

For Patty mobile, that second point can be actual first-token latency: each `/v1/chat/completions` request may rebuild agent state, system prompt, tool schemas, runtime config, memory/session wiring, and then reload transcript history before the model call.

## Telegram-iOS patterns worth copying conceptually

From Telegram-iOS:

- `TelegramCore/Sources/PendingMessages/EnqueueMessage.swift`
  - Outgoing messages are inserted into local storage immediately with `.Unsent` flags.
  - UI updates from local storage, while network send continues asynchronously.
  - `transaction.addMessages(storeMessages, location: .Random)` is the local-first commit boundary.

- `TelegramCore/Sources/PendingMessages/StandaloneSendMessage.swift`
  - Text send uses `network.requestWithAdditionalInfo(... info: .acknowledgement ...)`.
  - Acknowledgement and final result are separate states.

- `TelegramCore/Sources/Network/Network.swift`
  - Long-lived MTProto request service emits `acknowledgementReceived`, `progressUpdated`, and final `completed` events.
  - Requests are added to a persistent request service, not treated like isolated one-off cold HTTP sessions.

- `TelegramUI/Sources/ChatHistoryListNode.swift`
  - Chat rendering uses bounded history windows, diffed transitions, and virtualized list updates.
  - This helps throughput/render smoothness but is usually not the primary cause of multi-second first-token latency.

## Hermes gateway vs API-server difference

Native gateway path (`gateway/run.py`) caches agents:

- Checks `_agent_cache.get(session_key)`.
- Reuses cached agent when model/runtime/toolset/system-prompt signature matches.
- Reuse preserves a stable system prompt/tool schema and improves provider prompt-cache friendliness.

API-server path (`gateway/platforms/api_server.py`) creates an agent every request:

- `_run_agent()` calls `_create_agent(...)` inside the executor.
- `_create_agent()` resolves runtime config/toolsets and constructs `AIAgent(...)` each time.
- Session continuity reloads transcript history, but it is not hot-agent continuity.

This is a candidate real latency source for Patty mobile over `/v1/chat/completions`.

## Patty mobile implications

Patty mobile currently streams correctly:

- `my-app/src/app/api/patty/mobile/chat/route.js` calls VM `/v1/chat/completions` with `stream: true`.
- `hermesSseToNdjsonStream()` converts each upstream delta into `{ type: "token", text }`.
- It is not intentionally waiting for the full response and then fake-streaming.

If the first useful token is slow, prioritize:

1. VM/model first-token timing.
2. API-server fresh-agent setup cost.
3. API-server tool schema breadth.
4. Session transcript/context growth and compression.
5. Only then mobile rendering throughput.

## Recommended implementation candidates

### 1. API-server agent cache

Add an LRU agent cache to Hermes API-server, analogous to native gateway cache.

Cache key should include at least:

- `session_id` or stable `gateway_session_key`
- resolved model/provider/base URL/runtime kwargs signature
- enabled `platform_toolsets.api_server`
- ephemeral system prompt hash
- config cache-busting fields used by normal gateway
- user/business identity if injected into system prompt or memory scope

Add logging:

- `api_server_agent_cache=hit|miss`
- model/provider/toolset signature hash
- session id/key prefix only, never credentials

Pitfalls:

- Evict on config/model/toolset changes.
- Cap cache size with LRU.
- Prevent simultaneous same-session runs from corrupting one cached agent; use per-session lock or reject/queue overlapping turns.
- Handle client disconnect by interrupting the active agent.
- Do not cache across different users/businesses if the prompt/memory scope differs.

### 2. Narrow API-server tools

Even with caching, keep Patty mobile's `platform_toolsets.api_server` lean.

Default candidate:

```yaml
platform_toolsets:
  api_server:
    - skills
    - memory
    - session_search
    - code_execution
    - vision
```

Maybe add `file`, `web`, or `terminal` only after proving Patty needs them.

Avoid default mobile exposure of browser/image_gen/video/delegation/cronjob/computer_use/messaging/broad MCPs.

### 3. OpenRouter/mobile model routing

For mobile default, `qwen/qwen3.7-plus` is a strong candidate:

- 1M context
- text + image input
- relatively cheap
- good generalist fit

Use OpenRouter latency routing where available:

```yaml
model:
  provider: openrouter
  default: qwen/qwen3.7-plus
  context_length: 1000000

provider_routing:
  sort: latency
  require_parameters: true
```

Benchmark first-token and throughput; do not assume.

### 4. Timing probes

Instrument:

- request_start
- auth_done
- business_scope_done
- before_hermes_fetch
- upstream_headers_received
- first_sse_chunk
- first_delta_token
- stream_done
- token_count

Derived metrics:

- gateway_pre_upstream_ms
- upstream_header_ms
- first_delta_ms
- total_ms
- tokens_per_second_after_first_delta

Interpretation:

- Late headers: API-server/model setup may not flush early.
- Headers fast, first token late: model/tool/context/planning latency.
- First token fast, total slow: throughput/rendering problem.

### 5. Mobile render throughput

`mobile-app/src/hooks/usePattyRuntime.ts` currently yields the full accumulated assistant text on every token. For long answers, batch deltas and throttle yields (~50-100ms), render cheap text during streaming, and render Markdown only after final.

This improves smoothness but usually won't fix first-token latency.
