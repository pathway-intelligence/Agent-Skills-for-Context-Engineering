# Reaching a PRIVATE exe.dev VM's HTTP server from another server (machine auth)

exe.dev's HTTPS auth proxy gates VM websites assuming a **browser + cookies**. A plain
server-to-server request (Vercel → VM, CI → VM, another backend → VM) to a `private` VM is
rejected at the proxy with **HTTP 401 `invalid or missing authentication`** and a
`www-authenticate: Bearer, Basic` header; `GET /` 307-redirects to `/__exe.dev/login`.
This is the proxy, NOT your app — the request never reaches your container.

You do NOT need `share set-public` to fix this. The proxy honors a **VM-scoped bearer token**.

## Mint and use the token

```bash
# Token scoped to ONLY this VM (namespace v0@<vm>.exe.xyz). Read/create on exe.dev;
# does NOT change the VM's private setting, port, or anything else.
ssh exe.dev ssh-key generate-api-key --vm=<vm-name> --label=<purpose> --json
# -> {"namespace":"v0@<vm>.exe.xyz","token":"exe1...."}
```

Send it on every request (proxy consumes + strips it before forwarding):

- `X-Exedev-Authorization: Bearer <token>`  ← **preferred** (leaves the regular
  `Authorization` header free for YOUR app's own auth, e.g. an API key the VM app checks)
- `Authorization: Bearer <token>`  ← deprecated; collides with app auth
- Basic auth (password = token) — for tools like `git` over HTTPS

Two independent auth layers then stack cleanly:
```
caller → [exe.dev proxy: X-Exedev-Authorization]  → [your app: Authorization / app key] → app
```

## Gotchas

- **A blank/missing token env var fails silently as 401.** Code that does
  `if (!token) return headers` drops the header with no error — looks like a wall problem
  but is really an unset env var. Check the var is actually set in the calling environment.
- **`share add-link` (`?share=<token>`) is BROWSER-only** — it sets a session cookie after
  redirect. Sending `?share=` as a query param or cookie on a raw server POST still 401s.
  Not a machine-auth path. Revoke any link you mint for debugging.
- **`ssh-key generate-api-key` output:** use `--json` and parse `.token`; the plain output
  may print only "Token created." and swallow the value.
- exe.dev docs: "HTTPS Tokens for VMs" / "VM tokens via local signing" (`/docs/all.md`).

## Worked example

For a full multi-layer worked example (token + proxy-port match + enabling an HTTP server
on a gateway-only Hermes VM), see the Patty skill reference:
`pathway-hermes-patty-agents/references/patty-exedev-vm-private-wall-smart-mode.md`.
