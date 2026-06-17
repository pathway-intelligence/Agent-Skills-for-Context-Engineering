# Local Gemma 12B / llama.cpp Hermes troubleshooting note

Session-derived details worth reusing:

- A local llama.cpp server can be healthy while Hermes is slow. Direct `/v1/chat/completions` returned in ~2.6s, but Hermes `hi` still triggered ~39.5k prompt tokens and ~219s prompt eval.
- The decisive evidence is in llama.cpp logs: `prompt processing, n_tokens = ...`, `prompt eval time = ...`, and decode t/s. In this case decode was ~11-15 t/s; prefill was the problem.
- Hermes startup rejected `context_length: 8192` because the current build required at least 64K. Set `model.context_length: 64000` and serve llama.cpp with `-c 65536` when using this build.
- A Hermes request dump showing `https://openrouter.ai/api/v1/chat/completions` while `provider: custom` is expected means stale session/config/base_url routing. Fix `model.provider`, `model.base_url`, `model.default`, `model.context_length`, and `model.api_mode`, then start a fresh session.
- The local-speed fix after endpoint routing is tool-surface reduction. Trimming `agent.disabled_toolsets` can reduce the computed hermes-cli schema set to 6 tools (`patch`, `process`, `read_file`, `search_files`, `terminal`, `write_file`), but some CLI paths may not honor config-only trimming. Prefer explicit local invocations such as `hermes --tui -t file,terminal --ignore-rules` or `hermes chat -t file,terminal --ignore-rules`.
- `hermes prompt-size` was misleading in this build: it still reported the default 39 tools even when explicit `-t file,terminal` made an actual one-shot return much faster. Treat `prompt-size` as a rough diagnostic; confirm with real request timing and llama.cpp `prompt processing, n_tokens = ...` logs.
- `--ignore-rules` materially reduces fixed prompt injection by skipping repo rules/memory/skills; it is appropriate for lightweight local model smoke tests and quick chat, but not for repo tasks that need AGENTS.md/CLAUDE.md constraints.
- llama.cpp Gemma templates may auto-enable thinking (`reasoning-budget: activated`). For local responsiveness, restart `llama-server` with `--reasoning off --reasoning-budget 0` and verify logs stop spending tokens on hidden reasoning.
- `hermes config set` can set scalar model fields safely, but failed to append into an empty nested `agent.disabled_toolsets` list. Use Hermes venv Python with `utils.atomic_yaml_write` for that narrow list edit if needed.
