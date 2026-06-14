---
name: hermes-host-integration-selection
description: Choose the right Hermes Agent integration surface for IDE plugins, custom hosts, mobile apps, OpenAI-compatible clients, automation, or Python embeds. Use when deciding between ACP, TUI/gateway JSON-RPC/control surfaces, API server, and direct run_agent.AIAgent imports.
---

# Hermes Host Integration Selection

Use this skill when a user asks which Hermes surface to use for a product integration, especially when comparing ACP, the TUI/gateway control channel, the OpenAI-compatible API server, and direct Python embedding.

## Start with the host, not the protocol

Ask: what is the host trying to be?

1. IDE/editor plugin
2. Full custom Hermes host (desktop/web/TUI)
3. Mobile app, OpenAI-compatible frontend, HTTP client, or curl automation
4. Python process embedding Hermes in-process

Pick the smallest surface that matches that host. Do not cargo-cult the richest protocol just because it exists.

## Decision matrix

### IDE plugin already speaking ACP -> ACP

Use ACP when the host is an IDE/editor that already speaks Agent Client Protocol.

Why:
- zero custom protocol work on the IDE side
- editor/workspace semantics are already represented
- Hermes ACP exposes a curated editor-friendly toolset and approval flow

Do not use ACP as a general mobile/web app protocol unless the host itself is ACP-native.

### Custom desktop/web/TUI host needing full Hermes controls -> TUI/gateway control surface

Use the TUI/gateway JSON-RPC-style control surface when the product is a first-class Hermes host and needs rich control-plane behavior:

- slash commands
- approval prompts
- clarify prompts
- multi-agent/subagent observability
- session switching, resume, branch/fork controls
- rich lifecycle events and host-native controls

This is heavier than the API server. Use it only when the host must expose Hermes-native controls, not merely chat with an agent.

Pitfall: the OpenAI-compatible API server is not the TUI control gateway. Do not point a TUI/control client at the API server port and expect slash-command/control-plane JSON-RPC semantics.

### OpenAI-compatible frontend, mobile app, HTTP client, curl automation -> API server

Use the Hermes API server when the integration wants language-agnostic HTTP or OpenAI-compatible request/response/streaming:

- React Native/mobile app through a backend
- Open WebUI/LobeChat/LibreChat/NextChat/ChatBox-style clients
- custom backend services
- curl-driven automation
- any client that already knows `/v1/chat/completions` or `/v1/responses`

API server characteristics:
- exposes OpenAI-compatible HTTP endpoints
- supports `/v1/chat/completions` for standard chat-completion shape
- supports `/v1/responses` for Responses API shape, including server-side chaining such as `previous_response_id` / named conversations when configured
- can stream and surface Hermes tool progress
- the `model` field is accepted by clients, but actual provider/model selection is server-side Hermes configuration

Security rule: keep API server secrets server-side. Do not embed Hermes API keys, VM tokens, service-role keys, or other server-only secrets in a mobile or desktop client binary.

### Python in-process host -> import run_agent.AIAgent

Use direct `run_agent.AIAgent` import only when the host is Python and deliberately wants an in-process embed without subprocess/HTTP boundaries.

This is appropriate for server-side Python services or local Python tools. It is not a React Native/mobile client integration pattern.

## Mobile / Patty default

For Pathway Patty mobile, the default integration shape is:

`mobile app -> Pathway authenticated backend route (/api/patty/mobile/chat or successor) -> Hermes API server / per-business VM -> streamed response back to mobile`

This gives mobile a normal HTTP surface while keeping Hermes credentials and routing server-side.

Prefer `/v1/responses` when the backend wants server-managed conversation chaining via `previous_response_id` or a stable named `conversation`. Keep `/v1/chat/completions` when the existing gateway already owns transcript mechanics or when the simplest OpenAI-compatible streaming path is enough.

If the user wants a full native Hermes console on mobile — slash commands, approvals, clarify, branching, agent tree controls — then graduate to the richer gateway/control protocol. That is a bigger product surface and should be chosen deliberately.

## Answer format for this user

When the user asks “was X the right call / which one should I use?”, give the call directly first. Keep it short, practical, and evidence-backed:

- “Use API server behind your backend”
- “Use ACP only for ACP-speaking IDEs”
- “Use the TUI/gateway control surface only if you are building a full Hermes-native host”
- “Use direct `AIAgent` import only for Python in-process embeds”

Avoid long generic protocol lectures unless the user asks for deeper detail.

## References

- `references/mobile-hermes-host-surface-selection.md` — compact decision matrix and Patty mobile recommendation distilled from the Hermes docs and mobile-routing discussion.
