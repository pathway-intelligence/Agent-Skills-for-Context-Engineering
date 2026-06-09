---
name: using-exe-dev
description: Guides working with exe.dev VMs. Use when the user mentions exe.dev, exe VMs, *.exe.xyz, or tasks involving exe.dev infrastructure.
---

# About

exe.dev provides Linux VMs with persistent disks, instant HTTPS, and built-in auth. All management is via SSH.

## Documentation

- Docs index: https://exe.dev/docs.md
- All docs in one page (big!): https://exe.dev/docs/all.md

The index is organized for progressive discovery: start there and follow links as needed.

## Reaching a PRIVATE VM from a server (machine auth)

Every VM's web port sits behind exe.dev's HTTPS auth proxy. In `private` mode it
authenticates a browser session, so a server-to-server request 401s
(`www-authenticate: Bearer, Basic`, `GET /` → 307 `/__exe.dev/login`). To call a
private VM from another server/CI/Vercel WITHOUT making it public, mint a per-VM
token (`ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=<unique> --json`) and
send it as `X-Exedev-Authorization: Bearer ***. Tokens are PER-VM, labels must be
unique, and `share add-link` is browser-only (not machine auth). Full detail,
gotchas, and the proxy-port mismatch diagnosis: `references/vm-tokens-and-private-proxy-auth.md`.

## Quick reference

```
ssh exe.dev help             # show commands
ssh exe.dev help <command>   # show command details
ssh exe.dev new --json       # create VM
ssh exe.dev ls --json        # list VMs
ssh exe.dev rm <vm>          # delete VM
ssh <vm>.exe.xyz             # connect to VM
scp file.txt <vm>.exe.xyz:~/ # transfer file
```

## Private VM + machine (server-to-server) access — VM tokens

A VM in `Private` mode puts exe.dev's HTTPS auth proxy in front of it. That proxy
is BROWSER-oriented: unauthenticated requests get `307` → `/__exe.dev/login`, and
a raw API/POST call gets `401 invalid or missing authentication` with header
`www-authenticate: Bearer, Basic`. This is exe.dev's wall, NOT your app — the
request never reaches your container. A common confusion: outbound connections
(e.g. a Telegram bot the VM dials out to) keep working while INBOUND server calls
(Vercel, CI, another backend) 401 at the wall.

You do NOT have to `share set-public` to let a server in. exe.dev issues a
VM-scoped bearer token the proxy honors for machine callers:

```bash
ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=<label> --json
# -> {"fingerprint":..., "namespace":"v0@<vm>.exe.xyz", "token":"exe1...."}
```

- The signing namespace `v0@<vm>.exe.xyz` SCOPES the token to that one VM. A token
  minted for a different VM is rejected by the target wall — a frequent "I set the
  token but it STILL 401s" cause.
- Send it as header `X-Exedev-Authorization: Bearer *** (preferred; the proxy
  consumes and strips it). `Authorization: Bearer` is the deprecated equivalent.
  Basic auth (password = token) works for git over HTTPS.
- `share add-link` is NOT this. It returns a `?share=TOKEN` URL that sets a browser
  COOKIE after the login redirect; a raw machine POST with `?share=` or
  `Cookie: exedev_share=` still 401s. Don't use it as an API credential.
- Capture the token cleanly with `--json` + a JSON parser; quoting/regex scraping
  of the human output frequently truncates it (looks set but is mangled/empty).

Read-only probe to prove a token passes the wall:

```bash
curl -sS -o /dev/null -w '%{http_code}\n' \
  -H "X-Exedev-Authorization: Bearer *** https://<vm>.exe.xyz/
# 401 = wrong/blank/mis-scoped token   307 = browser redirect (unauth)
# 200/501/503 = token PASSED the wall; you're now hitting the backend
```

