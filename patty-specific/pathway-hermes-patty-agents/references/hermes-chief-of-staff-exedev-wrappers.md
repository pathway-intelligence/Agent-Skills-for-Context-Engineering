# Hermes chief-of-staff wrapper pattern (Patricia / Patrick)

Use this when cloning or modifying a standalone Hermes persona runtime in the Patricia repo (for example `hermes-patricia` -> `hermes-patrick`). This is different from the per-business Render Patty agents: these are Dockerized Hermes Gateway wrappers deployed to exe.dev VMs.

## Runtime shape

- Directory pattern: `hermes-<agent>/`
- Python package: `src/hermes_<agent>/`
- Docker base image: `nousresearch/hermes-agent:latest`
- Entrypoint: `python -m hermes_<agent>.start`
- Startup wrapper writes generated Hermes files under `HERMES_HOME`:
  - `config.yaml`
  - `.env`
  - `SOUL.md`
  - optional `honcho.json`
- Docker volumes on VM:
  - `/srv/<agent>/data/hermes` -> `/var/data/hermes`
  - `/srv/<agent>/workspace` -> `/workspace`
- Health server binds container port `8080`, host only `127.0.0.1:<port>`.
- Hermes API server stays internal at `127.0.0.1:8765`.
- Dashboard service usually binds VM-local `127.0.0.1:9119`; when opening a local SSH forward, use an alternate local port such as `9120` if the operator already has a local Hermes dashboard on `9119`. Example: `ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes -N -L 127.0.0.1:9120:127.0.0.1:9119 exedev@hermes-patrick.exe.xyz`, then open `http://127.0.0.1:9120`.

## Clone checklist

From repo root:

```bash
cp -R hermes-patricia hermes-<agent>
mv hermes-<agent>/src/hermes_patricia hermes-<agent>/src/hermes_<agent>
mv hermes-<agent>/deploy/exe-dev/deploy-patricia.sh \
  hermes-<agent>/deploy/exe-dev/deploy-<agent>.sh
cp .github/workflows/deploy-hermes-patricia.yml \
  .github/workflows/deploy-hermes-<agent>.yml
```

Then rename carefully:

- `hermes-patricia` -> `hermes-<agent>`
- `hermes_patricia` -> `hermes_<agent>`
- `PATRICIA_` -> `<AGENT>_`
- `/srv/patricia` -> `/srv/<agent>`
- `patricia.env` -> `<agent>.env`
- service/image names to `hermes-<agent>`
- health `service` string to `hermes-<agent>`
- workflow SSH host to the actual VM hostname
- SOUL/persona text in `start.py::build_soul()`
- Honcho defaults (`HONCHO_PEER_NAME`, `HONCHO_AI_PEER`) to `<agent>`
- workspace default to `<agent>-{team_slug}`

Leave the repo URL alone if the new agent still lives in the same GitHub repo. Do not invent a new repo URL.

## Minimal model-provider + Slack setup

Do not blindly require Anthropic, Doppler, Linear, Granola, Telegram, or Honcho just because Patricia had them. The minimal Slack agent needs one working model provider plus Slack Socket Mode.

OpenRouter variant:

```env
<AGENT>_TEAM_ID=pathway
HERMES_PROVIDER=openrouter
HERMES_MODEL=qwen/qwen3.7-plus
HERMES_TOOLSETS=all
HERMES_MEMORY_PROVIDER=
OPENROUTER_API_KEY=...
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...
SLACK_ALLOW_ALL_USERS=true
SLACK_REQUIRE_MENTION=true
SLACK_REPLY_TO_MODE=first
SLACK_REPLY_IN_THREAD=true
<AGENT>_GRANOLA_MCP_ENABLED=false
<AGENT>_LINEAR_MCP_ENABLED=false
```

OpenAI variant:

```env
<AGENT>_TEAM_ID=pathway
HERMES_PROVIDER=openai
HERMES_MODEL=gpt-4o-mini
HERMES_TOOLSETS=all
HERMES_MEMORY_PROVIDER=
OPENAI_API_KEY=...
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...
SLACK_ALLOW_ALL_USERS=true
SLACK_REQUIRE_MENTION=true
SLACK_REPLY_TO_MODE=first
SLACK_REPLY_IN_THREAD=true
<AGENT>_GRANOLA_MCP_ENABLED=false
<AGENT>_LINEAR_MCP_ENABLED=false
```

