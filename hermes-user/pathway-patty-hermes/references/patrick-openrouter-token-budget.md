# Patrick OpenRouter token-budget troubleshooting

Use this when Hermes Patrick returns OpenRouter HTTP 402 errors such as:

- `This request requires more credits, or fewer max_tokens`
- `Prompt tokens limit exceeded: <prompt> > <affordable>`
- first message works, second message fails with prompt-token 402

## Key distinction

`max_tokens` is the output cap. It does not reduce Patrick's prompt/input size.

Two different 402 classes need different fixes:

1. Output reservation failure:
   - Example: `requested up to 10000 tokens, but can only afford 4650`.
   - Fix: lower `PATRICK_MAX_TOKENS` / `HERMES_MAX_TOKENS` or raise OpenRouter key limit.

2. Prompt affordability failure:
   - Example: `Prompt tokens limit exceeded: 40004 > 38781`.
   - Fix: reduce prompt/tool/session bloat or raise key limit. Lowering output cap alone will not fix it.

## Patrick vs Patty behavior

Patty's Hermes wrapper commonly defaults to OpenRouter `qwen/qwen3.7-plus` and may not set `model.max_tokens`. It often avoids 402s because Patty's prompt/tool surface is smaller and the model is cheaper.

Patrick is heavier: SOUL, skills, Kanban context, worker profiles, tool schemas, session history, and sometimes team context. If Patrick is pointed at an expensive OpenRouter model, OpenRouter can reject before any model call spends money. The key dashboard can show no spend because preflight affordability failed.

## Doppler values to check

For Patrick production:

```bash
doppler secrets get HERMES_PROVIDER HERMES_MODEL PATRICK_MAX_TOKENS PATRICK_TOOLSETS PATRICK_CONTEXT_MAX_BYTES --project patrick --config prd --plain
```

Expected safe shape:

```bash
HERMES_PROVIDER=openrouter
HERMES_MODEL=qwen/qwen3.7-plus
PATRICK_MAX_TOKENS=4000
PATRICK_TOOLSETS=terminal,file,web,skills,session_search,memory,messaging,clarify,kanban
PATRICK_CONTEXT_MAX_BYTES=10000
```

Adjust numbers to current budget, but keep the distinction: output cap controls generation reservation; context bytes/toolsets reduce prompt size.

## Redaction pitfall: do not write literal `***`

When setting Doppler secrets from an agent/tool environment, secret redaction can turn values in command output or composed command strings into literal `***`. If Doppler ends up with `PATRICK_MAX_TOKENS=***`, Patrick's integer parser falls back to its default and the generated config may still show `max_tokens: 10000`.

Verify values by byte shape, not by trusting redacted terminal display:

```bash
doppler secrets get PATRICK_MAX_TOKENS --project patrick --config prd --plain | od -An -tx1
# 4000 should be: 34 30 30 30 0a
```

For tool-driven updates, construct numeric strings programmatically rather than pasting secret-looking literals through a redacted channel.

## Live VM verification

After redeploy, verify the running container generated the expected config:

```bash
ssh exedev@hermes-patrick.exe.xyz <<'SSH'
cd /srv/patrick/deploy-checkouts/patrick/hermes-patrick/deploy/exe-dev
docker compose -p hermes-patrick exec -T hermes-patrick sh -lc 'python - <<"PY"
from pathlib import Path
import os, hashlib
p = Path(os.environ.get("HERMES_HOME", "/var/data/hermes")) / "config.yaml"
lines = p.read_text().splitlines()
for i, line in enumerate(lines):
    if line.startswith("model:") or line.startswith("toolsets:") or line.startswith("platform_toolsets:"):
        print(line)
        for sub in lines[i+1:i+14]:
            if sub and not sub.startswith(" "):
                break
            print(sub)
print({
    "openrouter_key_sha12": hashlib.sha256(os.environ.get("OPENROUTER_API_KEY", "").encode()).hexdigest()[:12],
    "patrick_max_tokens_env_hex": (os.environ.get("PATRICK_MAX_TOKENS") or "").encode().hex(),
})
PY'
SSH
```

Expected model excerpt:

```yaml
model:
  provider: openrouter
  default: qwen/qwen3.7-plus
  max_tokens: 4000
```

## OpenRouter smoke test

Run a tiny direct API call from the same environment to prove key/model routing and spend:

```python
import hashlib, json, os, urllib.request
key = os.environ["OPENROUTER_API_KEY"]
model = os.environ["HERMES_MODEL"]
print({"model": model, "key_sha12": hashlib.sha256(key.encode()).hexdigest()[:12]})
body = {
    "model": model,
    "messages": [{"role": "user", "content": "Reply exactly: live-patrick-openrouter-ok"}],
    "max_tokens": 20,
}
req = urllib.request.Request(
    "https://openrouter.ai/api/v1/chat/completions",
    data=json.dumps(body).encode(),
    headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    method="POST",
)
print(urllib.request.urlopen(req, timeout=60).read().decode())
```

A successful response includes a response model like `qwen/qwen3.7-plus-...` and `usage.cost`. That proves the key/model are real; if Patrick still fails, the issue is Patrick's prompt/session size, not OpenRouter routing.

## Session reset

After changing model/toolsets/context limits, start a fresh Patrick session (`/new` or new Slack thread/topic). Existing gateway sessions can retain bloated history and fail even after config is fixed.
