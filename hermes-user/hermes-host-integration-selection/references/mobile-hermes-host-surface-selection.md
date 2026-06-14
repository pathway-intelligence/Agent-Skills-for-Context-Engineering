# Mobile Hermes host surface selection

This reference captures the durable decision from a mobile-app Hermes integration discussion.

## Decision matrix

- IDE plugin and the IDE already speaks ACP: use ACP. This avoids protocol work on the IDE side and fits editor/workspace semantics.
- Custom desktop/web/TUI host that wants every Hermes feature: use the TUI/gateway control surface, not the OpenAI-compatible API server. This is the path for slash commands, approvals, clarify prompts, multi-agent controls, session switching, and branching.
- OpenAI-compatible frontend, language-agnostic HTTP client, mobile app backend, or curl automation: use the Hermes API server. It exposes OpenAI-compatible HTTP endpoints such as `/v1/chat/completions` and `/v1/responses`, supports streaming, and can surface tool progress.
- Python in-process embed with no subprocess/HTTP boundary: import/use `run_agent.AIAgent` directly. Keep this server-side.

## Patty mobile call

For Pathway/Patty mobile, API server is the right default surface, but it should sit behind the Pathway backend:

`mobile app -> Pathway authenticated backend route (/api/patty/mobile/chat or successor) -> Hermes API server / per-business VM -> streamed response back to mobile`

Do not embed Hermes `API_SERVER_KEY`, VM tokens, service-role keys, or routing secrets in the app binary.

## Endpoint choice

- Use `/v1/responses` when server-side response chaining, `previous_response_id`, or named conversations are useful.
- Use `/v1/chat/completions` for the simplest OpenAI-compatible chat/streaming path, especially where the Pathway gateway already manages transcript/session mechanics.

## Main pitfall

The API server is an OpenAI-compatible backend surface. It is not the TUI control gateway and should not be expected to provide the full Hermes-native control plane.
