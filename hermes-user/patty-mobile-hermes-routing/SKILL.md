---
name: patty-mobile-hermes-routing
description: Debug, design, and optimize Patty mobile chat routing through the Pathway web gateway to per-business Hermes API-server VMs. Use when mobile Patty responses are slow, Hermes VM routing/config is being reviewed, X-Hermes session headers are involved, or deciding between /v1/chat/completions, /api/sessions chat streams, and direct VM/profile setups.
---

# Patty Mobile Hermes Routing

Use this when working on Patty mobile chat transport, response latency, Hermes API-server configuration, or per-business VM routing.

## Golden path

Production mobile should route:

`mobile-app -> Pathway web gateway (/api/patty/mobile/chat) -> per-business Hermes VM -> streamed response back to mobile`

Keep VM credentials server-side. The mobile app may hold Supabase anon auth, but not Hermes `API_SERVER_KEY`, exe.dev VM tokens, service-role keys, or any server-only routing secrets.

## Durable Hermes API-server facts

- Skills and tools are different plates. Skills are persistent prompt/workflow documents loaded into the agent context; runtime tools/toolsets are callable schemas exposed to the model by the Hermes VM/profile. A skills reload changing the local skill catalog does not by itself prove the mobile VM's runtime toolset changed.
- `/v1/chat/completions` is OpenAI-compatible and supports streaming SSE plus Hermes `hermes.tool.progress` events.
- `model: "hermes-agent"` in the request is cosmetic for Hermes API server clients. The actual LLM provider/model is configured server-side in the VM/profile `config.yaml`. To change speed/quality, route to a different VM/profile or update that VM/profile's model config.
- `X-Hermes-Session-Id` scopes transcript continuity. Use it when continuing a mobile conversation.
- `X-Hermes-Session-Key` scopes stable long-term memory independently from transcript rotation. For mobile, prefer a stable per-user+business key like `agent:main:patty-mobile:<businessId>:<userId>` unless deliberately sharing memory across all users of a business.
- The default `hermes-api-server` platform toolset is broad: it keeps most tools and only drops interactive/user-facing ones. For latency-sensitive mobile, configure a narrow `platform_toolsets.api_server` on the Patty VM/profile.
- If the VM uses OpenRouter, `provider_routing.sort: latency` is the speed knob for first-token routing. It does nothing for direct providers.
- Compression, fallback, auxiliary, provider routing, and toolsets are VM/profile config problems, not mobile app env problems.

## Mobile UI implementation notes

Use this skill for Patty mobile chat UX work even when the change is not routing-specific, because the same native chat surface and worktree discipline apply.

When asked to make Patty mobile UI feel more thematic or playful, keep it restaurant-native but restrained:

- Inspect the existing icon/design system first. `mobile-app/src/components/icons/Iconoir.tsx` is a local SVG wrapper, not proof that icons came from the Iconoir package.
- If the user wants a coherent themed set, prefer a real consistent icon family over one-off bespoke glyphs. `lucide-react-native` is a good fit for Patty mobile because it includes restaurant-adjacent line icons (`Hamburger`, `ConciergeBell`, `ReceiptText`, `Sandwich`, `CookingPot`, `UtensilsCrossed`, `ChefHat`, `Store`) and matches the existing simple stroke style.
- Use food metaphors that clarify the action: `Hamburger` for the top-left menu, `ConciergeBell` for new/fresh conversation, `ReceiptText` for files/invoices. Keep universal actions universal when they are clearer.
- Avoid over-theming every tile or control. The target is food-coded and polished, not cartoon garnish or visual ketchup everywhere.
- For icon-review requests, generate/open a small local HTML preview showing large and actual small sizes so the user can judge legibility before shipping.
- For native mobile UI edits, validate with `npm run typecheck`, `npm run lint`, and `npm test`. Device/Expo validation is ideal when available; if not, say so and provide command evidence.

## Latency triage sequence

1. Confirm the active worktree and the actual Expo server/port before editing. Do not edit duplicate mobile-app copies.
2. Measure the path in pieces:
   - mobile -> Pathway gateway timing
   - gateway auth/body/business-scope timing
   - gateway -> Hermes VM headers timing
   - first upstream content token timing
   - stream completion timing
   - mobile first NDJSON token and first adapter yield timing
3. If direct VM first-content timing is already slow for `Reply with OK only`, the bottleneck is the VM/provider/config, not Expo or Cloudflare.
4. If only resumed chats are slow, suspect session context growth; tune VM compression and consider warnings for resumed sessions with high first-token latency.
5. If first token is fast but UI feels slow on long answers, suspect mobile rendering: avoid reparsing full Markdown on every streamed token; render cheap text while streaming and Markdown after final.

## Recommended VM/profile config shape for mobile

Use a dedicated mobile-oriented Hermes profile/VM where possible:

```yaml
model:
  provider: openrouter   # or another fast server-side provider
  default: <fast-interactive-model>
  context_length: 200000

provider_routing:
  sort: latency          # OpenRouter only
  require_parameters: true

compression:
  enabled: true
  threshold: 0.35
  target_ratio: 0.20
  protect_last_n: 12
  protect_first_n: 0
  hygiene_hard_message_limit: 120

auxiliary:
  compression:
    provider: openrouter
    model: google/gemini-2.5-flash
    timeout: 120
    extra_body:
      provider:
        sort: latency

platform_toolsets:
  api_server:
    - skills
    - memory
    - session_search
    - file
    - code_execution
    - vision
    # Add web or terminal only if Patty actually needs them.
```

Adapt provider/model names to the credentials configured on the VM. Do not cargo-cult OpenRouter settings onto direct providers.

## Route design choices

`/v1/chat/completions` is valid and simple, especially when the Pathway gateway already translates Hermes SSE into mobile NDJSON. Keep it as a fallback/debug path during rollout because it is the proven OpenAI-compatible token-streaming contract.

For mobile UX where the user should be able to leave the app, prefer Hermes native async runs:

`mobile -> Pathway /api/patty/mobile/chat async:true -> Hermes /v1/runs -> run_id -> Pathway run-status proxy -> mobile foreground polling/history reload`

The server run continues even if React Native is backgrounded after submission. Foreground polling is only a convenience; on app focus/resume, reload/remount the active chat so the server-backed transcript pulls in any answer completed while JS timers were suspended.

When using `/v1/runs`, make sure the Hermes API-server code path uses the same cached-agent acquisition/release logic as `/v1/chat/completions`; otherwise async silently reintroduces fresh-agent-per-turn latency.

Consider `/api/sessions/{sessionId}/chat/stream` or `/v1/runs/{runId}/events` for richer lifecycle events (`run.started`, `message.started`, `assistant.delta`, tool events, `run.completed`). This can improve perceived responsiveness and aligns with Hermes session APIs, but requires creating/validating sessions and adapting event parsing.

## Telegram vs mobile perceived latency

When the user asks why Patty mobile feels slower than Telegram, do not reduce the answer to "too many tools." Tools are only one ingredient.

Telegram gateway feels more async because the platform adapter runs message handling in a background task, starts/refreshes typing indicators, can send or edit progress bubbles, and uses `GatewayStreamConsumer` to progressively deliver deltas or interim commentary. The user sees activity before the final model answer exists.

Patty mobile's current `/api/patty/mobile/chat` flow is an HTTP streaming proxy: the foreground fetch remains open while the Pathway gateway calls the Hermes VM and translates upstream SSE into NDJSON. It is streaming, but actual response time is still bounded by the VM/model/agent producing useful output. If direct VM trivial prompts take seconds to first content, the bottleneck is real upstream cook time, not mobile theatrics.

If the user says the app already shows "thinking"/loading, stop recommending more perceived-latency UI first. Focus on actual latency sources: VM/provider first-token time, model choice, prompt/context size, tool schema breadth, session history/compression, and whether the agent is doing unnecessary tool planning/calls.

A critical Hermes-specific latency distinction: the native gateway path (`gateway/run.py`) caches/reuses `AIAgent` instances per session when the runtime signature matches, while the API-server path (`gateway/platforms/api_server.py`) creates a fresh `AIAgent` per request. Patty mobile routed through `/v1/chat/completions` may therefore pay cold agent setup, prompt/tool-schema rebuild, and transcript reload costs on every turn even when `X-Hermes-Session-Id` provides continuity. Treat API-server agent caching as a first-class parity item with Telegram, not just a UX concern.

For this class of complaint, explain/fix in this order:
1. Measure direct VM first-content latency with a trivial prompt. If this is already slow, the core bottleneck is VM/provider/profile, not Expo/Cloudflare.
2. Inspect whether the mobile/API-server path is creating a fresh agent per request; compare with native gateway agent cache. If yes, implement or verify an LRU API-server agent cache keyed by session/config/toolset/system-prompt signature. Apply the same cached-agent helper to both `/v1/chat/completions` and `/v1/runs` — do not leave async runs on the cold `_create_agent` path.
3. Verify mobile sends both identifiers: `X-Hermes-Session-Id` for transcript/cache continuity and `X-Hermes-Session-Key` for durable memory scope. For Patty mobile direct chats, prefer `agent:main:patty-mobile:<businessId>:<userId>`.
4. Enumerate the live VM API-server toolsets/tools from `/v1/toolsets` using the correct server-side API key/header. Do not confuse Hermes skills with runtime tools.
5. Narrow `platform_toolsets.api_server` to reduce schema/planning overhead.
6. Inspect actual session context growth/compression for resumed chats.
7. If the user should not have to keep the app open, route through Hermes `/v1/runs`: return `run_id` immediately, poll through a Pathway-authenticated status route while foregrounded, and rely on Hermes session transcript reload after app close/reopen. Add push notifications separately if required.
8. Only after real latency is addressed, consider lifecycle/status events or `/api/sessions/{sessionId}/chat/stream` for richer async semantics.