Once the wall passes, a residual `503`/`501` is a backend/proxy-port problem
(`share show <vm>` proxy port must match what's actually listening on the VM),
not auth. Docs: `/docs/https-tokens-for-vms` and
`/docs/https-api-local-key#vm-tokens-via-local-signing`.

### Serving a Hermes gateway's chat API from a private VM

If the goal is to drive a Hermes agent over HTTP (web `/patty`-style chat) from a
server, clearing the token wall is only step 1. A Hermes gateway by default
publishes ONLY a GET-only health server on its HTTP port (POST → `501` with a
plain Python page) — that is not the chat API. You must enable Hermes's built-in
`api_server` platform (`API_SERVER_ENABLED=true`, `API_SERVER_HOST=0.0.0.0`,
`API_SERVER_PORT`, `API_SERVER_KEY`), publish its port to the proxied host port,
and have the caller POST `/v1/chat/completions` (model `hermes-agent`) with BOTH
`X-Exedev-Authorization` (wall) and `Authorization: Bearer <api-key>` (app). Full
pattern, the 4-layer debug order, the SSE→NDJSON translation, and the
stale-`HERMES_API_SERVER_*` gotcha: `references/hermes-api-server-behind-private-vm.md`.

## Disk sizing and cleanup

Check VM disk from the VM shell:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@<vm>.exe.xyz \
  'df -h / /srv 2>/dev/null; docker system df; sudo du -xh --max-depth=2 /srv 2>/dev/null | sort -h | tail -30'
```

Resize disk from the exe.dev lobby, not inside the VM:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exe.dev resize <vm-name> --disk=50GB
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@<vm>.exe.xyz 'df -h /'
```

`--disk` is the new total disk size, not an amount to add, and it must be larger than the current disk. For Dockerized Hermes coding agents with multiple git worktrees and Next.js builds, 25GB is usually too tight; 50GB is a practical minimum and 75GB reduces repeated ENOSPC failures. Before resizing or when doing emergency cleanup, check Docker first:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@<vm>.exe.xyz \
  'docker builder prune -f; docker image prune -f; docker volume prune -f; df -h /; docker system df'
```

## Dockerized Hermes wrapper deploys

For Dockerized Hermes gateway/wrapper services on exe.dev, especially when GitHub integration or Doppler is not ready, see `references/hermes-wrapper-deploys.md`. It covers:

- distinguishing SSH success from VM-side Git integration 403s
- tar-stream deploys with `*_SKIP_GIT=1`
- manual env-file mode with `*_SKIP_DOPPLER=1`
- `/srv/<app>` permission setup
- root `.dockerignore` build-context pitfalls
- host-port collisions and health-check ports
- macOS tar xattr warning noise
- why wrapper-generated Hermes config should treat the VM env file as source of truth

Every VM gets `https://<vm>.exe.xyz/` with automatic TLS.

## Reaching a PRIVATE VM's HTTP server from another server (machine auth)

If a server-to-server call (Vercel, CI, another backend) to a `private` VM's HTTP endpoint
gets **401 `invalid or missing authentication`** + `www-authenticate: Bearer, Basic` (and
`GET /` 307s to `/__exe.dev/login`), the exe.dev proxy is blocking the machine call — the
request never reaches your container. You do NOT need `share set-public`: mint a VM-scoped
token (`ssh exe.dev ssh-key generate-api-key --vm=<vm> --json`) and send it as
`X-Exedev-Authorization: Bearer ***. See
`references/private-vm-http-machine-auth.md` for the full pattern, the silent-empty-token
gotcha, and why `share add-link` is browser-only.

## Checking and resizing VM disk/resources

Use the exe.dev lobby for account/plan allocation, and the VM shell for filesystem reality. Keep these separate:

```bash
# Account / team limits and pooled usage
ssh exe.dev billing plan
ssh exe.dev billing usage
ssh exe.dev ls
ssh exe.dev help resize

# VM-side filesystem and Docker usage
ssh <vm>.exe.xyz 'df -h / /srv /srv/<app>/workspace; docker system df'
```

`billing plan` shows the pool (for example 100 GB pooled disk on Team Small). `billing usage` may show the current VM allocation/usage (for example `22.9 GB / 25 GB`). If a single VM is capped at 25 GB but the plan pool is larger, resize that VM; do not confuse the plan pool with the VM's current filesystem size.

Resize syntax:

```bash
ssh exe.dev resize <vmname> --disk=50GB
ssh exe.dev resize <vmname> --cpu=4 --memory=8GB --disk=75GB
```

`--disk` is the new total size, not the amount to add, and must be larger than the current size. After resizing/restarting, verify inside the VM with `df -h /` and check app health/readiness.

For Dockerized Next/Hermes coding agents, 25 GB is often too small once Docker images, build cache, shared `node_modules`, and multiple worktrees exist. Prefer at least 50 GB when the plan pool allows it.

## GitHub integration for VM-side clones

If a deploy script running on the VM tries to clone an exe.dev internal Git URL like
`https://<integration>.int.exe.xyz/<owner>/<repo>.git` and fails with:

```
integration not found or not attached to this VM
fatal: unable to access ... 403
```

then SSH to the VM is working; the missing piece is the exe.dev GitHub integration. Set it up from the exe.dev lobby, not inside the VM:

```
ssh exe.dev integrations setup github
# open the returned browser URL and connect GitHub / grant repo access
ssh exe.dev integrations add github \
  --name=<integration-name> \
  --repository=<owner>/<repo> \
  --attach=vm:<vm-name>
ssh exe.dev integrations list
```

Examples:

```
ssh exe.dev integrations add github \
  --name=pathway-intelligence-patricia \
  --repository=pathway-intelligence/patricia \
  --attach=vm:hermes-patrick
```

If the user needs to deploy before the integration is attached, bypass VM-side `git clone` by streaming the local checkout over SSH and running the VM deploy script with its “skip git” flag (if the project provides one). Pattern:

```
tar --exclude='.git' -czf - . | ssh <vm>.exe.xyz '
  set -euo pipefail
  app_root=/srv/<app>
  checkout_dir="$app_root/deploy-checkouts/<checkout>"
  tmp_dir="$checkout_dir.tmp.$$"
  mkdir -p "$(dirname "$checkout_dir")"
  rm -rf "$tmp_dir"
  mkdir -p "$tmp_dir"
  tar -xzf - -C "$tmp_dir"
  rm -rf "$checkout_dir"
  mv "$tmp_dir" "$checkout_dir"
  cd "$checkout_dir"
  SKIP_GIT=1 bash path/to/deploy.sh
'
```

This is a workaround for repository access only; it does not fix missing VM permissions, Docker, env files, or app-specific secrets.

## Reaching a PRIVATE VM from a server (machine auth through the proxy wall)

exe.dev's HTTPS proxy gates a `private` VM with a **browser** login flow (`GET /` →
`307 .../__exe.dev/login`, cookie session). A plain server-to-server request with only
`Authorization: Bearer <your-app-jwt>` is rejected at the edge with
`HTTP 401 invalid or missing authentication` + `www-authenticate: Bearer, Basic`
— it never reaches your container. This is the classic "works from my browser /
works on Telegram (outbound) but my backend's POST 401s" symptom.