For OpenAI, do not assume a built-in `openai-api` provider is enough. In the wrapper-generated `config.yaml`, define a custom provider named `openai` and force chat completions transport:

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

The wrong transport can look superficially close but fail at runtime with OpenAI errors like `Encrypted content is not supported with this model`. The fix is `transport: chat_completions`, then verify with a real container-side Hermes call, not just health checks:

```bash
docker exec hermes-<agent>-hermes-<agent>-1 sh -lc \
  "/opt/hermes/.venv/bin/hermes chat -q 'reply with exactly: OPENAI_OK' --provider openai --model gpt-4o-mini -Q"
```

Expected output includes `OPENAI_OK`.

Deploy script `required_env` should match reality. For minimal provider + Slack, require only:

- `<AGENT>_TEAM_ID`
- exactly one model provider key, e.g. `OPENROUTER_API_KEY` or `OPENAI_API_KEY`
- `SLACK_APP_TOKEN`
- `SLACK_BOT_TOKEN`

Make Honcho warning-only unless durable Honcho memory is explicitly enabled. Make Granola/Linear optional and disabled by default until keys exist.

## Manual env mode before Doppler

For Patrick on exe.dev, the manual env source of truth is `/srv/patrick/env/patrick.env` on the VM. Add operator-provided secrets there, not in Slack/chat and not by hand-editing generated runtime files under `/srv/patrick/data/hermes`. After changing it, redeploy or recreate the service so `start.py` regenerates `/var/data/hermes/.env` and profile `.env` files.

Critical pass-through pitfall: a variable in `/srv/patrick/env/patrick.env` is not automatically visible to Patrick's Hermes tools/workers unless the wrapper includes it in `ENV_PASSTHROUGH` in `src/hermes_patrick/start.py` and `build_dotenv()` writes it to generated runtime env files. When granting product data access, add and verify pass-through for:

```python
"SUPABASE_URL",
"SUPABASE_SERVICE_ROLE_KEY",
"PATTY_DATABASE_URL",
```

Recommended Patrick product-data env block:

```env
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_SERVICE_ROLE_KEY=...
PATTY_DATABASE_URL=postgresql://...
```

Do not give frontend/app-only vars such as `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `VITE_*`, `PATRICIA_API_KEY`, or challenge-specific keys to Patrick unless a concrete tool requires them. For verification, source the generated Hermes env inside the container, not just `docker exec env`:

```bash
docker exec -it hermes-patrick-hermes-patrick-1 sh -lc '
set -a
. /var/data/hermes/.env
set +a
python - <<PY
import os
for k in ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "PATTY_DATABASE_URL"]:
    print(k, bool(os.getenv(k)))
PY
'
```

If Patapops also need DB/product access, repeat against `/var/data/hermes/profiles/<profile>/.env` for `patapop-1`, `patapop-2`, `patapop-3`, and `patapop-reviewer`.

If the user does not have Doppler access, add `PATRICK_SKIP_DOPPLER`/`<AGENT>_SKIP_DOPPLER` style support to the deploy script:

- When skip flag is `1`, use existing `/srv/<agent>/env/<agent>.env`.
- Do not require `/srv/<agent>/doppler-tokens/prd.token`.
- Still validate the manual env file before deploy.
- Workflow can default the skip flag to `1` until Doppler is ready.

VM setup:

```bash
mkdir -p /srv/<agent>/env /srv/<agent>/data/hermes /srv/<agent>/workspace
install -m 600 /dev/null /srv/<agent>/env/<agent>.env
nano /srv/<agent>/env/<agent>.env
```

Manual deploy:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@<agent-vm-host> \
  '<AGENT>_SKIP_DOPPLER=1 bash -s -- origin/<branch-or-main>' \
  < hermes-<agent>/deploy/exe-dev/deploy-<agent>.sh
```

## Patrick env/secrets pantry

For Patrick on exe.dev, `/srv/patrick/env/patrick.env` is the manual-env source of truth. The wrapper generates runtime Hermes env files under `/var/data/hermes/.env` and `/var/data/hermes/profiles/<profile>/.env`; verify those generated files, not only `docker exec env`.

Recommended minimal env groups:

```env
PATRICK_TEAM_ID=pathway
PATRICK_TEAM_NAME=Pathway
PATRICK_TIMEZONE=America/New_York

OPENAI_API_KEY=...
HERMES_PROVIDER=openai
HERMES_MODEL=gpt-4o-mini

SLACK_APP_TOKEN=xapp-...
SLACK_BOT_TOKEN=xoxb-...
SLACK_REQUIRE_MENTION=true
SLACK_STRICT_MENTION=true
SLACK_REPLY_TO_MODE=first
SLACK_REPLY_IN_THREAD=true
```

