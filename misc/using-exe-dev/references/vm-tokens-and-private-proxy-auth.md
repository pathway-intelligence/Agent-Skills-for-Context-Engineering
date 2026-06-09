# exe.dev private HTTPS proxy + machine (VM) tokens

exe.dev puts an **HTTPS auth proxy** in front of every VM's web port. In `private`
mode it authenticates a **browser session** (cookie set after a redirect to
`/__exe.dev/login`). A plain server-to-server request is rejected:

```
HTTP/2 401   www-authenticate: Bearer, Basic
invalid or missing authentication (trace ...)
# and GET / → 307 Location: .../__exe.dev/login
```

So "the VM is up, curl from another server 401s, but a browser can reach it" =
you're hitting the private wall, not a backend problem. Telegram/outbound traffic
from the VM is unaffected (it doesn't traverse the inbound proxy) — so "outbound
works, inbound 401s" is the classic signature.

## Machine auth WITHOUT going public: VM tokens

Keep the VM private and present a **VM-scoped bearer token** in the
`X-Exedev-Authorization` header. The proxy consumes+strips it and forwards to your
container.

```bash
# Mint a token scoped to ONE VM (namespace v0@<vm>.exe.xyz). --json to capture it.
ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=<unique-label> --json
# → {"token":"exe1...."}
```

Send it:
```
X-Exedev-Authorization: Bearer <token>     # preferred
Authorization: Bearer <token>              # deprecated fallback
# or Basic auth: password = token (for git over HTTPS)
```

Your server ALSO receives `X-ExeDev-UserID`, `X-ExeDev-Email`, and (if the token
payload had a `ctx`) `X-ExeDev-Token-Ctx`. Docs: "HTTPS Tokens for VMs" /
"VM tokens via local signing" in `/docs/all.md`.

## Critical properties / gotchas

- **Tokens are PER-VM** (signing namespace `v0@<vm>.exe.xyz`). A token minted for
  VM-A will NOT authenticate VM-B. For N VMs you need N tokens — a single shared
  token can never serve more than one VM. If a caller routes to multiple VMs, key
  the tokens by target (a per-VM/per-business map).
- **`--label` must be UNIQUE per key.** Reusing a label errors with
  `{"error":"a key named \"<L>\" already exists; use a different --label"}`. Use a
  per-VM label.
- **`share add-link` is NOT machine auth.** It returns a `?share=<token>` URL for
  BROWSERS (sets a session cookie after redirect). Sending `?share=` as a query or
  cookie on a raw server POST still 401s. If you mint a link while debugging, revoke
  it: `ssh exe.dev share remove-link <vm> <token>`.
- **`share set-public` works but is usually unnecessary** — the VM token preserves
  privacy. "Public" still isn't "unprotected" if your app enforces its own auth
  behind the proxy.
- **Team VMs may not appear in your personal `ssh exe.dev ls`** (team VMs need
  `--a` / admin). But if you have SSH access, `ssh <vm>.exe.xyz` and token minting
  still work — the lobby listing and direct VM access are separate doors.
- **`share show --json` is authoritative for the proxy `port`** (it disagreed with
  the dashboard once; JSON was right). If everything 503s through the proxy while
  `127.0.0.1:<port>` answers on the box, the proxy is forwarding to the wrong port —
  align `share show --json` port with the container's actual `docker ps` port, via
  `ssh exe.dev share port <vm> <port>` or by rebinding the container.

## Testing tip (recurring time-sink)

Inline `curl -H "Authorization: Bearer $T"` repeatedly breaks under nested
`ssh '... sh -c "..."'` quoting, and tool-arg secret-masking can eat the literal
`Bearer `/token leaving an EMPTY value → spurious 401 with a token you KNOW is right.
Most robust: a small **Python urllib script** that reads the token from a file/env and
does the request (zero shell quoting). Or write a `.sh` on the box that builds the
header from a `$VAR`.