Keep the VM private AND let a server in by sending a **VM token** in the
`X-Exedev-Authorization` header. Mint a VM-scoped token:

```bash
ssh exe.dev ssh-key generate-api-key --vm=<vm-name> --label=<purpose>
# token is scoped to ONLY that VM; minting it does NOT change private/public, port, or shares
```

Then have the caller send (proxy consumes + strips it before forwarding):

```
X-Exedev-Authorization: Bearer <vm-token>      # preferred
Authorization: Bearer <vm-token>               # deprecated alias
# Basic auth (password=token) also works for tools like git
```

Your server additionally receives `X-ExeDev-UserID`, `X-ExeDev-Email`, and (if the
token payload has a `ctx`) `X-ExeDev-Token-Ctx`. Docs: "HTTPS Tokens for VMs" /
"VM tokens via local signing" in https://exe.dev/docs/all.md.

Dead ends to avoid:
- `share add-link` → `?share=<token>` URL is **browser-only** (sets a cookie after
  redirect). It does NOT authenticate a raw server POST as a query param or cookie.
  If you mint one to test, revoke it: `ssh exe.dev share remove-link <vm> <token>`.
- `share set-public` works but is unnecessary if you control your own app-level auth;
  the VM token preserves `private`.
- `share show` may report a stale/cosmetic `port` (e.g. JSON `port:8000` vs dashboard
  `8080`); confirm the real listening port on the box (`ss -ltn`, `docker ps`) before
  blaming the port for a 401 — the auth wall, not the port, causes the 401.

