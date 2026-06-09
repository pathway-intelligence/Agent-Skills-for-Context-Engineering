# Patrick OpenRouter/Doppler Output Cap

Use this when Hermes Patrick hits OpenRouter 402 errors like:

```text
This request requires more credits, or fewer max_tokens. You requested up to 32768 tokens, but can only afford 10537.
```

## Diagnosis

This means OpenRouter routing/auth is working. The problem is the requested output cap (`max_tokens`), not the model/provider name.

OpenRouter checks affordability up front against the configured `max_tokens`. Large caps such as `32768` or `65536` can fail even when the model would probably answer shorter.

Distinguish:

- context window: how much prompt/history/tool context the model can read
- `max_tokens`: maximum output reserved for one response

## Correct Patrick config

Doppler should contain, usually in project `patrick`, config `prd`:

```bash
HERMES_PROVIDER=openrouter
HERMES_MODEL=anthropic/claude-sonnet-4.6   # example; do not prefix with openrouter/
OPENROUTER_API_KEY=...
PATRICK_MAX_TOKENS=10000
```

Patrick wrapper code must write this into generated Hermes config:

```yaml
model:
  provider: openrouter
  default: anthropic/claude-sonnet-4.6
  max_tokens: 10000
```

Prefer env precedence:

1. `PATRICK_MAX_TOKENS`
2. `HERMES_MAX_TOKENS`
3. default `10000`

Also include `PATRICK_MAX_TOKENS` and `HERMES_MAX_TOKENS` in Patrick env passthrough so spawned Hermes sees the same pantry.

## Values

- `8000`: safest if credits are low.
- `10000`: good default for Patrick under modest OpenRouter key limits.
- `12000`–`16000`: use if outputs truncate and the key can afford it.
- `32768`/`65536`: avoid as a default unless the key budget is deliberately high.

## How to tell 10k is too low

Raise the cap only if you see evidence of truncation:

- answer stops mid-sentence or code/JSON block is incomplete
- logs/finish reason mention `length`, `max_tokens`, `max_output_tokens`, or `truncated`
- Hermes repeatedly continues a single response because it hit the cap
- task output is incomplete but no OpenRouter 402 appears

If 402 still appears at 10k, do not keep raising. Lower to 8000 or increase the OpenRouter key limit/credits.

## Verification

Local wrapper smoke:

```bash
PYTHONPATH=hermes-patrick/src \
PATRICK_TEAM_ID=pathway \
HERMES_PROVIDER=openrouter \
HERMES_MODEL=anthropic/claude-sonnet-4.6 \
./hermes-patrick/.venv/bin/python - <<'PY'
from hermes_patrick.config import service_config
from hermes_patrick.start import build_config_yaml
cfg = service_config()
assert cfg.hermes_max_tokens == 10000
text = build_config_yaml(cfg, role="patrick")
assert "max_tokens: 10000" in text
print("ok")
PY
```

Doppler check without exposing secrets:

```bash
doppler secrets get PATRICK_MAX_TOKENS --project patrick --config prd --plain
```

After deploy/restart, inspect generated runtime `config.yaml` on the VM/container and confirm `model.max_tokens: 10000`.
