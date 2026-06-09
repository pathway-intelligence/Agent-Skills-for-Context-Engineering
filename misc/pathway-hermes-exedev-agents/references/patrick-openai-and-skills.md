# Patrick OpenAI and Skills Notes

Use this when cloning or debugging a Patricia-style Hermes runtime into Patrick or another sibling agent.

## Generated SOUL.md

Do not look for a committed `SOUL.md` in the repo. The wrapper owns the prompt:

- Source of truth: `hermes-<agent>/src/hermes_<agent>/start.py`, usually `build_soul(config)`.
- Runtime write: `(config.hermes_home / "SOUL.md").write_text(build_soul(config), encoding="utf-8")`.
- VM/container path: `/var/data/hermes/SOUL.md`.
- Host-mounted path: `/srv/<agent>/data/hermes/SOUL.md`.

Any manual edit to the runtime `SOUL.md` is ephemeral if startup regenerates it. Patch `build_soul()` instead.

## OpenAI root model gotcha

For Patrick, `openai-api` looked plausible but caused provider/routing confusion, and `openai_chat` was the wrong transport name. The working generated provider block was:

```yaml
model:
  provider: openai
  default: gpt-4o-mini
providers:
  openai:
    name: OpenAI
    base_url: https://api.openai.com/v1
    key_env: OPENAI_API_KEY
    transport: chat_completions
```

Verification command inside the running container:

```bash
/opt/hermes/.venv/bin/hermes chat \
  -q 'reply with exactly: OPENAI_OK' \
  --provider openai \
  --model gpt-4o-mini \
  -Q
```

Expected output includes exactly `OPENAI_OK`. If OpenAI returns `Encrypted content is not supported with this model`, the runtime is still using the wrong OpenAI transport/path; fix the custom provider transport to `chat_completions`.

## Skills and tool access

Patrick-style Slack runtimes can have the core tools and builtin skills enabled without copying the current user's whole local skill library.

Observed working shape:

```yaml
toolsets:
- all
platform_toolsets:
  slack:
  - hermes-slack
  - skills
```

`hermes-slack` resolves to practical coding tools such as terminal, file read/write/search/patch, browser automation, web search, delegation, session search, and skill tools. The `skills` toolset adds `skills_list`, `skill_view`, and `skill_manage`.

Important distinction:

- Builtin Hermes skills are available from the base image/installation.
- Local bundled skills can be added by the wrapper, e.g. `patrick-coding-worker`.
- The user's private/custom profile skills are not automatically present. Copy/install/bundle any Pathway-specific or user-specific skills that the sibling agent should know.

To verify inside the container:

```bash
/opt/hermes/.venv/bin/hermes skills list | head -80
```

If the agent should always load relevant skills before coding, put that rule explicitly in `build_soul()`. Having the skills installed is not the same as teaching the persona to consult them proactively.
