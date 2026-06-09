# GitHub App token runtime for deployed coding agents

Use this reference when a deployed Hermes coding agent has GitHub App credentials but claims it lacks GitHub access.

## Core lesson

GitHub App installation access is not the same as interactive `gh auth login`.

A GitHub App private key lets the wrapper mint a short-lived installation token. The runtime must then expose that token to the tools that do GitHub work:

- `GITHUB_TOKEN`
- `GH_TOKEN`

`gh auth status` may still say there is no interactive login. That can be a false negative for env-token auth. Do not stop there.

## Correct auth model

1. Wrapper reads:
   - `GITHUB_APP_ID`
   - `GITHUB_APP_INSTALLATION_ID`
   - `GITHUB_APP_PRIVATE_KEY_PATH`
2. Wrapper mints installation token at startup.
3. Wrapper writes generated runtime dotenv under `$HERMES_HOME/.env` with `GITHUB_TOKEN` / `GH_TOKEN`.
4. Hermes terminal config passes those env vars through to terminal subprocesses.
5. For raw HTTPS git, runtime provides:
   - `GIT_ASKPASS=$HERMES_HOME/bin/github-app-askpass.sh`
   - `GIT_TERMINAL_PROMPT=0`
6. Agent instructions say to use token-env auth, not interactive login.

## Agent behavior rules

Tell the coding agent / worker skills:

- Do not require `gh auth login` in GitHub App deployments.
- If `GH_TOKEN` or `GITHUB_TOKEN` exists, treat GitHub auth as available unless an actual repo/API command fails.
- Verify with `gh repo view OWNER/REPO --json nameWithOwner`, not only `gh auth status`.
- Prefer `gh repo clone`, `gh repo view`, `gh pr create`, and API calls with token env.
- Do not switch to SSH remotes. SSH does not use the GitHub App token.
- Avoid raw `git clone https://...` unless `GIT_ASKPASS` is configured.
- If using raw HTTPS git, set `GIT_TERMINAL_PROMPT=0` so failures are explicit instead of hanging/prompting.

## Runtime verification ladder

Run inside the deployed container, ideally after sourcing generated runtime env:

```bash
set -a
. "$HERMES_HOME/.env"
set +a

command -v hermes || true
command -v gh || true
test -n "$GITHUB_TOKEN$GH_TOKEN" && echo token_present || echo token_missing
test -x "$GIT_ASKPASS" && echo askpass_present || echo askpass_missing
echo "GIT_TERMINAL_PROMPT=${GIT_TERMINAL_PROMPT:-missing}"

for repo in patricia pathway-web pathway-agents; do
  gh repo view pathway-intelligence/$repo --json nameWithOwner
 done

git ls-remote https://github.com/pathway-intelligence/pathway-web.git HEAD
```

Interpretation:

- App env present but no generated token: token mint failed; inspect App ID, installation ID, key path/readability, and wrapper logs.
- Generated token present but `gh repo view` fails: app installation/permissions/repo access issue.
- `gh repo view` works but agent terminal says no access: terminal env passthrough is missing token vars.
- `gh repo view` works but raw HTTPS git prompts/fails: configure `GIT_ASKPASS` and `GIT_TERMINAL_PROMPT=0`.

## Deployment gotchas

- If the dashboard shows the message/session, the platform is hitting the right Hermes home; delayed dashboard appearance can simply be indexing/UI lag.
- Dashboard tool logs are valuable: they show exact commands and outputs, including false-negative auth probes like `gh auth status`.
- A healthy GitHub App install still needs writable repo checkouts under the agent workspace. Clone repos after token access works.
- Put GitHub-App-auth behavior in SOUL/worker skills, not only docs. Otherwise generic GitHub auth skills may steer the agent toward PAT/SSH/interactive-login paths.