For staging Supabase/Product data access:

```env
SUPABASE_URL=https://<staging-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<staging-service-role-key>
```

`SUPABASE_SERVICE_ROLE_KEY` is not read-only; it bypasses RLS and can write. It is acceptable for staging if the user explicitly accepts that. For hard read-only, use a read-only Postgres role and provide only a read-only DB URL.

`PATTY_DATABASE_URL` is the direct Postgres connection URI for the Supabase project; it is not a separate Patty-created resource. If the existing env name is `SUPABASE_DB_URL`, duplicate the exact value into `PATTY_DATABASE_URL` because plain env files may not expand `${SUPABASE_DB_URL}` reliably:

```env
SUPABASE_DB_URL=postgresql://...
PATTY_DATABASE_URL=postgresql://...
```

Important wrapper pitfall: adding vars to `/srv/patrick/env/patrick.env` is not enough unless `src/hermes_patrick/start.py::ENV_PASSTHROUGH` includes them. For Patrick DB/Supabase access, ensure these are passed through into generated Hermes env files:

```python
"SUPABASE_URL",
"SUPABASE_SERVICE_ROLE_KEY",
"SUPABASE_DB_URL",
"PATTY_DATABASE_URL",
```

For GitHub coding/PR work, prefer GitHub App credentials plus generated askpass/gh config rather than static PATs:

```env
GITHUB_APP_ID=...
GITHUB_APP_INSTALLATION_ID=...
GITHUB_APP_PRIVATE_KEY_PATH=/run/patrick-env/github-app-private-key.pem
GIT_AUTHOR_NAME=Patrick
GIT_AUTHOR_EMAIL=patrick@workwithpathway.com
GIT_COMMITTER_NAME=Patrick
GIT_COMMITTER_EMAIL=patrick@workwithpathway.com
```

For Linear:

```env
LINEAR_API_KEY=...
PATRICK_LINEAR_MCP_ENABLED=true
LINEAR_MCP_URL=https://mcp.linear.app/mcp
```

Do not put frontend/challenge-only app envs into Patrick unless a task explicitly needs them: `NEXT_PUBLIC_*`, `VITE_*`, `PATRICIA_API_KEY`, `ANTHROPIC_TEXT_GAME_API_KEY`.

After env changes, redeploy or recreate containers, then verify by sourcing generated envs in-container:

```bash
docker exec hermes-patrick-hermes-patrick-1 sh -lc '
set -a
. /var/data/hermes/.env
set +a
python - <<"PY"
import os
for k in ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_DB_URL", "PATTY_DATABASE_URL"]:
    print(k, bool(os.getenv(k)))
PY
'
```

## Dashboard SSH tunnel

Patrick's dashboard is VM-local on remote port `9119`. To view it locally, use an SSH local port forward:

```bash
ssh -i ~/.ssh/id_exe \
  -o IdentitiesOnly=yes \
  -o ServerAliveInterval=30 \
  -o ExitOnForwardFailure=yes \
  -N \
  -L 127.0.0.1:9120:127.0.0.1:9119 \
  exedev@hermes-patrick.exe.xyz
```

Open `http://127.0.0.1:9120`. Anyone with SSH authorization to the VM can create the same tunnel with their own key. Treat dashboard access as admin/operator access: it can expose shared Patrick/Patapop sessions, Kanban state, logs, and runtime artifacts. It is appropriate for internal Patrick/Patricia operators, not as a tenant/user privacy boundary for customer Patty agents.

## Slack manifest and reply control

For Slack Socket Mode, produce a copyable manifest file such as `hermes-<agent>/slack-app-manifest.yaml`. Include bot user, Socket Mode, bot events, and scopes:

- app-level token scope: `connections:write` -> `SLACK_APP_TOKEN=xapp-...`
- bot token -> `SLACK_BOT_TOKEN=xoxb-...`
- events: `app_mention`, `message.channels`, `message.groups`, `message.im`, `message.mpim`
- useful bot scopes: `app_mentions:read`, `channels:history`, `channels:read`, `groups:history`, `groups:read`, `im:history`, `im:read`, `im:write`, `mpim:history`, `mpim:read`, `chat:write`, `chat:write.public`, `users:read`, `reactions:write`
- include `files:write` when the agent should send generated images or file attachments in Slack; Hermes Slack uploads local media through Slack `files_upload_v2`, and missing this scope fails with `missing_scope needed: files:write` even when image generation itself worked.
- include `files:read` when the agent should read/download user-uploaded Slack attachments. Without it, Hermes may receive the message event but fail to cache the private Slack file URL, with logs like `Slack attachment access failed ... Slack returned an HTML/login or non-media response`.

