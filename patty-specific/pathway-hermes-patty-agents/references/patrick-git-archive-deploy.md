# Patrick exe.dev committed-tree deploy hygiene

Use this when deploying `hermes-patrick` from a local branch to the exe.dev VM, especially when the VM checkout was created by tar/rsync rather than `git clone`.

## Why this matters

Patrick's deploy checkout at `/srv/patrick/deploy-checkouts/patrick` may be a pre-synced tar checkout with no `.git/`. In that case the normal deploy script path can fail when it tries to clone into an existing non-empty directory.

Also, local untracked files such as `.hermes/` plans should not be accidentally shipped to the VM. Deploy from the committed tree, not from the dirty working directory.

## Safe pattern

1. Commit and push only the intended files.
2. Deploy using `git archive HEAD` so only tracked committed files are streamed.
3. On the VM, replace only `/srv/patrick/deploy-checkouts/patrick` with the archive contents.
4. Run the existing deploy script in pre-synced/manual-env mode:
   - `PATRICK_SKIP_DOPPLER=1`
   - `PATRICK_SKIP_GIT=1`
   - `PATRICK_DEPLOY_COMMIT=<short-sha>`

Example shape:

```bash
DEPLOY_COMMIT="$(git rev-parse --short HEAD)"
git archive --format=tar.gz HEAD | ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@hermes-patrick.exe.xyz "set -euo pipefail
  app_root=/srv/patrick
  checkout_dir=\"\$app_root/deploy-checkouts/patrick\"
  tmp_dir=\"\$app_root/deploy-checkouts/patrick.tmp.\$\$\"
  mkdir -p \"\$app_root/deploy-checkouts\"
  sudo rm -rf \"\$tmp_dir\"
  mkdir -p \"\$tmp_dir\"
  tar -xzf - -C \"\$tmp_dir\"
  sudo rm -rf \"\$checkout_dir\"
  mv \"\$tmp_dir\" \"\$checkout_dir\"
  cd \"\$checkout_dir\"
  PATRICK_SKIP_DOPPLER=1 PATRICK_SKIP_GIT=1 PATRICK_DEPLOY_COMMIT=\"$DEPLOY_COMMIT\" bash hermes-patrick/deploy/exe-dev/deploy-patrick.sh \"$DEPLOY_COMMIT\"
"
```

## Root-owned checkout cruft

If replacing the checkout fails with permission errors under the checkout, inspect before deleting. A known safe cleanup target is root-owned junk inside the deploy checkout, e.g. `/srv/patrick/deploy-checkouts/patrick/hermes-patrick/data/hermes`.

Do not confuse that with the persistent runtime volume:

- checkout junk: `/srv/patrick/deploy-checkouts/patrick/hermes-patrick/data/...`
- persistent Hermes state: `/srv/patrick/data/hermes`

Never delete `/srv/patrick/data/hermes` during a deploy unless the user explicitly asks to wipe Patrick's runtime state.

## Post-deploy verification

Verify the deployed runtime, not just the build:

```bash
curl -fsS http://127.0.0.1:8081/health
curl -fsS http://127.0.0.1:8081/ready
cd /srv/patrick/deploy-checkouts/patrick/hermes-patrick/deploy/exe-dev
docker compose -p hermes-patrick ps
docker compose -p hermes-patrick exec -T hermes-patrick python -c 'import yaml; print(yaml.safe_load(open("/var/data/hermes/config.yaml")).get("approvals", {}).get("mode"))'
```

For persona/skill edits, grep runtime generated files inside the container after deploy so stale dashboard/runtime copies do not mask repo changes:

```bash
docker compose -p hermes-patrick exec -T hermes-patrick sh -lc 'grep -E "extremely Gen-Z|more chatty than Slack|15-30 minutes" /var/data/hermes/SOUL.md /var/data/hermes/skills/patrick-kanban-orchestrator/SKILL.md || true'
```
