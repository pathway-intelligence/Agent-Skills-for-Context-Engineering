# exe.dev Hermes persona runtime pattern

Use this when cloning a Hermes-native persona runtime (for example `hermes-patricia` to `hermes-patrick`) onto an exe.dev VM.

## Runtime shape

- Keep the product wrapper thin: Docker image from `nousresearch/hermes-agent:latest`, a small Python startup wrapper, generated `config.yaml`, generated `.env`, generated `SOUL.md`, and `hermes gateway run`.
- Use a separate directory per persona, e.g. `hermes-patrick/`, with its own Python package name (`hermes_patrick`), deploy script, compose files, workflow, health service label, and persona SOUL text.
- Persist state outside the container:
  - `/srv/<agent>/data/hermes` to `/var/data/hermes`
  - `/srv/<agent>/workspace` to `/workspace`
  - `/srv/<agent>/env/<agent>.env` for manual env mode.
- Bind health locally on the VM (`127.0.0.1:8080`) and keep Hermes API server internal (`127.0.0.1:8765`).

## Rename checklist

When cloning one persona to another, rename all of these together:

- Directory: `hermes-old` to `hermes-new`
- Python package: `hermes_old` to `hermes_new`
- Docker image/service: `pathway/hermes-new:local`, `hermes-new`
- Deploy script: `deploy-new.sh`
- Workflow: `.github/workflows/deploy-hermes-new.yml`
- VM app root: `/srv/new`
- Env file: `/srv/new/env/new.env`
- Host: `<vm-host>` in workflow `ssh-keyscan` and `ssh`
- Env prefixes: `OLD_` to `NEW_`
- Honcho defaults: peer/workspace should default to the new agent name, not the copied one.
- MCP stdio command package path, e.g. `python -m hermes_new.granola_mcp_server`.
- SOUL/persona text. Do not leave old aliases/backstory in the new agent.

It is acceptable for a git fallback repo URL to still point at the original monorepo if the new runtime lives in that same repo. Do not rewrite it to a nonexistent repo.

## Manual env mode before Doppler

If Doppler is not available, do not block deployment on a missing Doppler token. Add a deploy flag such as `PATRICK_SKIP_DOPPLER` set to `1`.

With that flag, the VM script should:

1. Require an existing manual env file, e.g. `/srv/patrick/env/patrick.env`.
2. Validate required keys against that file.
3. Skip writing over the env file.
4. Continue compose build/restart/health checks.

Recommended VM bootstrap:

```bash
mkdir -p /srv/patrick/env /srv/patrick/data/hermes /srv/patrick/workspace
install -m 600 /dev/null /srv/patrick/env/patrick.env
nano /srv/patrick/env/patrick.env
```

When Doppler is later ready, add `/srv/patrick/doppler-tokens/prd.token` and switch the workflow/script default back to Doppler mode.

## Keep required env minimal

Do not require optional integrations just because the source persona used them. For a Slack plus OpenRouter-only runtime, required env can be as small as these variable names:

- `PATRICK_TEAM_ID`
- `OPENROUTER_API_KEY`
- `SLACK_APP_TOKEN`
- `SLACK_BOT_TOKEN`

Disable optional MCPs explicitly when keys are absent:

- `PATRICK_GRANOLA_MCP_ENABLED` should be false.
- `PATRICK_LINEAR_MCP_ENABLED` should be false.
- `HERMES_MEMORY_PROVIDER` can be blank for local memory.

Honcho/Granola/Linear/Telegram/OpenAI media keys should be optional unless the user actually wants those channels/tools now. A missing Honcho key should not block local-memory operation.

## Explain team envs plainly

Users often ask what the persona-scope envs mean. Explain them as generated-SOUL/runtime scoping, not mystery credentials:

- `<AGENT>_TEAM_ID`: stable deployment slug, e.g. `pathway`.
- `<AGENT>_TEAM_NAME`: human-readable name in SOUL/team context.
- `<AGENT>_WORKSPACE`: memory/session namespace; keep distinct from other agents to avoid contamination.
- `<AGENT>_ALLOWED_USERS`: text included in SOUL/team context; Slack enforcement is controlled separately by Slack envs.
- `<AGENT>_TIMEZONE`: default timezone for date/scheduling assumptions.
- `<AGENT>_CONTEXT_PATH`: optional file inside `/workspace`; if present, appended to SOUL.

## Slack setup artifact

For Slack Socket Mode, provide a copyable manifest file under the runtime directory (for example `hermes-patrick/slack-app-manifest.yaml`) instead of only pasting YAML in chat. The user can copy it into Slack's “Create from manifest” flow.