Do not confuse app-level and bot scopes: `files:write` belongs under **OAuth & Permissions -> Bot Token Scopes**, not App-Level Tokens. After adding/changing bot scopes, reinstall the Slack app and update the `SLACK_BOT_TOKEN` if Slack rotates it.

Slack attachment-reading pitfall: Hermes' Slack gateway downloads user-uploaded attachments with the bot token (`SLACK_BOT_TOKEN`) via `files.info` / `url_private_download`. `files:write` only lets the bot upload files; it does not let it read user uploads. If Patrick/Patricia logs show `Slack returned an HTML/login or non-media response` for attachments, the usual cause is missing file-read permission. Prefer adding `files:read` under **Bot Token Scopes**, reinstalling the app, and updating `SLACK_BOT_TOKEN` if rotated. If Slack only grants `files:read` as a **User Token Scope**, merely adding an `xoxp-...` token to env will not work unless the wrapper/Hermes gateway is patched to pass through and use `SLACK_USER_TOKEN` for `files.info` and private-file downloads. Treat user tokens as higher-blast-radius secrets; bot-scope file read is cleaner when available.

To reduce over-replying in Slack, prefer:

```env
SLACK_REQUIRE_MENTION=true
SLACK_STRICT_MENTION=true
SLACK_FREE_RESPONSE_CHANNELS=
SLACK_ALLOWED_CHANNELS=<only-approved-channel-ids>
SLACK_REPLY_TO_MODE=first
SLACK_REPLY_IN_THREAD=true
```

If needed, also restrict users with `SLACK_ALLOW_ALL_USERS=false` and `SLACK_ALLOWED_USERS=<slack-user-ids>`. Keep `SLACK_FREE_RESPONSE_CHANNELS` empty unless the user explicitly wants always-listening behavior in a channel.

## Patrick orchestrator + Patapop worker fleet pattern

For a Slack-facing coding orchestrator like Patrick, do not give every profile the same `HERMES_TOOLSETS=all` buffet. Role-scope the runtime:

- Patrick/orchestrator: Kanban orchestration, terminal/file/git/browser/web/vision/skills/session_search/memory/messaging/clarify, plus Slack/API platform toolsets. Patrick may use Linear/Granola MCP for issue/meeting context and optional Playwright MCP for final UI validation.
- Patapop coders: terminal/file/browser/web/vision/code_execution/skills/Kanban/memory. No messaging, clarify, cron, delegation, Linear, or Granola by default. They receive distilled acceptance criteria through Kanban.
- Patapop reviewer: terminal/file/browser/web/vision/skills/Kanban/memory. Review-only by prompt/skill; no implementation tools beyond what is needed to inspect, run validation, and browser-check.

Patapop memory should be enabled, but task-local: retain compact branch/card facts until the PR is merged, closed, or the task is archived so review/remediation can resume after respawn. Prefix entries with task/branch (`T123 / patrick/foo: ...`). Do not share Patrick's Honcho/team memory with Patapops by default; stale branch assumptions should not leak into durable team memory. After merge/archive, prefer Kanban comments, PR body, and docs as the durable record; reusable lessons become skills.

Bundle a class-level `pathway-engineering-context` skill into Patrick/Patapop runtimes to consolidate scattered Pathway repo rules (`CLAUDE.md`, `AGENTS.md`, Patricia architecture, Pathway product context, DB LIMIT discipline, UI/Playwright validation, git hygiene). This prevents every worker card from having to rediscover the same pantry of rules.

If Pathway web UI work is expected, add an opt-in Playwright MCP server (`npx -y @playwright/mcp`) and make workers prefer it for UI validation when enabled. Ensure the image has Node/npm if the base image does not.

## Coding-worker agent pattern

For an agent like Patrick whose job is simpler coding tasks, encode that role in two places:

1. `start.py::build_soul()` should say the agent is a coding worker, not a general chief-of-staff. Include explicit expectations:
   - own small coding tasks end-to-end
   - inspect code before editing
   - make targeted changes
   - run tests/build/type checks
   - browser-test UI-visible changes
   - commit focused changes, push a branch, and raise a PR
   - do not merge unless explicitly instructed
   - do not commit secrets, env files, caches, build artifacts, or unrelated user changes
