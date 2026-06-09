# Patrick GitHub App auth and branch-safety verification

Use this when Patrick/Patapops cannot push, the user asks whether they can merge to `main`, or a redeploy might overwrite runtime auth fixes.

## Source-of-truth auth behavior

Patrick should use GitHub App installation-token auth, not SSH and not a long-lived user PAT.

GitHub App installation tokens are short-lived, normally about 1 hour. Treat startup minting as only the first plate out of the kitchen, not durable auth.

Startup must treat GitHub App credentials as authoritative:

- `GITHUB_APP_ID`
- `GITHUB_APP_INSTALLATION_ID`
- `GITHUB_APP_PRIVATE_KEY_PATH`

If those three exist and the key file is readable, mint a fresh installation token on startup and overwrite `GITHUB_TOKEN` and `GH_TOKEN`. Do not skip minting just because a token is already present in the env file; that can preserve a stale token across redeploys. Static `GITHUB_TOKEN` / `GH_TOKEN` should only be fallback when App credentials are incomplete.

Also provide on-demand refresh for runtime GitHub operations. For Patrick on exe.dev, the durable pattern is:

- Generate `/var/data/hermes/bin/github-app-token.py` to mint/cache an installation token and refresh when near expiry.
- Generate `/var/data/hermes/bin/github-app-askpass.sh` so raw HTTPS git calls fetch a fresh token at password-prompt time.
- Generate a `/var/data/hermes/bin/gh` wrapper that refreshes the token, rewrites `$HOME/.config/gh/hosts.yml`, then execs real `/usr/bin/gh`.
- Put `/var/data/hermes/bin` before `/usr/bin` in both generated `.env` and the gateway child `PATH`.
- Explicitly export `GIT_ASKPASS=/var/data/hermes/bin/github-app-askpass.sh` and `GIT_TERMINAL_PROMPT=0` into the gateway child env, not just the generated `.env` file.

Runtime `SOUL.md`, profile `.env`, generated config, and helper scripts are overwritten on restart/deploy. Permanent fixes belong in the wrapper source (`start.py` / deploy files), then redeploy and commit the source change so the next deploy does not revert the fix.

## Keep Patrick/Patapop skills aligned with auth runtime

When fixing GitHub App auth, also update the Patrick repo's own runtime skills, not just the wrapper code. The runtime should mint/refresh tokens automatically; Patrick and Patapops need recovery instructions, not a manual token-minting workflow.

Patch and deploy these files when auth behavior changes:

- `hermes-patrick/skills/patrick-kanban-orchestrator/SKILL.md`
- `hermes-patrick/skills/patapop-coding-worker/SKILL.md`

Required skill guidance:

- GitHub App installation tokens expire hourly; do not treat `GH_TOKEN` / `GITHUB_TOKEN` as durable.
- Do not run `gh auth login`, switch to SSH, or ask the human for GitHub credentials.
- Use the `gh` wrapper on `PATH`; it refreshes the App token and rewrites `~/.config/gh/hosts.yml` before execing `/usr/bin/gh`.
- Use HTTPS git with `GIT_ASKPASS=/var/data/hermes/bin/github-app-askpass.sh` and `GIT_TERMINAL_PROMPT=0`.
- On `Bad credentials` / 401, retry once with the same `gh` or HTTPS git command so the helper can refresh. If it still fails, inspect `/var/data/hermes/bin/github-app-token.py --write-gh-hosts` and report the helper error.

After patching, commit/push the skill changes and redeploy Patrick. Verify live copies under `/var/data/hermes/skills/` and `/var/data/hermes/profiles/<patapop>/skills/` contain the new guidance; otherwise the running agent will keep following stale advice even though the code is fixed.

## Container env vs generated Hermes env

A plain `docker compose exec hermes-patrick env` shows the container process environment, not necessarily the generated Hermes runtime `.env` used by terminal sessions and Patapop profiles.

For GitHub verification, source the generated env explicitly:

```bash
set -a; . /var/data/hermes/.env; set +a
```

Then verify:

```bash
gh auth status
gh api /installation/repositories --jq '{total_count, repos: [.repositories[].full_name]}'
```

A healthy App installation token usually shows `patrick-hermes-bot[bot]`, a `ghs_` token prefix, and the installed repository list.

Also verify worker profiles because Patapops run under their own `HERMES_HOME`:

```bash
for p in patapop-1 patapop-2 patapop-3 patapop-reviewer; do
  set -a; . "/var/data/hermes/profiles/$p/.env"; set +a
  python - <<'PY'
import os
print(os.environ.get('HERMES_HOME'))
print(bool(os.environ.get('GH_TOKEN')), bool(os.environ.get('GITHUB_TOKEN')))
print((os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN') or '')[:4])
print(os.environ.get('GITHUB_APP_PRIVATE_KEY_PATH'))
PY
done
```

Expected: tokens set, prefix `ghs_`, key path remapped to `/run/patrick-env/...` when the host env dir is mounted read-only.

## Terminal sandbox credential scrubber

