---
name: hermes-coding-agent-deployment
description: Deploy and harden a Hermes-backed coding agent that works from Slack, edits repos, verifies UI, and opens GitHub PRs.
version: 1.0.0
author: Hermes Agent
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [hermes, coding-agent, slack, github, pull-requests, deployment]
---

# Hermes Coding Agent Deployment

Use this when setting up, auditing, or troubleshooting a deployed Hermes agent whose job is to receive coding tasks in Slack, edit repositories, verify behavior, and open/review GitHub PRs.

## Core shape

A production-ish coding worker needs four separate layers cooked properly:

1. Hermes runtime and SOUL.md behavior.
2. Slack app permissions and gateway config.
3. GitHub identity/auth plus a writable repo checkout.
4. Coding workflow skills bundled into the agent’s `HERMES_HOME`.

Do not declare the agent ready just because the gateway is healthy. Verify the coding path end-to-end: `git`, `gh`, repo checkout, token presence, branch/push ability, and PR creation permissions.

## Slack permissions for coding/media agents

Slack has two different permission buckets:

- App-level token (`xapp-...`): Socket Mode only. Usually needs `connections:write`.
- Bot token (`xoxb-...`): actual bot actions in Slack.

For generated image/file delivery in Slack, the bot token needs:

- `files:write`

This is a Bot Token Scope under OAuth & Permissions, not an App-Level Token Scope. If image generation succeeds but Slack upload fails with `missing_scope` and `needed: files:write`, fix the Slack app permissions and reinstall the app. Patching repo config alone does not change the live Slack app token.

## GitHub access model

When a deployed coding agent says it "can't code" or "can't make changes", split the diagnosis before changing anything:

1. Prompt/workflow boundary: orchestrator agents may be correctly forbidden from substantive direct coding and should route work to workers instead. Fix the SOUL/worker skill if the agent says a flat "I can't" instead of routing.
2. Runtime capability failure: the agent or workers may lack GitHub token, write permission, repo checkout, branch/push ability, or PR capability. Verify the runtime, not just the app configuration.

For a quick setup, use a fine-grained PAT with selected-repository access. Set both env vars to the same token for compatibility:

```bash
GITHUB_TOKEN=github_pat_...
GH_TOKEN=github_pat_...
```

Minimum repository permissions for clone/commit/push/open PR/review PR/respond to PR comments:

- Metadata: Read-only (mandatory)
- Contents: Read and write
- Pull requests: Read and write
- Issues: Read and write (PR comments often use Issues APIs)
- Checks: Read-only
- Commit statuses: Read-only
- Actions: Read-only (for workflow run inspection)

Usually keep these off:

- Administration
- Secrets
- Environments
- Deployments write
- Webhooks write
- Codespaces permissions
- Agent secrets/tasks/variables
- Workflows write

If GitHub Apps are used instead of PATs, remember that `gh` does not automatically authenticate from GitHub App credentials. The deployment must mint short-lived installation tokens from App ID + Installation ID + private key, then expose the token to `GITHUB_TOKEN/GH_TOKEN` or configure `gh` before running PR commands.