2. Add a bundled class-level skill, e.g. `hermes-<agent>/skills/<agent>-coding-worker/SKILL.md`, with the repeatable workflow for implementation, verification, browser testing, and PR creation.

SOUL files for these wrappers are generated, not committed. If the user asks where `SOUL.md` is changed, point to `start.py::build_soul()` as the source of truth; the live runtime file is written to `$HERMES_HOME/SOUL.md` (for Patrick on exe.dev, `/var/data/hermes/SOUL.md` in-container and `/srv/patrick/data/hermes/SOUL.md` on the VM host). Do not edit runtime `SOUL.md` directly unless doing a temporary emergency hotfix; it will be overwritten on restart/deploy.

For persona lore/backstory, keep it inside `build_soul()` near the Names/Voice sections so it deploys repeatably. Verify with both local generation (`assert "signature phrase" in build_soul(c)`) and container grep after deploy. User-provided lore may be long; preserve it verbatim enough to keep voice consistency, but do not let it replace operational hard rules.

Bootstrap bundled skills into `HERMES_HOME` at startup by copying repo skills to `/var/data/hermes/skills`. For repo-managed bundled skills in `hermes-<agent>/skills`, refresh them on startup with `shutil.copytree(..., dirs_exist_ok=True)` so deployed skill updates are not silently stuck behind stale runtime copies. Do not hand-edit those runtime copies; update the repo bundle and redeploy. Reserve “do not overwrite” behavior only for user/runtime-created skills outside the repo-managed bundle.

For coding-worker agents, bundle the class-level coding skills the agent should reliably have even if the base Hermes image changes. A useful minimum set:

- `github-pr-workflow`, `github-code-review`, `github-auth`, `github-issues`, `github-repo-management`, `codebase-inspection`
- `systematic-debugging`, `test-driven-development`, `requesting-code-review`, `writing-plans`, `plan`, `spike`, `subagent-driven-development`
- stack-specific skills such as `nextjs-app-conventions`, plus browser QA skill `dogfood`
- optional delegation/agent skills such as `codex`, `claude-code`, `opencode`, and `hermes-agent`

Install `gh` in the image for PR creation/review workflows, pass through `GITHUB_TOKEN`, `GH_TOKEN`, and git author/committer env vars, and set terminal cwd from the env file rather than hard-coding `/workspace` in Compose. Compose `environment:` interpolation does not read values from `env_file`, so a line like `HERMES_TERMINAL_CWD: ${HERMES_TERMINAL_CWD:-/workspace}` can override the env-file value back to `/workspace`. Either omit the hard override or set it through the shell environment used by `docker compose`.

A good smoke test should prove both the persona and bootstrap:

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from hermes_<agent>.config import service_config
from hermes_<agent>.start import build_soul, prepare_hermes_home

c = service_config(require_team_scope=True)
assert "coding agent" in build_soul(c)
with TemporaryDirectory() as tmp:
    c = c.__class__(**{**c.__dict__, "hermes_home": Path(tmp)})
    prepare_hermes_home(c)
    assert (Path(tmp) / "skills" / "<agent>-coding-worker" / "SKILL.md").exists()
```

## Profile/tooling design for orchestrator + fixed worker pools

For an orchestrator-first coding wrapper (Patrick-style), do not serve every profile `HERMES_TOOLSETS=all`. Generate role-specific profile configs:

- Orchestrator: Kanban/orchestration, terminal/file/git/browser/web, skills, session_search, memory, messaging/clarify, and business-context MCPs such as Linear/Granola when configured.
- Coding workers: terminal, file, browser/web/vision, code execution, skills, Kanban worker tools, and memory. Avoid messaging, clarify, cron, broad delegation, and business-context MCPs unless the card explicitly needs them.
- Reviewer worker: terminal, file, browser/web/vision, skills, Kanban worker tools, and memory. Review only; do not implement.

Worker memory should be enabled for task-local context until the related PR is merged, closed, or archived. Keep it local to the worker profile by default (`memory_enabled: true`, `user_profile_enabled: false`, no shared Honcho/team memory) so review/remediation can resume without leaking stale branch assumptions into permanent team memory. Prefix entries with task/branch; promote reusable lessons into skills instead of leaving progress notes in profile memory.

Keep external context MCPs scoped:

- Linear/Granola: orchestrator by default; workers receive distilled card context.
- Playwright MCP: workers and reviewer when UI validation is required; orchestrator may also have it for final validation.
- DB/Supabase/Postgres: prefer orchestrator-only or read-only worker credentials. Workers should block/comment rather than invent data facts when credentials are intentionally withheld.

 ## GitHub App permissions for coding workers

For a long-running coding agent, prefer a GitHub App over a user PAT. Do not use SSH for the bot; use short-lived GitHub App installation tokens over HTTPS. Store the app id, installation id, and private key path in the VM env, mint an installation token at startup, export it as `GITHUB_TOKEN`/`GH_TOKEN`, run `gh auth setup-git`, and use HTTPS remotes such as `https://github.com/org/repo.git`.