Hermes terminal sandboxes may intentionally refuse to pass GitHub credential-looking env vars from generated config (`GITHUB_TOKEN`, `GH_TOKEN`, `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, `GITHUB_APP_PRIVATE_KEY_PATH`) with a warning about provider credential scrubbing / GHSA-rhgp-j443-p4rf. This can create a confusing split:

- A manual shell works after `set -a; . /var/data/hermes/.env; set +a`.
- Patrick or Patapop terminal tools still fail with `Invalid username or token` because the token env was scrubbed.

Do not weaken the scrubber. Make auth work without env passthrough:

1. Generate `GIT_ASKPASS` so it first uses token env if present, but falls back to reading the generated runtime `.env` directly (`/var/data/hermes/.env`) and printing `GITHUB_TOKEN`/`GH_TOKEN` for password prompts.
2. Generate gh CLI config at startup (`$HOME/.config/gh/hosts.yml`) with the freshly minted App installation token so `gh auth status`, `gh pr create`, etc. work even when `GH_TOKEN` is scrubbed from terminal env.
3. Verify the actual failure mode with token env removed:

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

Expected: gh reports `patrick-hermes-bot[bot]`, `git ls-remote` succeeds, and dry-run push succeeds without token env vars.

## Verification for hourly-token failures

When Patrick's GitHub auth “worked after deploy, then failed again,” suspect expired GitHub App installation tokens before chasing permissions. Verify the exact live state:

```bash
# Inside hermes-patrick container
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/ready

# Force the on-demand path, not just startup env
rm -f /var/data/hermes/.github_app_token.json
/var/data/hermes/bin/github-app-token.py --write-gh-hosts >/tmp/patrick.token
python - <<'PY'
from pathlib import Path
import json, time
t = Path('/tmp/patrick.token').read_text().strip()
cache = json.loads(Path('/var/data/hermes/.github_app_token.json').read_text())
print('prefix', t[:4], 'len', len(t), 'expires_in_sec', int(cache['expires_epoch'] - time.time()))
PY

# gh must go through the wrapper, and git must go through askpass
/var/data/hermes/bin/gh api /installation/repositories --jq '.total_count'
/var/data/hermes/bin/gh repo view pathway-intelligence/patricia --json nameWithOwner --jq .nameWithOwner
GIT_ASKPASS=/var/data/hermes/bin/github-app-askpass.sh \
  GIT_TERMINAL_PROMPT=0 \
  git ls-remote https://github.com/pathway-intelligence/patricia.git HEAD

# Confirm generated env and live gateway child env match
 grep -E '^(PATH|GIT_ASKPASS|GIT_TERMINAL_PROMPT)=' /var/data/hermes/.env
pid=$(pgrep -f 'hermes gateway run' | head -1)
tr '\0' '\n' < /proc/$pid/environ | grep -E '^(PATH|GIT_ASKPASS|GIT_TERMINAL_PROMPT)='
```

Expected: token prefix `ghs_`, roughly 3600 seconds of lifetime after forced refresh, repository count from `gh api`, `git ls-remote` returns HEAD, generated `.env` and gateway child env both put `/var/data/hermes/bin` on `PATH` and include `GIT_ASKPASS`/`GIT_TERMINAL_PROMPT`.

## Push-blocker review recipe

When a Patapop says `git push` is blocked by GitHub auth, do not accept the stale blocker blindly after auth changes. Re-run inside the worker checkout from the same auth path workers use. Prefer the scrubbed-env probes above; sourcing `/var/data/hermes/.env` proves the token exists but does not prove Patrick's terminal sandbox can push.

```bash
cd /workspace/<worker-worktree>
env -u GH_TOKEN -u GITHUB_TOKEN \
  GIT_ASKPASS=/var/data/hermes/bin/github-app-askpass.sh \
  GIT_TERMINAL_PROMPT=0 \
  git ls-remote origin HEAD
env -u GH_TOKEN -u GITHUB_TOKEN \
  GIT_ASKPASS=/var/data/hermes/bin/github-app-askpass.sh \
  GIT_TERMINAL_PROMPT=0 \
  git push -u origin HEAD
git status -sb
git rev-list --count @{u}..HEAD
```

If push succeeds, update the Kanban task/comment with the branch URL/status and keep any unrelated validation blockers separate. Keep labels clean: push blocker = GitHub auth/transport; build blocker = disk/Next; browser blocker = dev-server/browser runtime. Do not collapse them into one mushy blocker.

## Checking whether Patrick can merge or push to `main`

Useful read checks:

```bash
gh api /installation/repositories --jq '.repositories[] | {full_name, permissions, default_branch}'
gh api repos/pathway-intelligence/<repo>/branches/main --jq '{name, protected}'
gh api repos/pathway-intelligence/<repo>/branches/main/protection --jq '{required_status_checks, required_pull_request_reviews, restrictions}'
```

If branch-protection details return `Resource not accessible by integration`, the App does not have admin/rules visibility. That is useful evidence, but it does not prove every bypass setting.

Caveat: `git push --dry-run` can be optimistic against GitHub branch protection. It may show a synthetic push would update `main` even though the real server-side protected-branch rule would reject an actual push or merge. Treat dry-run as an auth/transport probe, not definitive branch-protection proof.

Safer conclusion pattern:

- `main protected: false` + synthetic dry-run to `main` looks accepted => direct push is likely possible; protect the branch if that matters.
- `main protected: true` + App cannot read protection details => App likely cannot bypass protection unless explicitly listed in bypass allowances; cannot prove bypass absence without an admin/user who can inspect rules or a controlled test PR.
- User lacking admin/owner merge rights does not automatically prove the App lacks bypass; GitHub Apps can be separately allowed. Check bypass rules if possible.

## Recommended App permissions for coding workers

For branch-producing coding workers, App permissions should generally be:

- Contents: Read/write
- Pull requests: Read/write
- Issues: Read/write if PR conversations/comments need it
- Checks / statuses / actions: read-only as needed for CI inspection
- Administration / rules / secrets / environments / deployments write / workflows write: no access unless explicitly requested

Workers should produce branches/PRs. Protected-branch merge should remain with humans or an explicitly authorized integrator path.
