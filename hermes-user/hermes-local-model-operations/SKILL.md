---
name: hermes-local-model-operations
description: Use when configuring, troubleshooting, benchmarking, or optimizing Hermes Agent with a local OpenAI-compatible model server such as llama.cpp, Ollama, LM Studio, or Pi Harness. Covers custom provider routing, context-length gates, prompt-prefill bottlenecks, quantization choices, and local-speed tool-surface trimming.
version: 1.0.0
author: Pathway
license: proprietary
platforms: [macos, linux]
metadata:
  hermes:
    tags: [hermes, local-models, llama-cpp, gguf, performance, custom-provider]
---

# Hermes Local Model Operations

## When to use

Use this skill when the user asks why a local Hermes model is slow, wants to switch GGUF quants, configure a local `custom` provider, debug OpenRouter/auth failures while expecting localhost, or compare llama.cpp/Ollama/LM Studio/Pi Harness for Hermes Agent.

## Core principles

1. Separate provider routing, prompt prefill, and decode speed before prescribing fixes.
2. Do not blame quantization when logs show enormous prompt prefill. A 30k-40k Hermes prompt can dominate latency even on a fast quant.
3. For GGUF speed, Q4_K_M is usually the fastest practical quality-preserving choice; Q6_K is typically slower but cleaner; Q8_0 is heavier and rarely worth it for interactive Hermes agent work.
4. Hermes may require a minimum advertised context length; 64K has been observed. Do not set `model.context_length` below the startup gate even if the server can run smaller contexts.
5. Existing Hermes sessions can retain stale model/provider state. After config changes, start a fresh session or use `/model ... --global` deliberately.

## Diagnostic workflow

1. Inspect live config and raw config:
   - `hermes config show`
   - top `model:` block in `~/.hermes/config.yaml`, without printing secrets.
2. Verify local endpoint:
   - `lsof -Pan -iTCP:8080 -sTCP:LISTEN`
   - `curl -sS http://127.0.0.1:8080/v1/models`
3. If Hermes reports a cloud endpoint or 401 while the user expects local, inspect the request dump path printed by Hermes and confirm request URL/model.
4. Read server timing logs:
   - `prompt processing, n_tokens = ...`
   - `prompt eval time = ...`
   - `eval time = ... / ... tokens`
5. Run a direct local OpenAI-compatible chat completion before declaring Hermes fixed.

## Known-good local custom config

```yaml
model:
  default: MODEL_ID_HERE
  provider: custom
  context_length: 64000
  base_url: http://127.0.0.1:8080/v1
  api_mode: chat_completions
```

Prefer `hermes config set` for security-sensitive config:

```bash
hermes config set model.provider custom
hermes config set model.default 'MODEL_ID_HERE'
hermes config set model.base_url 'http://127.0.0.1:8080/v1'
hermes config set model.context_length 64000
hermes config set model.api_mode chat_completions
```

## llama.cpp serving baseline

```bash
llama-server \
  -hf MODEL_ID_HERE \
  -ngl 999 \
  -c 65536 \
  -t 8 \
  --reasoning off \
  --reasoning-budget 0 \
  --host 127.0.0.1 \
  --port 8080
```

For Gemma-family templates, check server logs for `reasoning-budget: activated`. If present during speed testing, disable reasoning as above; hidden thinking can make trivial prompts look slower even after prefill is fixed.

Session-specific troubleshooting detail: see `references/local-gemma-prefill-and-tool-surface.md`.

## Local-speed tool surface trim

If direct local completions are fast but Hermes `hi` still takes minutes, shrink the CLI tool surface. Full Hermes CLI can ship enough tool schemas to make a trivial prompt prefill tens of thousands of tokens.

1. Preserve only mechanical local-coding tools when speed matters:
   - `patch`, `process`, `read_file`, `search_files`, `terminal`, `write_file`.
2. Prefer an explicit invocation for local sessions:
   - `hermes --tui -t file,terminal --ignore-rules`
   - `hermes chat -t file,terminal --ignore-rules`
   - `hermes -t file,terminal --ignore-rules -z "hi"`
3. `--ignore-rules` is a speed tradeoff: it skips AGENTS.md/SOUL.md/.cursorrules/memory/skills injection. Use it for lightweight local chat/debugging, not for repo work where those rules matter.
4. Do not rely on `hermes prompt-size` alone to validate `-t` or config-driven tool trimming; in the observed build it reported the default 39-tool surface even when explicit `-t file,terminal` made the actual one-shot call much faster. Validate with a real one-shot timing and llama.cpp `prompt processing, n_tokens = ...` logs.
5. If editing config, disable heavy/nonessential toolsets under `agent.disabled_toolsets`, not a stray root-level `disabled_toolsets` key; be aware some entrypoints may still require explicit `-t` to take effect.
6. Verify the schema count with `model_tools.get_tool_definitions(enabled_toolsets=['hermes-cli'], disabled_toolsets=...)`, but also verify actual request behavior because CLI entrypoints may pass toolsets explicitly.
7. If `hermes config set agent.disabled_toolsets.0 ...` fails on an empty nested list, use Hermes' own venv plus `utils.atomic_yaml_write` to update only `agent.disabled_toolsets`; avoid broad rewrites and never print secrets.
8. Tell the user this is a local-speed profile tradeoff: web/browser/vision/delegation/memory/skills are intentionally disabled and can be restored when using a cloud model or a task that needs them.

Example lean config:

```yaml
agent:
  disabled_toolsets:
  - browser
  - clarify
  - code_execution
  - computer_use
  - cronjob
  - delegation
  - image_gen
  - memory
  - messaging
  - session_search
  - skills
  - todo
  - tts
  - vision
  - web
  - spotify
```

## Performance interpretation

- Direct tiny local completion in ~2-5s means endpoint/model path is basically healthy.
- Hermes `hi` taking minutes usually means Hermes sent tens of thousands of tokens; check server `prompt processing` lines.
- Pi Harness or another harness only helps if it reduces prompt context, improves prefix-cache reuse, or shrinks tool surface. Judge by `n_tokens` and prompt eval time, not vibes.

## Pitfalls

- `context_length: 8192` may make llama.cpp sensible but fail Hermes startup when 64K minimum is enforced.
- `provider: custom` without correct `base_url` can route unexpectedly to a default cloud endpoint. A 401 from OpenRouter while expecting localhost means provider routing is wrong or session state is stale.
- `hermes config show` and raw config can differ from a running session's slash/model override; start a new session after changes.
- Direct edits to `~/.hermes/config.yaml` may be blocked; prefer `hermes config set` except for narrow list edits through Hermes venv + atomic writer.
- Q6_K is not a speed fix over Q4_K_M.
