# Hermes mobile routing latency reference

Condensed notes from reviewing Hermes `llms-full.txt` against Patty mobile chat routing.

## Authoritative Hermes API-server facts

- API server is enabled with `API_SERVER_ENABLED=true`, authenticated with `API_SERVER_KEY`, and exposes OpenAI-compatible endpoints under `/v1` plus session APIs under `/api/sessions`.
- `/v1/chat/completions` is OpenAI Chat Completions format. It is stateless unless callers opt into continuity with `X-Hermes-Session-Id`.
- `/v1/responses` supports server-side conversation state via `previous_response_id` / `conversation`.
- `/api/sessions/{id}/chat/stream` streams one turn with lifecycle events and is useful for thick clients that want progress events separate from token deltas.
- `X-Hermes-Session-Key` is a stable per-channel identifier for long-term memory providers. It should not rotate when the transcript session rotates.
- The request `model` is accepted but the actual LLM is configured server-side in the Hermes VM/profile. Do not expect `model: "some-fast-model"` in a mobile request to change provider/model selection.
- API server default platform preset is broad; use `platform_toolsets.api_server` for a mobile-specific narrow tool surface.

## Patty mobile secure architecture

Preferred production route:

`mobile-app -> Pathway web gateway -> per-business Hermes VM API server`

Why:
- mobile binary only needs Supabase anon/client auth;
- Pathway gateway enforces user/business scope;
- Hermes API key and exe.dev VM token remain server-side;
- gateway can normalize attachments, add session headers, and translate streams.

Avoid production direct mobile-to-VM routing unless there is a separate public-safe auth layer. Do not ship VM credentials in `EXPO_PUBLIC_*`.

## Recommended headers from Pathway gateway to Hermes VM

```http
Authorization: Bearer <server-held API_SERVER_KEY>
X-Exedev-Authorization: Bearer <server-held exe.dev token>
X-Hermes-Session-Id: <transcript/session id>
X-Hermes-Session-Key: agent:main:patty-mobile:<businessId>:<userId>
Accept: text/event-stream
Content-Type: application/json
```

Use a business-only session key only when Patty memory should be shared across users for that business.

## Timing probe recipe

Measure direct VM first token before blaming Expo/UI/tunnel:

1. POST to `<vm>/v1/chat/completions` with `stream:true` and `Reply with OK only.`
2. Record:
   - headers ms
   - first content delta ms
   - done ms
3. Repeat across new and resumed `X-Hermes-Session-Id` values.

If direct VM first content is already several seconds for OK-only, optimize VM/provider/profile config first.

Gateway route instrumentation should log safe timings:
- request start
- auth/user context complete
- body parsed
- business scoped/resolved
- attachment extraction/upload complete
- upstream fetch start
- upstream response headers
- first upstream assistant token/content
- stream completed
- total duration

Log only IDs, booleans, counts, lengths, and hostnames. Never log secrets or message/file contents.

## Config levers to check on the Patty VM/profile

- `model.provider` and `model.default`: server-side model actually used.
- `provider_routing.sort: latency`: OpenRouter only, optimizes sub-provider selection for first-token latency.
- `platform_toolsets.api_server`: narrow for mobile; do not use the full generic API-server preset by default.
- `compression.threshold`, `compression.target_ratio`, `compression.hygiene_hard_message_limit`: lower for mobile to avoid huge resumed sessions.
- `auxiliary.compression`: set an explicit fast model/provider; `auto` can use the slow main model.
- `fallback_providers` and `agent.api_max_retries`: useful for reliability, but not a first-token speed fix unless primary fails.

## Mobile UI/perceived latency

- Show thinking state immediately on send, before network headers arrive.
- Keep tool/status events visible.
- Avoid rendering an empty assistant bubble while waiting.
- For long responses, render cheap plain text while streaming and switch to Markdown after final, because repeated full Markdown parsing can make otherwise-streaming answers feel choppy.
