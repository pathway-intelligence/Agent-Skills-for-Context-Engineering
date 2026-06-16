# Patricia staging manual deploy pattern

Use this as a concrete example when GitHub Actions cannot run and the user asks to deploy a Patricia PR to staging via SSH.

## Target shape

- Host: `exedev@patricia-staging.exe.xyz`
- SSH key: `~/.ssh/id_exe` with `-o IdentitiesOnly=yes`
- App root: `/srv/patricia`
- Streamed checkout: `/srv/patricia/deploy-checkouts/patricia`
- VM-side script: `hermes-patricia/deploy/exe-dev/deploy-patricia.sh`
- Staging-specific env: `PATRICIA_REQUIRE_TELEGRAM=0`
- Stream deploy env: `PATRICIA_SKIP_GIT=1 PATRICIA_DEPLOY_COMMIT=<local_sha>`
- Health port: `127.0.0.1:8080`

## Preflight

```bash
git fetch origin pull/<PR>/head:pr-<PR> --force
git checkout pr-<PR>
commit=$(git rev-parse HEAD)
bash -n hermes-patricia/deploy/exe-dev/deploy-patricia.sh
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new exedev@patricia-staging.exe.xyz '
  set -euo pipefail
  hostname
  test -s /srv/patricia/doppler-tokens/prd.token && echo token_present || echo token_missing
  docker --version
  docker compose version
'
```

Do not print the token. `token_present` is enough.

## Deploy command

```bash
commit=$(git rev-parse HEAD)
tar \
  --exclude='.git' \
  --exclude='hermes-patricia/.env' \
  --exclude='hermes-patricia/data' \
  --exclude='hermes-patricia/workspace' \
  -czf - . | ssh -i ~/.ssh/id_exe \
  -o IdentitiesOnly=yes \
  exedev@patricia-staging.exe.xyz \
  "set -euo pipefail
   app_root=\"\${PATRICIA_APP_ROOT:-/srv/patricia}\"
   checkout_dir=\"\$app_root/deploy-checkouts/patricia\"
   tmp_dir=\"\$app_root/deploy-checkouts/patricia.tmp.\$\$\"
   mkdir -p \"\$app_root/deploy-checkouts\"
   rm -rf \"\$tmp_dir\"
   mkdir -p \"\$tmp_dir\"
   tar -xzf - -C \"\$tmp_dir\"
   rm -rf \"\$checkout_dir\"
   mv \"\$tmp_dir\" \"\$checkout_dir\"
   cd \"\$checkout_dir\"
   PATRICIA_REQUIRE_TELEGRAM=0 PATRICIA_SKIP_GIT=1 PATRICIA_DEPLOY_COMMIT=\"$commit\" bash hermes-patricia/deploy/exe-dev/deploy-patricia.sh \"$commit\""
```

## Verification

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@patricia-staging.exe.xyz '
  set -euo pipefail
  cd /srv/patricia/deploy-checkouts/patricia/hermes-patricia/deploy/exe-dev
  curl -fsS http://127.0.0.1:8080/health
  curl -fsS http://127.0.0.1:8080/ready
  docker compose -p hermes-patricia ps hermes-patricia
  docker compose -p hermes-patricia logs --tail=60 hermes-patricia
'
```

If the checkout was streamed with `.git` excluded, `git rev-parse` on the VM will not work. Verify changed content instead:

```bash
sha256sum hermes-patricia/skills/customer-task-management.md | cut -d' ' -f1
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@patricia-staging.exe.xyz \
  'sha256sum /srv/patricia/deploy-checkouts/patricia/hermes-patricia/skills/customer-task-management.md | cut -d" " -f1'
```

The hashes should match.

## Expected non-errors

- Linux tar may print many `Ignoring unknown extended header keyword 'LIBARCHIVE.xattr.com.apple.provenance'` lines when receiving a tarball from macOS. Treat as noise if extraction and deploy complete.
- Public `https://patricia-staging.exe.xyz/health` can redirect to exe.dev login. VM-local `curl http://127.0.0.1:8080/health` is the authoritative check.
