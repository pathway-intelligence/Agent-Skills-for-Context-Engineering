# Hermes wrapper deploys on exe.dev VMs

Use this when deploying a Dockerized Hermes wrapper service to an exe.dev VM, especially when GitHub integration or Doppler is not available yet.

## GitHub integration vs tar-stream deploy

If the VM-side deploy script clones from an exe.dev internal Git URL and fails with:

```text
integration not found or not attached to this VM
fatal: unable to access 'https://...int.exe.xyz/...git/': The requested URL returned error: 403
```

that is not an SSH problem. The VM can be reached, but exe.dev's GitHub integration is not connected/attached to that VM or repository. Owner access may be required to attach it.

Backup path: stream the local checkout over SSH and set the deploy script to skip Git:

```bash
COPYFILE_DISABLE=1 tar \
  --exclude='.git' \
  --exclude='.venv' \
  --exclude='node_modules' \
  --exclude='**/__pycache__' \
  -czf - . | ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@<vm>.exe.xyz \
  'set -euo pipefail
   app_root="/srv/<app>"
   checkout_dir="$app_root/deploy-checkouts/<app>"
   tmp_dir="$app_root/deploy-checkouts/<app>.tmp.$$"
   mkdir -p "$app_root/deploy-checkouts"
   rm -rf "$tmp_dir"
   mkdir -p "$tmp_dir"
   tar -xzf - -C "$tmp_dir"
   rm -rf "$checkout_dir"
   mv "$tmp_dir" "$checkout_dir"
   cd "$checkout_dir"
   APP_SKIP_DOPPLER=1 APP_SKIP_GIT=1 APP_DEPLOY_COMMIT="local" bash path/to/deploy.sh "local"'
```

Prefer committing a repo-local helper script (e.g. `scripts/deploy-<app>-tar.sh`) once this pattern is needed; it prevents accidentally running the old Git-clone path.

## Manual env mode without Doppler

If Doppler is not ready, make deploy scripts support a manual env file:

- `APP_SKIP_DOPPLER=1`
- `/srv/<app>/env/<app>.env`

The deploy script should validate required keys from that file, skip Doppler token download, and pass the env file into Docker Compose.

## VM filesystem prerequisites

If deployment fails with:

```text
mkdir: cannot create directory '/srv/<app>/deploy-checkouts': Permission denied
```

run on the VM:

```bash
sudo mkdir -p /srv/<app>/deploy-checkouts /srv/<app>/env /srv/<app>/data/hermes /srv/<app>/workspace
sudo chown -R exedev:exedev /srv/<app>
chmod 700 /srv/<app>/env /srv/<app>/deploy-checkouts
```

## Docker build context pitfall

If Docker shows a tiny context (e.g. `transferring context: 2B`) and errors like:

```text
COPY <service>/requirements.txt ... not found
COPY <service> ... not found
```

check the root `.dockerignore`. It may be excluding everything except another wrapper directory. Add explicit include rules for the new service directory:

```dockerignore
*
!hermes-existing/
!hermes-existing/**
!hermes-new/
!hermes-new/**
```

then add service-specific excludes for `.env`, data, workspace, cache, and pyc files.

## Port collisions

If Docker fails with:

```text
Bind for 0.0.0.0:8080 failed: port is already allocated
```

use a different host-side health port while keeping the container port unchanged, e.g. map `127.0.0.1:8081:8080` and update health checks to poll `127.0.0.1:8081`.

## macOS tar xattr warnings

Warnings like:

```text
tar: Ignoring unknown extended header keyword 'LIBARCHIVE.xattr.com.apple.provenance'
```

come from macOS extended attributes in the archive. They are noisy but usually harmless. Use `COPYFILE_DISABLE=1` on the local tar command to reduce them.

## Wrapper config source of truth

For Dockerized Hermes wrappers that generate `config.yaml` from env at startup, the durable source of truth is the VM env file, not manual `hermes model` changes inside the container. Manual in-container auth/config can be useful for temporary testing, but redeploy/restart may regenerate config from `/srv/<app>/env/<app>.env` and overwrite it.
