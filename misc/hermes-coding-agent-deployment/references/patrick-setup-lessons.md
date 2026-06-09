# Patrick setup lessons: Slack + GitHub PR coding worker

This reference captures concrete setup pitfalls from deploying Patrick, a Hermes-backed Slack coding agent.

## Slack image/file upload failure

Symptom in gateway logs:

```text
missing_scope
needed: files:write
Failed to send local Slack image ... files.getUploadURLExternal
```

Root cause: image generation succeeded, but Slack rejected file upload. `files:write` is a Bot Token Scope, not an App-Level Token Scope.

Fix:

1. Slack app dashboard → OAuth & Permissions → Bot Token Scopes.
2. Add `files:write`.
3. Reinstall the app to the workspace.
4. Update the deployed `SLACK_BOT_TOKEN` only if Slack rotates/issues a new `xoxb-...` token.
5. Restart the Hermes gateway/container.

Do not chase OpenAI/image config if the image file exists and Slack says `needed: files:write`.

## GitHub permission set for a coding bot

For clone, branch, commit, push, open PRs, review PRs, and handle PR comments:

Required/recommended repository permissions:

- Metadata: Read-only
- Contents: Read and write
- Pull requests: Read and write
- Issues: Read and write
- Checks: Read-only
- Commit statuses: Read-only
- Actions: Read-only

Optional:

- Code scanning alerts: Read-only if the bot should inspect security/code scanning failures.
- Workflows: No access unless read-only exists and inspection is needed. If only write/no-access choices exist, choose No access unless the bot should edit CI workflow YAML.

Avoid:

- Administration
- Secrets
- Environments
- Deployments write
- Webhooks write
- Codespaces permissions
- Agent secrets/tasks/variables
- Dependabot secrets
- Organization/account permissions

Why `Issues: Read and write`: GitHub PR conversation comments often use Issues API endpoints.

## PAT vs GitHub App

Fine-grained PAT is fastest. Select only the repositories the bot should edit. Add the token as both:

```bash
GITHUB_TOKEN=...
GH_TOKEN=...
```

GitHub App is better long-term because it has clearer bot identity and audit trail, but the runtime must mint short-lived installation tokens from App ID + Installation ID + private key. `gh` will not automatically use raw GitHub App credentials.

## GitHub App token minting in a Dockerized Hermes wrapper

Setting these env vars is only the credential input, not working GitHub auth by itself:

```bash
GITHUB_APP_ID=...
GITHUB_APP_INSTALLATION_ID=...
GITHUB_APP_PRIVATE_KEY_PATH=/srv/patrick/env/patrick-github-app.pem
```

The wrapper must mint an installation access token during startup and expose it as both `GITHUB_TOKEN` and `GH_TOKEN` before launching the Hermes gateway. A durable implementation pattern:

1. Read App ID, Installation ID, and private key path from env.
2. If a static `GITHUB_TOKEN`/`GH_TOKEN` already exists, leave it alone.
3. Build a RS256 GitHub App JWT (`iat`, `exp`, `iss`).
4. POST to `https://api.github.com/app/installations/{installation_id}/access_tokens`.
5. Put the returned `token` into `os.environ["GITHUB_TOKEN"]` and `os.environ["GH_TOKEN"]` before writing the generated Hermes `.env` and spawning `hermes gateway run`.

Docker gotchas:

- Mount the secret key read-only into the container, e.g. `/srv/patrick/env:/run/patrick-env:ro`.
- If operators store the host path in env (`/srv/patrick/env/key.pem`), translate it to the container path (`/run/patrick-env/key.pem`) in the wrapper.
- Strip accidental quotes around `GITHUB_APP_PRIVATE_KEY_PATH`; env files often end up with `"/path/key.pem"`.
- The container user must be able to traverse the mounted env directory and read the key. Prefer tight ownership on the key (`chown <container_uid>:<container_gid> key.pem && chmod 600 key.pem`) plus execute-only traversal on the directory when needed (`chmod 711 envdir`) rather than making all secrets readable.
- If startup crashes with `PermissionError` from `Path.exists()` on the key, fix directory traversal/file ownership; do not conclude the key path is wrong until permissions are checked.

Verification gotcha:

- A successful mint may appear in the generated Hermes runtime dotenv (`$HERMES_HOME/.env`), not in Docker's static env from `docker exec env`. Verify with something like:

```bash
set -a; . /var/data/hermes/.env; set +a
gh api /installation/repositories --jq '[.repositories[].full_name]'
```

- Always verify the installation repository scope. GitHub Apps can be accidentally installed on more repos than planned; compare `gh api /installation/repositories` against the intended allowlist before declaring least-privilege done.

## Runtime PR readiness checks

Inside the deployed container:

```bash
command -v git && git --version
command -v gh && gh --version | head -1
test -n "$GITHUB_TOKEN$GH_TOKEN" && echo token_present || echo token_missing
gh auth status
git -C /workspace/<repo> status --short --branch
```

If `/workspace` is empty or not a git repo, clone the intended repository there and set terminal cwd to the repo path.

## Docker Compose env-file pitfall

Docker Compose variable interpolation in the `environment:` section does not read values from `env_file`. If the wrapper wants `HERMES_TERMINAL_CWD` to come from the env file, do not set `HERMES_TERMINAL_CWD: ${HERMES_TERMINAL_CWD:-/workspace}` in compose unless the shell running compose exports it. Otherwise it will silently use `/workspace` even when the env file says `/workspace/repo`.

## Bundled skill bootstrap pitfall

If a wrapper copies bundled skills into `HERMES_HOME`, do not skip copying when `SKILL.md` already exists unless you intentionally want runtime edits to win forever. For controlled bundled skills, use `shutil.copytree(..., dirs_exist_ok=True)` so updates to workflow skills actually refresh on deploy/start.
