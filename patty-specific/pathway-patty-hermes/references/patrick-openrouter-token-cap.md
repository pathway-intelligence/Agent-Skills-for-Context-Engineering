# Patrick OpenRouter output-token cap

Use this when Patrick starts returning OpenRouter 402 errors like:

```text
This request requires more credits, or fewer max_tokens. You requested up to 32768 tokens, but can only afford 10537.
```

## Root cause

OpenRouter is not saying Patrick has too little context. It is preflight-pricing the requested OUTPUT cap (`max_tokens`). If Patrick does not write `model.max_tokens` into Hermes config, Hermes/OpenRouter may use the selected model's native output ceiling, often 32768 or 65536. That huge possible output reservation can exceed the OpenRouter key's remaining credit/key limit even when the actual reply would be short.

Patty often avoids this because the Hermes Patty wrapper defaults to OpenRouter `qwen/qwen3.7-plus` and does not appear to trigger the same giant output reservation. Patrick can fail more often because his prompt/skill/Kanban context is heavier and he may be configured through Doppler to use Claude/Sonnet-class OpenRouter models whose default output caps are large.

## Durable fix

Patrick should support and write an explicit output cap:

```yaml
model:
  provider: openrouter
  default: <model>
  max_tokens: 10000
```

Recommended env source of truth:

```bash
PATRICK_MAX_TOKENS=10000
# fallback if wrapper supports it:
HERMES_MAX_TOKENS=10000
```

The wrapper should prefer `PATRICK_MAX_TOKENS`, then `HERMES_MAX_TOKENS`, then default to `10000`.

In Doppler, set it on Patrick's production config, e.g.:

```bash
doppler secrets set PATRICK_MAX_TOKENS=10000 --project patrick --config prd
```

If this is only a Doppler change, trigger the Patrick deploy workflow manually because Doppler changes alone do not create a GitHub push:

```bash
gh workflow run deploy-hermes-patrick.yml --ref new-hire/patrick
gh run list --workflow deploy-hermes-patrick.yml --branch new-hire/patrick --limit 5
```

## How to tell 10k is not enough

Raise the cap only if evidence shows truncation, not because 10k "feels low".

Signals that `max_tokens` is too low:

- answer stops mid-sentence or mid-code-block
- generated JSON/markdown/code is incomplete
- logs show finish reason like `length`, `max_tokens`, `max_output_tokens`, or `truncated`
- Hermes repeatedly continues the same answer due to truncation

If those happen, try `12000` or `16000` after confirming the OpenRouter key can afford it.

Signals that this is still a credit/key-limit problem:

- OpenRouter 402 persists at `10000`
- error says requested cap is still above affordable tokens

Then top up/raise the OpenRouter key limit, switch to a cheaper model, or lower to `8000`.

## Config gotchas

Use clean OpenRouter model/provider shape:

```bash
HERMES_PROVIDER=openrouter
HERMES_MODEL=anthropic/claude-sonnet-4.6
OPENROUTER_API_KEY=...
```

Avoid double-prefix soup like `HERMES_MODEL=openrouter/anthropic/...` when `HERMES_PROVIDER=openrouter` is already set.

Do not confuse this with context length. `max_tokens` is the output cap for one response; context window is how much prompt/history/tools the model can read.