Redeploy-proofing pitfall: the GitHub App credentials must be authoritative at startup. If `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, and `GITHUB_APP_PRIVATE_KEY_PATH` are present, mint a fresh installation token even when `GITHUB_TOKEN` or `GH_TOKEN` already exists in the env file, then overwrite both token env vars in the generated Hermes `.env` and Patapop profile `.env` files. Otherwise a stale/static token can survive in the VM env and prevent fresh App-token auth after redeploy. Verify the generated runtime env, not just Docker's process env: `docker exec` sees the container's original env, while Hermes terminals source `/var/data/hermes/.env` or `/var/data/hermes/profiles/<profile>/.env`. A good verification is sourcing that generated env and running `gh api /installation/repositories` to confirm the token is an installation token (`ghs_`) with the expected installed repos.

Important pitfall: GitHub App credentials must be authoritative when present. Do not skip token minting just because `GITHUB_TOKEN` or `GH_TOKEN` already exists in the inherited env or generated `.env`; stale tokens can survive across runtime files and make redeploys look broken. Startup should mint a fresh installation token whenever `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, and `GITHUB_APP_PRIVATE_KEY_PATH` are configured, then overwrite `GITHUB_TOKEN` and `GH_TOKEN`. Treat static tokens only as fallback when the App credentials are incomplete.

Redeploy-proofing rule: fix GitHub App auth in wrapper source (`start.py`, config generation, deploy script), not by hand-editing runtime `HERMES_HOME/.env` or profile `.env` files. Runtime files are generated and overwritten on restart/deploy.

Recommended repository permissions for “clone, commit, push, open PRs, review PRs, read/respond to PR comments, inspect CI”:

- Metadata: Read-only (mandatory)
- Contents: Read and write
- Pull requests: Read and write
- Issues: Read and write (PR conversation comments often use the Issues API)
- Checks: Read-only
- Commit statuses: Read-only
- Actions: Read-only
- Optional: Code scanning alerts Read-only and Dependabot alerts Read-only if the agent should inspect those failures
- Workflows: No access unless the user explicitly wants the agent editing GitHub Actions; if the UI has no read-only workflow option, leave it No access

Set all of these to No access unless explicitly needed: Administration, Secrets, Environments, Deployments write, Webhooks, Codespaces*, Agent secrets/tasks/variables, Copilot agent settings, Dependabot secrets, Pages, Packages write, Merge queues, org/account admin permissions. If the GitHub App setup asks “only this account/org” vs “any account,” choose only this account/org and install on selected repositories.

For now, keep GitHub App webhook inactive and subscribe to no GitHub events unless implementing a real event receiver. Slack/manual-triggered PR work does not need GitHub webhooks.

Operational auth pitfall: if the GitHub App credentials are present, they must be authoritative on every startup. Mint a fresh installation token and overwrite `GITHUB_TOKEN`/`GH_TOKEN` even if those vars already exist in the env file; otherwise a redeploy can preserve a stale/static token and make Patapop pushes fail after runtime-generated files are overwritten. When verifying, source `/var/data/hermes/.env` (and worker profile `.env` files) before `gh auth status`; `docker exec env` alone does not show the generated Hermes terminal environment.