## A tale of two SSH destinations

- **`ssh exe.dev <command>`** — the exe.dev lobby. A REPL for VM lifecycle, sharing, and configuration. Does not support scp, sftp, or arbitrary shell commands.
- **`ssh <vm>.exe.xyz`** — a direct connection to a VM. Full SSH: shell, scp, sftp, port forwarding, everything.

## Copying VMs for staging / branch deploy handoff

When a user wants to “copy” a VM, use the lobby `cp` command:

```bash
ssh exe.dev cp <source-vm> <new-vm-name>
# example
ssh exe.dev cp patricia patricia-staging
```

`cp` copies the existing VM as a VM clone, not merely a config stub. Treat it as copying the VM disk/filesystem contents plus resource config, with tags copied by default. Resource sizing can be overridden at copy time:

```bash
ssh exe.dev cp <source-vm> <new-vm-name> --cpu=4 --memory=8GB --disk=50GB
ssh exe.dev cp <source-vm> <new-vm-name> --copy-tags=false
```

Do **not** assume custom domains, HTTPS sharing, team SSH/Shelley access, or GitHub integration attachments are copied unless verified after the clone. The docs explicitly expose `--copy-tags`; they do not promise shares/domains/integrations. After cloning a staging VM for someone else to deploy to, set access deliberately:

```bash
# Team SSH + Shelley access
ssh exe.dev share access allow <new-vm-name>

# HTTPS/app access for a specific user
ssh exe.dev share add <new-vm-name> person@example.com
```

For “deploy this branch without merging to main,” prefer: clone prod/current VM to a staging name, grant the deployer access, then deploy the branch inside the staging VM or tar-stream the local branch to the staging VM with the existing skip-git deploy pattern. Keep production VM/main untouched until the branch is verified at `https://<new-vm-name>.exe.xyz/`.

## GitHub-backed deploys and tar-stream fallback

When a VM-side deploy script clones from an exe.dev internal Git URL and fails with `integration not found or not attached to this VM` / HTTP 403, the SSH host is usually fine — the VM lacks the GitHub integration for that repo. The owner/admin path is:

```bash
ssh exe.dev integrations setup github
ssh exe.dev integrations add github --name=<name> --repository=owner/repo --attach=vm:<vm-name>
```

If the user cannot attach the integration, bypass VM-side git entirely by streaming the local checkout over SSH and running the deploy script with its git step disabled. Pattern:

```bash
COPYFILE_DISABLE=1 tar \
  --exclude='.git' \
  --exclude='.venv' \
  --exclude='node_modules' \
  --exclude='**/__pycache__' \
  -czf - . | ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@<vm>.exe.xyz \
  'set -euo pipefail
   app_root=/srv/<app>
   checkout_dir="$app_root/deploy-checkouts/<app>"
   tmp_dir="$app_root/deploy-checkouts/<app>.tmp.$$"
   mkdir -p "$app_root/deploy-checkouts"
   rm -rf "$tmp_dir"
   mkdir -p "$tmp_dir"
   tar -xzf - -C "$tmp_dir"
   rm -rf "$checkout_dir"
   mv "$tmp_dir" "$checkout_dir"
   cd "$checkout_dir"
   SKIP_GIT=1 SKIP_DOPPLER=1 bash path/to/deploy.sh local-tar'
```

