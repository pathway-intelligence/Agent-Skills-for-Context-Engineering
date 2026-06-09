# Tar-stream deploy fallback for exe.dev VMs

Use this when a VM cannot clone a private repo because the exe.dev GitHub integration is missing, owner-only, or not attached to the VM.

## Symptom

Manual deploy script reaches a VM-side `git clone` and fails with something like:

```text
integration not found or not attached to this VM
fatal: unable to access 'https://<integration>.int.exe.xyz/<owner>/<repo>.git/': The requested URL returned error: 403
```

That means SSH to the VM is fine, but the VM cannot fetch the repository through exe.dev's internal Git integration.

## Fallback pattern

Instead of letting the VM clone, stream the local checkout over SSH and run the deploy script with a skip-git flag:

```bash
COPYFILE_DISABLE=1 tar \
  --exclude='.git' \
  --exclude='.env' \
  --exclude='node_modules' \
  --exclude='.venv' \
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
   SKIP_GIT=1 SKIP_DOPPLER=1 DEPLOY_COMMIT="local" bash path/to/deploy.sh "local"'
```

Adapt the environment variable names to the app (`PATRICK_SKIP_GIT`, `PATRICK_SKIP_DOPPLER`, etc.). The critical bit is: pre-sync the checkout, then set the deploy script's skip-git flag so it does not clone into the already-populated directory.

## macOS tar noise

macOS may emit many warnings on the VM:

```text
tar: Ignoring unknown extended header keyword 'LIBARCHIVE.xattr.com.apple.provenance'
```

These are usually harmless xattr/provenance metadata warnings. Use `COPYFILE_DISABLE=1` and exclude local caches to reduce the noise. Do not chase these warnings unless the deploy exits non-zero.

## Docker build context pitfall

If the Docker build reports a tiny context (for example `transferring context: 2B`) and `COPY <app>/...` fails with `not found`, inspect the root `.dockerignore`. A common pattern is:

```dockerignore
*
!some-existing-app/
!some-existing-app/**
```

When adding a sibling app/runtime, add matching allowlist entries:

```dockerignore
!new-app/
!new-app/**
```

Then add app-specific excludes for env files, data, workspaces, pycache, and build artifacts.

## Port collision pitfall

If container startup fails with:

```text
Bind for 0.0.0.0:8080 failed: port is already allocated
```

The image built successfully; the host port is already occupied. Change the host-side bind, not necessarily the container port, for example:

```yaml
ports:
  - "127.0.0.1:8081:8080"
```

Update the deploy script health URL to probe the new host port.