Minimum Slack variable names:

- `SLACK_BOT_TOKEN`: Bot User OAuth token from installing the Slack app.
- `SLACK_APP_TOKEN`: app-level token with `connections:write` for Socket Mode.
- `SLACK_ALLOW_ALL_USERS`: can be true for broad workspace access during setup.
- `SLACK_REQUIRE_MENTION`: usually true for channels.

Slack scope pitfall:

- `files:write` is a **Bot Token Scope**, not an app-level token scope. Users will not find it under App-Level Tokens.
- Generated images/files sent by Hermes Slack use `files_upload_v2` / `files.getUploadURLExternal`; if uploads fail with `missing_scope` and `needed: files:write`, add `files:write` under OAuth & Permissions -> Bot Token Scopes, reinstall the Slack app, and update the `xoxb-...` token if Slack rotates it.
- The repo manifest requesting `files:write` does not grant the live app permission until Slack approves it via reinstall.

## OpenAI root + media provider pitfall

When using OpenAI for the persona's root model through a custom provider block, define an explicit provider entry rather than relying on a guessed built-in slug:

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

If Hermes sends the request through the wrong OpenAI path, OpenAI may reject with `Encrypted content is not supported with this model.` Switching the custom provider transport to `chat_completions` fixes that class of failure for normal chat-completions models.

For OpenAI media, set image/TTS/STT separately and verify an actual `hermes chat -q ... --provider openai --model ...` smoke test inside the container before declaring the deployment cooked.

## Coding-worker / PR-ready persona checklist

For a persona expected to handle coding tasks and open PRs from Slack:

- Install `gh` in the Docker image; do not assume the base Hermes image includes it.
- Pass through `GITHUB_TOKEN` and `GH_TOKEN` into the generated Hermes `.env`.
- Pass through git author/committer identity (`GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL`, `GIT_COMMITTER_NAME`, `GIT_COMMITTER_EMAIL`) or configure git in the repo.
- Mount a writable workspace and clone the target repo there; `/workspace` being an empty directory is not enough.
- Prefer a specific terminal cwd such as `/workspace/patricia` once the repo is cloned.
- Beware Docker Compose interpolation: variables in `env_file` are not available for `${...}` interpolation in the same compose file. If `environment: HERMES_TERMINAL_CWD: ${HERMES_TERMINAL_CWD:-/workspace}` is present, it may force the default even though the env file contains a repo cwd. Either export the variable before compose or avoid overriding it in `environment` so the env file value reaches the wrapper.
- Add SOUL/skill instructions that force the agent to load the coding workflow skill, inspect before editing, run tests/builds, browser-verify UI work, push a branch, run `gh pr create`, and verify the PR URL before claiming success.

### Bundled coding skills for PR workers

For a coding-focused persona, do not rely only on whatever skills happen to ship in the base Hermes image. Bundle the class-level coding skills that define the desired workflow into the persona repo and copy them into `HERMES_HOME/skills` on startup. A practical baseline:

- persona-specific worker skill, e.g. `patrick-coding-worker`
- `github-pr-workflow`, `github-code-review`, `github-auth`, `github-issues`, `github-repo-management`, `codebase-inspection`
- `systematic-debugging`, `test-driven-development`, `requesting-code-review`, `writing-plans`, `plan`, `spike`, `subagent-driven-development`
- framework/repo convention skills such as `nextjs-app-conventions`
- optional debugger/agent skills: `node-inspect-debugger`, `python-debugpy`, `dogfood`, `codex`, `claude-code`, `opencode`, `hermes-agent`

Startup bootstrap should refresh bundled skills, not skip existing destination files forever. If the copy loop does `if destination_file.exists(): continue`, updates to the persona worker skill or bundled coding skills will never reach the live `HERMES_HOME` after the first deploy. Use `copytree(..., dirs_exist_ok=True)` so repo-bundled skill updates propagate on restart/deploy, while still avoiding destructive deletion of user-created extra skills.

## Verification

Before reporting success:

```bash
bash -n hermes-new/deploy/exe-dev/deploy-new.sh
PYTHONPATH=hermes-new/src python -m compileall -q hermes-new/src
PYTHONPATH=hermes-new/src NEW_TEAM_ID=pathway python - <<'PY'
from hermes_new.config import service_config
from hermes_new.start import build_soul, build_dotenv
c = service_config(require_team_scope=True)
assert 'You are NewAgent' in build_soul(c)
assert 'HERMES_HOME=' in build_dotenv(c)
print('config build ok')
PY
```

Use a venv for Python commands in repos that require it.