macOS tar may emit many `LIBARCHIVE.xattr.com.apple.provenance` warnings on Linux; they are noisy extended-attribute metadata, not the deploy failure. Use `COPYFILE_DISABLE=1` and exclude caches/dependencies to reduce the spam.

For Docker builds from a streamed repo, check root `.dockerignore`: if it starts with `*` and only re-includes one app directory, Docker will transfer a tiny context and `COPY <new-app>/...` will fail as “not found”. Add `!<new-app>/` and `!<new-app>/**` plus app-specific env/data/cache excludes.

## Working in non-interactive and sandboxed environments

Coding agents often run SSH in non-interactive shells or sandboxes. Common issues and workarounds:

**Private repo deploy without GitHub integration**: If a VM-side clone from an exe.dev internal Git URL fails with `integration not found or not attached to this VM` / HTTP 403, SSH is working but the GitHub integration is missing or owner-only. Use a tar-stream deploy fallback: stream the local checkout over SSH, write it into `/srv/<app>/deploy-checkouts/<app>`, and run the deploy script with its skip-git flag. See `references/tar-stream-deploy.md` for a complete pattern plus macOS tar, `.dockerignore`, and port-collision pitfalls.
## Working in non-interactive and sandboxed environments

Coding agents often run SSH in non-interactive shells or sandboxes. Common issues and workarounds:

**scp/sftp failures**: Ensure you're targeting `<vm>.exe.xyz` rather than `exe.dev`. Use ssh-based workarounds.

**Hung connections**: Non-interactive SSH can block on host key prompts with no visible output. Use `-o StrictHostKeyChecking=accept-new` on first connection to a new VM.

**SSH config**: Check whether both destinations are configured to use the right key:

```
Host exe.dev *.exe.xyz
  IdentitiesOnly yes
  IdentityFile ~/.ssh/id_ed25519
```

## Private GitHub repo deploys

If a VM-side deploy script clones an exe.dev internal Git URL such as `https://<integration>.int.exe.xyz/<owner>/<repo>.git` and fails with `integration not found or not attached to this VM` or HTTP 403, SSH is not the problem. The VM lacks the GitHub integration attachment.

Preferred fix when the user has owner/admin access:

```
ssh exe.dev integrations setup github
ssh exe.dev integrations add github --name=<name> --repository=<owner>/<repo> --attach=vm:<vm-name>
```

If only an owner can attach the integration and the current user cannot, use a tar-stream deploy fallback instead of asking the VM to `git clone`:

```
COPYFILE_DISABLE=1 tar \
  --exclude='.git' \
  --exclude='.env' \
  --exclude='node_modules' \
  -czf - . | ssh -i ~/.ssh/<key> -o IdentitiesOnly=yes exedev@<vm>.exe.xyz \
  'set -euo pipefail
   checkout_dir=/srv/<app>/deploy-checkouts/<app>
   tmp_dir="$checkout_dir.tmp.$$"
   mkdir -p "$(dirname "$checkout_dir")"
   rm -rf "$tmp_dir"
   mkdir -p "$tmp_dir"
   tar -xzf - -C "$tmp_dir"
   rm -rf "$checkout_dir"
   mv "$tmp_dir" "$checkout_dir"
   cd "$checkout_dir"
   SKIP_GIT=1 bash deploy.sh local-tar'
```

For `/srv/<app>` permission errors (`Permission denied` creating `/srv/...`), fix ownership on the VM first:

```
sudo mkdir -p /srv/<app>/deploy-checkouts /srv/<app>/env /srv/<app>/data /srv/<app>/workspace
sudo chown -R exedev:exedev /srv/<app>
```