Hermes terminal sandbox pitfall: `env_passthrough` may intentionally scrub `GITHUB_TOKEN`, `GH_TOKEN`, `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, and `GITHUB_APP_PRIVATE_KEY_PATH` from terminal tool environments. Do not weaken that scrubber. Make GitHub auth work without token env passthrough by generating both:

- a `GIT_ASKPASS` helper under `$HERMES_HOME/bin/` that can read the minted token directly from the generated `$HERMES_HOME/.env` when token env vars are absent; and
- a normal `gh` config file (`$HOME/.config/gh/hosts.yml`) containing the minted installation token so `gh auth status`, `gh pr create`, and `gh api` work in scrubbed terminal tools.

Verify the actual failure mode with env removed, not just with a manually sourced shell:

```bash
env -u GH_TOKEN -u GITHUB_TOKEN gh auth status
env -u GH_TOKEN -u GITHUB_TOKEN \
  GIT_ASKPASS=/var/data/hermes/bin/github-app-askpass.sh \
  GIT_TERMINAL_PROMPT=0 \
  git ls-remote https://github.com/pathway-intelligence/pathway-web.git HEAD
env -u GH_TOKEN -u GITHUB_TOKEN \
  GIT_ASKPASS=/var/data/hermes/bin/github-app-askpass.sh \
  GIT_TERMINAL_PROMPT=0 \
  git push --dry-run origin HEAD:refs/heads/patrick-auth-probe
```

Vercel author gate pitfall: Vercel may block deploys if the commit author/committer email is not a registered Vercel team member. Check the PR commits with `git log --format='%h %an <%ae> | %cn <%ce> | %s' origin/main..HEAD`. Changing `GIT_AUTHOR_EMAIL`/`GIT_COMMITTER_EMAIL` only affects future commits; existing PR commits must be amended/rebased/recreated and force-pushed with lease. For Patrick, keep the VM env file as source of truth, redeploy, then rewrite the PR branch if necessary.

See `references/patrick-github-app-auth-and-branch-safety.md` for the full probe sequence and branch-protection caveats.

## Patrick Kanban visibility and cleanup

In the orchestrator-first Patrick setup, the Kanban board normally shows Patapop implementation/reviewer cards, not every Slack turn Patrick handles. Patrick's Slack conversation is the front door; Kanban is the durable worker/task audit trail. Patrick only appears as a Kanban assignee if a task is explicitly created for the orchestrator/default profile.

Useful board commands:

```bash
hermes kanban list
hermes kanban list --assignee patapop-1
hermes kanban list --assignee patapop-reviewer
hermes kanban list --status done
hermes kanban stats
hermes kanban assignees
hermes kanban boards list
hermes kanban boards create <slug> --name "<Name>"
hermes kanban --board <slug> list
```

Done tasks remain visible until archived. Archive completed task graphs after the final PR/report is no longer being actively inspected:

```bash
hermes kanban archive <task-id> [...]
hermes kanban list --archived
hermes kanban gc --help
```

If Patrick says it is "working in terminal" but Kanban has no ready/running/blocked tasks, check lingering background processes before assuming active work:

```bash
cat /var/data/hermes/processes.json
cat /var/data/hermes/profiles/<profile>/processes.json
ps -eo pid,ppid,stat,etime,cmd | grep -E 'next|npm|node|hermes|git'
```

Leftover `next start`/`next dev` verification servers can make the dashboard look busy after the task is done. Kill the stray process and clear stale process registry entries only after confirming it is unrelated to an active task.

## Linear-driven autonomous coding

GitHub App events do not start work from Linear issues. For “assigned Linear tickets start coding on their own,” use Linear polling or Linear webhooks, not GitHub subscriptions.

Practical first version: a polling watchdog/cron that queries Linear for a strict routing condition such as `label=patrick` and state `Ready for Patrick`, then:

1. Reads issue description and comments.
2. Verifies repo mapping (default repo, label, or `Repo: org/repo` field in description).
3. Skips if an existing PR is linked or the issue is already in progress.
4. Moves the issue to In Progress and comments that work started.
5. Creates branch `patrick/<issue-id>-short-title`.
6. Implements, tests/builds, and browser-verifies UI changes.
7. Pushes branch, opens PR, comments the PR URL back to Linear, and moves issue to In Review.
8. If blocked/ambiguous, comments the blocker and moves to Blocked instead of guessing.

For this, enable a Linear integration for Patrick (`LINEAR_API_KEY`/Linear hosted MCP) and bundle/use the Linear skill. Do not rely on GitHub webhook subscriptions to hear about Linear assignment.

## Verification

GitHub App auth verification for exe.dev wrappers:

- `docker exec` sees the container's original environment, not necessarily the generated Hermes runtime `.env`. To verify what Patrick/Patapops actually use, source `/var/data/hermes/.env` or `/var/data/hermes/profiles/<profile>/.env` inside the container before running `gh`.
- Expected App-token shape is `ghs_...`, not a user PAT. Verify the installation scope with `gh api /installation/repositories --jq '{total_count, repos: [.repositories[].full_name]}'` after sourcing the generated env.
- Check every worker profile, not just the root orchestrator profile, because Patapop profiles get their own generated `.env` files.

Example live check:

```bash
set -a; . /var/data/hermes/.env; set +a
gh auth status
gh api /installation/repositories --jq '{total_count, repos: [.repositories[].full_name]}'

