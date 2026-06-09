# exe.dev private wall + VM token: the E+ROSE "/patty STILL FAILED" debug

Concrete transcript of diagnosing `/patty` Smart Mode failing for ONE business
(E+ROSE) while Telegram worked and every other business worked, on a PRIVATE
exe.dev VM. The goal: keep the VM private, don't touch Telegram, still connect
web Smart Mode.

## Final root cause (in order of discovery)

1. Routing was actually CORRECT: deployed `feat/patty-hermes-web-routing-config`
   read `PATTY_HERMES_SERVICE_URLS`, business_id `3c773c27-…` mapped to the live
   VM `https://hermes-patty-erose.exe.xyz`. Container healthy, business env
   correctly linked (`PATTY_BUSINESS_ID=3c773c27…`, slug `e-rose`).
2. The failure was exe.dev's PRIVATE AUTH WALL (Door 1) rejecting Vercel's
   server-to-server POST. Every inbound `POST /api/chat/stream` got
   `401 invalid or missing authentication`, `www-authenticate: Bearer, Basic`,
   and `GET /` 307-redirected to `/__exe.dev/login`. The "hi" never reached the
   container — zero new log lines on the box when the user messaged.
3. The fix is `EXEDEV_VM_TOKEN`: a VM-scoped exe.dev token sent as
   `X-Exedev-Authorization: Bearer *** by `addExeDevAuthorizationHeader`
   (`my-app/src/utils/exedev-auth.js`). The token had been minted for the WRONG
   vm and/or set in the wrong place, and the local dev server had started before
   the token was added so it never loaded it.

## Two gates, never confuse them

- Door 1: exe.dev HTTPS auth proxy ("private"). Browser-oriented. 401s raw
  machine POSTs unless they carry a valid VM token.
- Door 2: app JWT (`PATTY_INTERNAL_JWT_SECRET`) inside the container.

Telegram = outbound, bypasses Door 1 entirely → that's why it kept working.

## Mechanism (from exe.dev docs /docs/all.md)

- `X-Exedev-Authorization: Bearer *** is the PREFERRED machine-auth header; the
  proxy consumes and strips it before forwarding. `Authorization: Bearer` is the
  deprecated equivalent. Basic auth (password = token) also works for git.
- VM tokens are scoped by signing namespace `v0@<VMNAME>.exe.xyz`. A token for
  another VM is rejected by the target wall.
- Mint: `ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=<l> --json`
  → returns `{fingerprint, label, namespace, token}`. Confirm `namespace`
  matches the target VM.
- `share add-link` ≠ machine auth. It returns `url=…?share=TOKEN` that sets a
  BROWSER cookie after the login redirect. A raw POST with `?share=` or a
  `Cookie: exedev_share=` still 401s. Don't use it as the API credential.
- exe1 VM tokens are LEGITIMATELY SHORT — `exe1.`-prefixed, ~31 chars total.
  This looks truncated/mangled but it is NOT; do not waste cycles re-minting or
  chasing a "capture bug" on token length. The real capture trap is shell
  quoting: interpolating `Bearer *** into an inline `curl -H "…$TOK…"` breaks
  (`curl: option -: is unknown` / `Could not resolve host: Bearer`). Capture with
  `--json | python -c '…[\"token\"]'` and build the header in Python
  (`subprocess.run([...,'-H', 'X-Exedev-Authorization: Bearer *** + tok, ...])`)
  or read it from the `.env.local` file rather than echoing it through bash.

## Empirical probe sequence (all read-only)

```bash
# 1. Is the wall the problem? (no token → 401, redirect to login)
curl -sS -o /dev/null -w '%{http_code}\n' https://<vm>.exe.xyz/            # 307
curl -sS -i -X POST https://<vm>.exe.xyz/api/chat/stream \
  -H 'Authorization: Bearer *** -d '{"message":"hi"}' | head             # 401

# 2. Mint a correctly-scoped token, capture cleanly (quoting bites you — use json + python)
TOK=$(ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=smoke --json \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')

# 3. Does the token pass the wall?
curl -sS -o /dev/null -w '%{http_code}\n' \
  -H "X-Exedev-Authorization: Bearer *** https://<vm>.exe.xyz/
#   401 = wrong/blank/mis-scoped token   307 = browser-redirect, still unauth
#   200/501/503 = token PASSED Door 1, now you're at the backend
```

If step 3 returns 503 (not 401), Door 1 is solved; the remaining issue is the
proxy port vs the container's listening port (see main SKILL "Triage" step 5 /
`exe-dev-smart-mode-vm.md`). The container listens on `127.0.0.1:8080`; the
exe.dev `share show` port must match it.

## Where EXEDEV_VM_TOKEN must live (the "STILL FAILED" trap)

- Deployed Vercel PREVIEW deploy → Vercel dashboard env, Preview scope. Editing
  laptop `.env.local` does nothing for a deployed preview.
- Local `next dev` → the `.env.local` of the EXACT worktree whose dev server is
  running. Pathway has many worktrees; `ps aux | grep 'next dev'` shows which
  process and which checkout. Putting the token in a sibling checkout's
  `.env.local` (or the main checkout) while a different worktree's server is live
  = token never loaded.
- `addExeDevAuthorizationHeader`: `const token = process.env.EXEDEV_VM_TOKEN?.trim();
  if (!token) return headers;` — blank/missing silently drops the header.
- Next.js reads env at STARTUP. Adding the token to `.env.local` under a running
  `next dev` requires a server restart. Cross-check:
  `ps -o lstart= -p <pid>` (server start) vs `stat -f '%Sm' .env.local` (token
  added). Server older than the env edit ⇒ restart, that alone is the bug.

## Hostname / VM-list gotchas hit this session

- Per-business VM name is `hermes-patty-<business>` (e.g. `hermes-patty-erose`),
  NOT `patty-hermes-erose`. Word-order mistakes give `Could not resolve
  hostname`. Brute-check variants with `host <name>.exe.xyz`.
- A team VM you have access to does NOT show in your personal `ssh exe.dev ls`
  (`--a` team flag is admin-only). You can still SSH `<vm>.exe.xyz` directly with
  the right hostname — lobby and VM are separate doors.
- One-VM-per-business is a valid shape; a single `*.env`/single container per box
  is correct, not a missing tenant. `businesses.yaml` is a phone book read by the
  deploy script, not the running container.

## Self-correction note

During this session the agent initially asserted "there is no token-only way
through exe.dev's private wall for a backend call." That was WRONG — the VM
token IS exactly that path, and the routing branch was already built to send it.
The user surfaced `EXEDEV_VM_TOKEN` directly; treat a user-named env var as a
strong lead and immediately read the helper that consumes it
(`exedev-auth.js`) rather than continuing to theorize about the wall.
