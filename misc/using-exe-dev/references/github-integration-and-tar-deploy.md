# exe.dev GitHub integration and tar-stream deploy fallback

Use this when deploying code to an exe.dev VM and VM-side `git clone` from an internal `*.int.exe.xyz` repository URL fails.

## Symptom

A deploy script SSHes into the VM and tries to clone/fetch a private repo using an exe.dev internal URL, then fails with something like:

```text
remote: integration not found or not attached to this VM
fatal: unable to access 'https://<integration>.int.exe.xyz/<owner>/<repo>.git/': The requested URL returned error: 403
```

This means SSH to the VM works, but the VM does not have the relevant exe.dev GitHub integration attached. It is not an SSH-host problem.

## Primary fix: attach GitHub integration

Check integration commands:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exe.dev help integrations
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exe.dev integrations list
```

If GitHub is not connected yet:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exe.dev integrations setup github
```

This returns a browser URL. A GitHub org/repo owner may need to authorize the integration.

After GitHub is connected, attach the repo integration to the VM:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exe.dev integrations add github \
  --name=<integration-name> \
  --repository=<owner>/<repo> \
  --attach=vm:<vm-name>
```

Example:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exe.dev integrations add github \
  --name=pathway-intelligence-patricia \
  --repository=pathway-intelligence/patricia \
  --attach=vm:hermes-patrick
```

## Backup fix: tar-stream local checkout to VM

If the user cannot authorize the GitHub integration, bypass VM-side Git entirely. Stream the local repo checkout over SSH, then run the VM deploy script with a skip-git flag.

Pattern:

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
   SKIP_GIT=1 bash path/to/deploy.sh local-tar-deploy'
```

For deploy scripts that use app-specific env names, set those exactly, e.g. `PATRICK_SKIP_GIT=1`, not a generic `SKIP_GIT`.

## macOS tar noise

On macOS, tar may produce repeated warnings on the Linux VM:

```text
tar: Ignoring unknown extended header keyword 'LIBARCHIVE.xattr.com.apple.provenance'
```

These are usually harmless extended-attribute warnings. Use `COPYFILE_DISABLE=1` when creating the tar stream to reduce Apple metadata. Do not treat these warnings as the deploy failure unless a later command exits non-zero.

## Docker context pitfall with root .dockerignore

If Docker build output shows an absurdly tiny context, e.g.:

```text
transferring context: 2B
COPY <new-dir>/requirements.txt ...: not found
```

check the root `.dockerignore`. A common pattern is:

```dockerignore
*
!existing-runtime/
!existing-runtime/**
```

When adding a sibling runtime, explicitly allow it too:

```dockerignore
!new-runtime/
!new-runtime/**
```

Then add runtime-specific excludes for env files, data/workspace mounts, pycache, and test caches.