for p in patapop-1 patapop-2 patapop-3 patapop-reviewer; do
  set -a; . "/var/data/hermes/profiles/$p/.env"; set +a
  python - <<'PY'
import os
print(os.environ.get('HERMES_HOME'), bool(os.environ.get('GH_TOKEN')), (os.environ.get('GH_TOKEN') or '')[:4])
PY
done
```

Before commit:

```bash
bash -n hermes-<agent>/deploy/exe-dev/deploy-<agent>.sh
PYTHONPATH=hermes-<agent>/src \
  <AGENT>_TEAM_ID=pathway \
  OPENROUTER_API_KEY=dummy \
  SLACK_APP_TOKEN=dummy \
  SLACK_BOT_TOKEN=dummy \
  <AGENT>_GRANOLA_MCP_ENABLED=false \
  <AGENT>_LINEAR_MCP_ENABLED=false \
  HERMES_MEMORY_PROVIDER= \
  .venv/bin/python - <<'PY'
from hermes_agentname.config import service_config
from hermes_agentname.start import build_soul, build_dotenv
c = service_config(require_team_scope=True)
assert c.hermes_provider == 'openrouter'
assert c.granola_mcp_enabled is False
assert c.linear_mcp_enabled is False
assert 'OPENROUTER_API_KEY' in build_dotenv(c)
assert 'You are ' in build_soul(c)
print('agent smoke ok')
PY
```

Adjust the import package name for the actual agent. Avoid embedding real env-key prefixes and values in generated scripts if the secret redactor may corrupt them; dummy values are fine.

## Deploy gotchas

- Pushing a feature/deploy branch does not deploy unless `.github/workflows/deploy-hermes-<agent>.yml` has that branch under `on.push.branches`. For branch-backed pilot deployments such as Patrick on `new-hire/patrick`, change the workflow trigger to that branch and keep `paths` narrowed to the workflow plus `hermes-<agent>/**`. After pushing, verify both GitHub Actions and VM runtime health: `gh run list --workflow "Deploy Hermes <Agent>" --branch <branch>`, `gh run watch <run-id> --exit-status`, then SSH to the VM and curl `/health` and `/ready` on the local service port.
- If using GitHub Actions streaming checkout (`tar ... | ssh ... tar -xzf -` followed by `<AGENT>_SKIP_GIT=1`), the VM does not need repo credentials; the workflow ships the checked-out tree directly to `/srv/<agent>/deploy-checkouts/<agent>` and runs the deploy script from there.
- If using manual script with git-fetch fallback, the VM must be able to fetch the repo/ref.
- For a same-session redeploy of uncommitted local wrapper changes, rsync only the intended changed files into `/srv/<agent>/deploy-checkouts/<checkout>/`, then run the deploy script with `PATRICK_SKIP_GIT=1`/`<AGENT>_SKIP_GIT=1` and manual-env skip enabled. This preserves the local diff without fabricating a commit. Always verify health, profile list, generated config, and gateway logs after.
- If Docker build fails from full apt/cache space, prune builder/image cruft on the VM (`docker builder prune -f`, `docker image prune -f`) and retry. Capture the cleanup pattern, not the transient disk-full error.
- Playwright MCP can run through `npx`; check whether the base Hermes image already has `node`/`npx` before adding `nodejs npm` to the Dockerfile. Adding Debian `npm` can balloon apt usage and break small exe.dev VMs.
- Keep persona changes in `start.py::build_soul()`; keep durable team/company context in `/srv/<agent>/workspace/team-context.md`.
- Runtime skills can be bootstrapped by copying repo skills into `/var/data/hermes/skills`; for repo-managed bundled skills, overwrite/refresh them on startup so deployed skill updates do not get stuck behind stale runtime copies. Do not hand-edit runtime copies.
- Installed/enabled skills are not the same as configured working integrations. Media/API skills such as `gif-search` can appear in `hermes skills list` but still need their env vars (e.g. `TENOR_API_KEY`) passed through by the wrapper into generated `.env`; otherwise the agent should skip that capability instead of adding persona instructions that force a broken workflow.