GitHub App deploy pitfall: adding `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, and `GITHUB_APP_PRIVATE_KEY_PATH` to the env file is not sufficient unless the wrapper actually mints an installation token at startup. For Dockerized Hermes wrappers, mount the private key into the container read-only, translate host paths such as `/srv/<agent>/env/key.pem` to the container mount path, and make the key readable by the container user without making the whole env directory world-readable. After startup, verify the generated Hermes runtime env (often `$HERMES_HOME/.env`), not only `docker exec env`; the minted token may exist only in the child gateway env / generated dotenv.

Second GitHub App deploy pitfall: minted tokens must reach the terminal tool environment. If the wrapper generates `terminal.env_passthrough`, include `GITHUB_TOKEN`, `GH_TOKEN`, GitHub App vars, git author/committer vars, `GIT_ASKPASS`, and `GIT_TERMINAL_PROMPT`; otherwise the gateway process can have a valid token while `git`/`gh` commands inside agent terminal calls report “lacking gh access.” Diagnose in layers: (1) app installation/permissions/installation ID can mint and access each target repo; (2) generated dotenv contains the token; (3) terminal subprocess sees the token; (4) `gh repo view OWNER/REPO` and HTTPS `git ls-remote` work for each repo.

Third GitHub App deploy pitfall: generic GitHub skills may over-trust `gh auth status`. In GitHub App-token deployments, `gh auth status` can report no interactive login even though `GH_TOKEN`/`GITHUB_TOKEN` is valid. Teach the agent SOUL and worker skills: do not require `gh auth login`; if token env exists, verify with `gh repo view OWNER/REPO --json nameWithOwner`; prefer `gh repo clone`/`gh pr create`; avoid SSH remotes; rely on the generated HTTPS `GIT_ASKPASS` helper for raw git. See `references/github-app-token-runtime.md` for the full verification ladder and command patterns.

## Runtime observability and dashboard forwarding

When the user asks to “see exactly what is happening” or to forward the Hermes dashboard, first distinguish three different things:

1. Gateway/container logs (`docker logs`, `$HERMES_HOME/logs/*`) — useful, but not the Hermes dashboard.
2. Hermes session history (`hermes sessions ...`) — forensic record of agent turns.
3. The actual Hermes web dashboard (`hermes dashboard`) — a browser UI launched by the Hermes CLI, usually on localhost port `9119`.

Do not build a custom log page when the user asked for the actual Hermes dashboard. For Dockerized agents, run the real dashboard as a separate service that shares the same `HERMES_HOME`, publishes only to VM localhost, and is accessed through SSH tunneling. Key gotchas:

- The image entrypoint may force the main gateway command; override `entrypoint: []` for the dashboard service or it will start the gateway again instead of the dashboard.
- `hermes dashboard --host 0.0.0.0` refuses to run unless auth is configured or `--insecure` is passed. Passing `--insecure` is acceptable only when Docker publishes the port to `127.0.0.1` on the VM and access is via SSH tunnel, never a public interface.
- If multiple containers share the same `HERMES_HOME`, pin `HERMES_INTERNAL_API_KEY` in the env file. Otherwise each process can generate/stomp a different random API key and readiness checks will fail with invalid API key warnings.
- Keep the dashboard at root on its tunneled port, e.g. `http://localhost:9119/`. Do not force it under `/dashboard` unless the app supports a base path or a carefully tested reverse proxy rewrite; dashboard assets use root paths like `/assets/...`.

Persistence rule for forwarded dashboards:

- Treat dashboard edits as temporary runtime changes unless the deployment intentionally persists them.
- In wrapper-generated deployments, startup often rewrites `$HERMES_HOME/config.yaml`, `$HERMES_HOME/SOUL.md`, profile configs/SOUL files, dotenvs, and bundled skills from repo templates. Dashboard edits to those files will be stomped on restart/deploy.
- Runtime data under a persistent `$HERMES_HOME` volume usually survives: sessions, memory, logs, cron DB/jobs, and non-conflicting custom skills. Do not promise survival if the VM/disk/volume is rebuilt.
- Preferred model: repo is the source of truth; dashboard is for inspection and emergency experiments. If live tuning is desired, add an explicit “promote dashboard changes” workflow that diffs persistent `$HERMES_HOME` against repo templates, copies approved changes back into source, and commits them.
- Avoid “preserve existing generated config if present” as a default. It makes deploys nondeterministic: new repo behavior silently loses to stale dashboard-edited files.

- `references/hermes-dashboard-forwarding.md` for a concrete compose pattern and verification checklist.
- `references/gateway-prompt-budget-debugging.md` for measuring request dumps, separating Slack thread/session issues from prompt/tool-schema bloat, and slimming platform toolsets/MCP schemas.

## Disk-efficient validation for Node/worktree agents

Do not let workers install a fresh `node_modules` in every isolated worktree by default. For small UI/text changes, first run lightweight validation (`git diff --check`, targeted static inspection, existing test inspection) and check disk with `df -h` before any `npm ci`. If dependencies are absent and disk is low, block/ask instead of filling the VM. Prefer shared dependency stores, an already-prepared canonical checkout, or a pre-baked validation image. See `references/disk-efficient-node-worktrees.md` for the full pattern, cleanup commands, and safe/unsafe deletion boundaries.

## Disk and dependency hygiene for multi-worker repos

For multi-repo / multi-worktree agents, do not let every worker reinstall heavyweight dependencies by default. Git worktrees share object storage, but language package managers usually create a full dependency tree per worktree unless told otherwise. That can fill small VMs fast, especially for Node/Next repos.

Rules:

- Only env files may be symlinked into worker worktrees when needed, usually `.env.local`.
- Never symlink dependency directories such as `node_modules`, `.next`, `.turbo`, caches, or build outputs between worktrees/checkouts.
- Check disk (`df -h . /workspace`) before dependency installs.
- Prefer lightweight validation for small copy/UI changes when deps are absent.
- If full validation genuinely needs dependencies and disk is healthy, run the repo's normal install command in that worktree or use a prepared non-worker checkout/validation image. Do not create dependency symlinks.
- If the disk is nearly full, safe cleanup usually means rebuildable deps/caches (`node_modules`, npm cache, Docker builder cache), not repo checkouts, `.git`, or Hermes state/kanban/session DBs.

See `references/patrick-patapop-worktree-deps.md` for the concrete Patrick/Patapop failure mode and safe cleanup targets.

## Local headless browser support

When a Dockerized Hermes coding agent needs local browser use, install system Chromium in the wrapper image and expose the binary path with `CHROME_BIN=/usr/bin/chromium` and `CHROMIUM_PATH=/usr/bin/chromium`. Put this in the Dockerfile/image build layer, not a live-container hotfix or deploy script that does not build the image. Set `PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1` when system Chromium is the intended browser. Verify with a real image build plus a headless `chromium --dump-dom` smoke before claiming browser verification is available. Full pattern: `references/local-headless-browser-chromium.md`.

## Runtime requirements for PR-capable agents

Inside the container/VM, verify:

```bash
command -v git && git --version
command -v gh && gh --version | head -1
test -n "$GITHUB_TOKEN$GH_TOKEN" && echo token_present || echo token_missing
gh auth status
git -C /workspace/<repo> status --short --branch
```

A healthy gateway with no repo checkout is not a coding worker yet. Clone the intended repo into the workspace and set terminal cwd to that repo for single-repo agents, for example:

```bash
cd /workspace
gh repo clone OWNER/REPO repo
```

For multi-repo coding agents, do the opposite: set terminal cwd to the workspace root (`/workspace`) and teach the agent to infer the target repo before branching. Users often will not name the repo when concerns are obvious. The agent should inspect request language, links, paths, package names, routes, existing checkouts, git remotes, and repo contents; ask only when the actual implementation surface remains ambiguous after inspection. Good source-of-truth guidance belongs in the agent SOUL/worker skill, not just in docs.

For compose deployments, avoid hard-coding `HERMES_TERMINAL_CWD` in the compose `environment:` block if the env file is meant to control it. Docker Compose variable interpolation does not read `env_file` values for the `environment:` section. Let the env file pass through directly or set the variable in the shell that runs compose. If the deployment must override a stale env-file cwd for a multi-repo agent, explicitly set `HERMES_TERMINAL_CWD=/workspace` in compose and document why.

## Skill bundle checklist

Bundle or otherwise ensure these skills are available for a general coding worker:

- `github-pr-workflow`
- `github-code-review`
- `github-auth`
- `github-issues`
- `github-repo-management`
- `codebase-inspection`
- `systematic-debugging`
- `test-driven-development`
- `requesting-code-review`
- `writing-plans`
- `plan`
- `spike`
- `subagent-driven-development`
- `dogfood`
- stack-specific conventions such as `nextjs-app-conventions`

If the wrapper bootstraps bundled skills into `HERMES_HOME`, make sure updates are refreshed on startup. A bootstrap that skips existing `SKILL.md` files can leave stale workflow instructions forever.

## Approval mode for deployed coding agents

If a deployed Hermes coding agent keeps asking for approval on routine low-risk tool calls, configure Hermes approvals as `smart`, not YOLO/off. `smart` auto-approves low-risk commands while still stopping genuinely dangerous operations; `off`/`--yolo` bypasses everything and is not the safe default for production-ish Slack/Telegram coding agents.

For wrapper-generated deployments, put the setting in the generated `config.yaml` source of truth, not only in the live dashboard or a one-off runtime edit:

```yaml
approvals:
  mode: smart
```

When the deployment builds config programmatically, emit the same structure from the config builder and verify by generating/parsing the config in a venv or with `PYTHONPATH=src` before committing. Use dummy non-secret env values for required tenant/team IDs during this shape test; do not read or print real secrets.

## SOUL.md behavior for coding workers

The generated soul should explicitly say:

- Load the coding-worker skill and relevant GitHub skills before coding.
- Inspect before editing.
- Make the smallest correct change.
- Run tests/build/type checks appropriate to the repo.
- Browser-verify UI-visible changes.
- Open a PR only after verifying branch, auth, push, and PR URL.
- Never merge unless explicitly instructed.

## Deployed agent approval, tone, and prompt-budget tuning

When reducing confirmation prompts for a deployed Hermes coding agent, prefer Hermes' smart approvals over YOLO. Set generated config to:

```yaml
approvals:
  mode: smart
```

Do not use `--yolo` / `approvals.mode: off` unless the user explicitly asks to bypass all approvals. Smart mode auto-approves low-risk commands but still stops on genuinely destructive operations such as `git reset --hard` or force-push-like history surgery.

For persona/tone changes on deployed agents, patch the repo source that generates the agent's SOUL/config, not the live dashboard alone. If the agent also loads workflow skills that restate the old tone or update cadence, patch those too; otherwise the generated SOUL and loaded skill will fight each other. Common Patrick pattern:

- `src/hermes_patrick/start.py` — generated Patrick SOUL/config.
- `skills/patrick-kanban-orchestrator/SKILL.md` — orchestration behavior and messaging cadence.

When the user says the agent is too chatty or too slangy on Telegram, encode a restrained channel policy:

- Start note before heavy execution.
- Kickoff/grill doc before dispatch.
- Material milestone/blocker/final-report updates only.
- Avoid narrating every worker/card/internal transition.
- Long waits: at most one compact update every 30–60 minutes unless something materially changes.
- Replace slang-heavy examples with plain operational examples.

Prompt budget rule: SOUL/config/tool choices are sent on model calls, so do not ship long biography, lore, verbose persona, or redundant operational prose in a deployed coding agent's runtime prompt. Keep identity short and operational, push deep/session-specific detail into skills or references, and mirror the tighter known-good agent shape where possible. For Patrick/Patty-style wrappers:

- Cap default `agent.max_turns` near Patty's shape (for example 60, not 180) unless there is a measured reason for more.
- Use `model.max_tokens` to bound output cost, but remember it does not reduce oversized input prompts; cut SOUL, enabled toolsets, platform toolsets, context bytes, and always-loaded skills for prompt-token 402s.
- Keep generated SOUL to durable routing/operating rules only; remove story/backstory blocks and duplicated examples.
- Prefer essential toolsets per platform instead of “everything all the time.”
- Watch for hidden expansion in `platform_toolsets`: platform bundles such as `hermes-slack`, `hermes-telegram`, and `hermes-email` can expand to the full Hermes core toolset. If a deployed coding agent already has explicit role toolsets, do not also include these broad platform bundles unless you truly want every core tool schema on every gateway turn.
- Do not auto-enable large MCP servers just because their API key exists. MCP tools such as Linear can add dozens of schemas. Default them off for lightweight coding-agent chat paths and enable explicitly only when the workflow needs them.
- For Slack, verify session isolation before assuming “all Slack messages are one big context.” Hermes Slack sessions should key by channel plus `thread_ts` for channel threads; a prompt-token 402 with only two messages usually means system/tool schema bloat, not cross-thread history leakage.
- Use request dumps to measure the real payload. Inspect `$HERMES_HOME/sessions/request_dump_*.json` and break down message count, system/user content length, tool count, and total tool-schema characters. If `messages` is tiny but `tools` is huge, fix tool/platform/MCP configuration first.

After patching generated behavior, verify by compiling the source, generating the config/SOUL with dummy non-secret env, and checking the live container after deploy. For prompt-budget fixes, explicitly verify: generated/live `agent.max_turns`, `model.max_tokens`, SOUL character count, platform toolsets, MCP toolsets, and absence of the removed long text.

See `references/gateway-prompt-budget-debugging.md` for a compact request-dump probe and the Patrick/Slack failure shape.

## Config persistence: hand-edits get wiped by regenerating deploy scripts

A per-business/per-tenant deploy script (e.g. `deploy-business.sh`) that
regenerates the VM env from a secret manager (Doppler) and checks out compose
fresh from git on every run will WIPE any hand-edit you make on the box. This is
designed behavior, not a bug — and it WILL silently break production on the next
deploy if you "fixed" something by editing the VM directly.

Symptom: a feature works after you hand-apply env vars / a compose port-publish
on the VM, then mysteriously 503s/regresses hours later. Check the container: a
recreate ("Up N hours" with the wrong port mapping, `grep VAR env-file` returns
nothing) means a deploy reran and reverted you.

Rule: VM config must live in the SOURCE OF TRUTH, never as a box hand-edit.
- **Secrets** (keys, tokens) → the secret manager (Doppler), in the config the
  deploy script actually reads. Per-tenant secrets → that tenant's config;
  shared/identical values → the shared config. Match the script's existing
  shared-vs-business split (e.g. `optional_shared_env` vs `optional_business_env`
  key lists) — don't invent a new convention.
- **Non-secret constants** (enable flags, host, port) → version-controlled
  `docker-compose.yml` `environment:` / committed deploy templates. Do NOT put
  non-secrets in the secret manager unless the repo already does so (match the
  existing convention rather than imposing a "purer" one — consistency wins in a
  team repo).
- The deploy script's env-key lists decide WHERE each var is read from; the
  secret manager holds the VALUES. Both must agree.

Doppler structure gotcha: "branch configs" (e.g. `prd_prod_<tenant>`) do NOT
automatically inherit from the root env config (`prd`) unless inheritance is
explicitly wired (`INHERITS` column). Putting a shared var in the root will NOT
propagate. If the deploy uses a dedicated shared config (e.g. `prd_vm_shared`,
read via a `vm-shared.token`), put shared vars THERE, per-tenant secrets in each
`prd_prod_<tenant>`. Confirm with `doppler configs --project <p>` before writing.

To unblock NOW you may hand-apply on the VM, but immediately land the same change
in source (PR to the deploy repo) + set the values in the secret manager, or the
next deploy reverts it. Verify by re-running the deploy path (or reading the
regenerated env-file + compose) before calling it durable.

## Committed-tree deploy hygiene

When deploying a wrapper from a local branch, prefer deploying the committed tree over the dirty working directory. If the VM checkout is pre-synced by tar/rsync and has no `.git/`, the normal `git fetch` deploy path may fail or try to clone into a non-empty directory. Stream `git archive HEAD` to the VM, replace only the deploy checkout, then run the existing deploy script in pre-synced mode (for Patrick: `PATRICK_SKIP_GIT=1`, `PATRICK_SKIP_DOPPLER=1`, and `PATRICK_DEPLOY_COMMIT=<sha>`). This keeps untracked `.hermes/` plans, venvs, caches, and local scratch out of production.

If checkout replacement fails because root/container-owned files exist under the deploy checkout, inspect the path before cleanup. Removing junk under `/srv/<agent>/deploy-checkouts/<checkout>/...` is different from deleting the persistent runtime volume such as `/srv/patrick/data/hermes`; never wipe persistent Hermes state unless the user explicitly asks.

## Kanban orchestrator continuation cards

For orchestrator + worker fleets, worker completion does not automatically mean the orchestrator resumes. If the orchestrator must integrate a worker branch, create a reviewer card, open a PR, or send the final report after a worker finishes, encode that as a dependent continuation card assigned to a spawnable orchestrator profile.

Pattern:

- Verify the spawnable orchestrator profile name (`hermes profile list`). In Patrick this is usually `default`, not `patrick`.
- Keep the visible root/orchestration card as an audit record with comments.
- Create worker/reviewer cards for implementation/review.
- Create a continuation card assigned to the spawnable orchestrator profile with parent dependencies on the worker/reviewer cards it must wait for.
- In the continuation body, include board slug, root orchestration card id, completed card ids, branch names, and exact next action.
- If the continuation creates another worker/reviewer card, create the next continuation card too.

Pitfall: assigning wake-up cards to a non-existent persona name such as `patrick` leaves the card raw until the user asks for status. Prompt instructions are not enough; the durable wake-up mechanism is a Kanban dependency graph with a spawnable assignee.

## References

When the user only changed the VM env file for a Dockerized Hermes wrapper, do the minimum reload instead of a full git deploy or image rebuild. Recreate the main gateway/container so Docker re-reads `env_file` and the wrapper regenerates `config.yaml`/`.env` from the env source of truth:

```bash
cd /srv/<agent>/deploy-checkouts/<checkout>/hermes-<agent>/deploy/exe-dev
docker compose -p hermes-<agent> up -d --force-recreate --no-deps hermes-<agent>
curl -fsS http://127.0.0.1:<host-port>/ready
```

Then verify the actual generated runtime config/env, not just the process env. For Patrick examples: check `/var/data/hermes/config.yaml` for `approvals.mode`, `mcp-linear`, or platform toolsets; check relevant env presence/counts with `/opt/hermes/.venv/bin/python` inside the container so PyYAML is available. Use full rebuild/deploy only when image files, source files, bundled skills, or generated-SOUL source changed.

## References

- `references/patrick-setup-lessons.md` — concrete lessons from setting up a Slack + GitHub PR coding worker, including Slack `files:write`, GitHub permissions, workspace cwd, and skill bootstrapping pitfalls.
- `references/patrick-patapop-worktree-deps.md` — dependency sharing and disk-hygiene policy for Patrick/Patapop worktrees.