Detailed comparison notes live in `references/telegram-ios-and-api-server-latency.md`.

Implementation notes for API-server AIAgent caching and async mobile `/v1/runs` live in `references/api-server-agent-cache-and-async-runs.md`.

## Patty artifact events

The mobile stream may receive artifacts either as proper NDJSON events or embedded in assistant text as a marker:

```text
PATTY_ARTIFACT_EVENT: {"type":"artifact","artifact":{"kind":"markdown","title":"...","content":"..."}}
```

Do not let that marker leak into the user-visible chat. The mobile parser should:

1. Recognize proper NDJSON `{ type: "artifact", artifact: ... }` events.
2. Scan final assistant/output text for `PATTY_ARTIFACT_EVENT:` markers.
3. Parse the following balanced JSON object safely, including nested braces inside strings.
4. Emit a typed artifact event and remove the marker block from final text.
5. For markdown artifacts, render the artifact content before the cleaned assistant follow-up text until a richer card/file renderer exists.
6. Regression-test with a realistic daily sales report marker containing multiline markdown.

PDF/file artifact failure mode: raw `MEDIA:/tmp/...`, `MEDIA:/var/data/...`, local filesystem paths, signed URLs, or "artifact upload service unreachable" prose must not reach mobile chat. If Hermes/Patty produces a local file, the fix belongs in the Hermes Patty artifact-producing side: call `create_artifact(kind="file", title=..., path="/tmp/report.pdf")` so the tool uploads it and returns `PATTY_ARTIFACT_EVENT`. Do not paper over the problem only in mobile rendering, because the phone cannot fetch VM-local paths.

Repo/deploy pitfall: Patty mobile has two different kitchens. `pathway-web/mobile-app` and `my-app/src/app/api/patty/mobile/*` are the mobile client/gateway; `patty/hermes-patty` is the Hermes Patty VM/profile, skills, and `create_artifact` tool. When the user says "patty/ repo" or references `deploy-business.sh`, work in `pathway-intelligence/patty`, not an artifact-looking `pathway-web` PR. For exe.dev deployments, `deploy-business.sh` is intended to run on the business VM where `/srv/patty/doppler-tokens/*` exists; from a laptop use `create-business-vm.sh <business> --skip-create --reuse-tokens --ref <branch>` or SSH to the VM and run `/srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev/deploy-business.sh <business> <ref>`.

See `references/mobile-artifact-events.md` for the compact implementation pattern, and `references/patty-artifact-repo-and-deploy.md` for repo-targeting and exe.dev deploy pitfalls.

## Safe timing logs

Gateway logs may include:
- sessionId, businessId, hasFiles
- message length, attachment count/bytes only
- upstream host only, never full secret-bearing URLs
- auth/context/body/business/upstream headers/first token/done/total timings

Never log bearer tokens, API keys, exe.dev tokens, full prompts, file contents, extracted attachment text, or service keys.

## Async/background runs and agent cache parity

When making Patty mobile background-capable, do not only switch the client from `/v1/chat/completions` to `/v1/runs`. Verify the full class of behavior:

1. Mobile sends `async: true` to the Pathway gateway and receives both `session_id` and `run_id`.
2. Pathway gateway submits Hermes `/v1/runs` with `session_id` plus a stable per-user+business `X-Hermes-Session-Key` (`agent:main:patty-mobile:<businessId>:<userId>`).
3. Hermes `/v1/runs` uses the same cached-agent path as `/v1/chat/completions`; otherwise async runs lose the hot-agent latency win.
4. Mobile polls run status while foregrounded, but also refreshes the active session transcript on app foreground because React Native polling pauses when suspended.
5. Keep synchronous streaming as a fallback/debug path until VM rollout, durable pending-run tracking, focus refresh, and notifications are proven.

Detailed implementation notes: `references/mobile-async-runs-and-api-agent-cache.md`.

## References

- `references/hermes-mobile-routing-latency.md` — session-specific checklist distilled from Hermes docs and Patty mobile latency investigation.
- `references/mobile-async-runs-and-api-agent-cache.md` — implementation notes for Patty mobile async `/v1/runs`, foreground refresh, per-user session keys, and API-server AIAgent cache parity.
- `references/mobile-async-runs-and-agent-cache.md` — implementation notes for async `/v1/runs`, foreground refresh, `X-Hermes-Session-Key`, and API-server AIAgent cache parity.
- `references/api-server-agent-cache.md` — implementation and test pattern for adding/reviewing API-server per-session AIAgent caching.
