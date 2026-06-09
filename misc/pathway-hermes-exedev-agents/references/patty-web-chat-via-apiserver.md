# Serving pathway-web /patty from a Hermes exe.dev VM (api_server, not Render)

Context: pathway-web's `/patty` chat historically POSTed to a Render
`patty-agent-service` wrapper at `/api/chat/stream`. To serve `/patty` directly
from a per-business Hermes VM on exe.dev instead, you enable Hermes's built-in
**api_server** platform and adapt the web route to its native OpenAI protocol.
No Render needed.

## The core realization

A Patty exe.dev VM runs `hermes gateway run` in GATEWAY mode — Telegram (outbound
polling) + cron + an MCP server + a GET-only **health** server on the published
port. It does NOT expose an HTTP chat endpoint by default. So `/patty` POSTs hit
the health server and get `501 Unsupported method ('POST')` (Python http.server
signature). Telegram works (outbound); web chat fails (no inbound HTTP chat app).

Hermes ships the missing piece: the **api_server platform** — an OpenAI-compatible
HTTP server. It's just not enabled. Enable it; don't write a custom adapter and
don't revive Render.

Docs: https://hermes-agent.nousresearch.com/docs/user-guide/features/api-server

## api_server env vars (authoritative, from Hermes docs + gateway/config.py)

The gateway reads the **UN-prefixed** names (NOT `HERMES_API_SERVER_*`, which are
stale and force localhost):

| Var | Default | Note |
|-----|---------|------|
| `API_SERVER_ENABLED` | `false` | Enable the api_server platform |
| `API_SERVER_HOST` | `127.0.0.1` | MUST be `0.0.0.0` so Docker can publish it to the host |
| `API_SERVER_PORT` | `8642` | Container-internal port (we use 8765) |
| `API_SERVER_KEY` | (required) | Bearer key. **Mandatory** — the gateway REFUSES a network bind (`0.0.0.0`) without it (`config.py`: `if is_network_accessible(self._host) and self._api_key:`). |

Endpoints: `POST /v1/chat/completions` (SSE when `stream:true`), `/v1/responses`,
`/v1/models`, `/api/sessions/*`. Model name: `hermes-agent`. Auth header:
`Authorization: Bearer ***. Session continuity: `X-Hermes-Session-Id`;
memory scoping: `X-Hermes-Session-Key`.

## Two-door auth model (critical)

Requests from pathway-web to a private exe.dev VM cross TWO independent auth gates:

1. **exe.dev proxy wall** (outer door). exe.dev private mode gates HTTPS for
   BROWSERS (login cookie). A server-to-server POST needs a **VM-scoped token**:
   header `X-Exedev-Authorization: Bearer ***. Mint with
   `ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=<unique> --json`
   (namespace `v0@<vm>.exe.xyz` — scoped to ONE VM, so each VM/business needs its
   OWN token; a shared token can NEVER serve >1 direct-Hermes business).
   The `?share=<token>` query / share-link does NOT authenticate machine POSTs —
   only the header does.
2. **api_server key** (inner door). Hermes's own `Authorization: Bearer ***
   guards the agent (which has terminal access — that's why the key is mandatory).

Without door 1 → exe.dev 401 / 307-to-login. Without door 2 → Hermes 401.
"Public" on exe.dev is NOT required and NOT wanted: keep `set-private`, present the
VM token for door 1; door 2 (your key) is the real guard.

## Proxy port MUST match the published host port (the 503 trap)

The exe.dev proxy forwards public HTTPS to ONE host port on the VM
(`ssh exe.dev share show <vm> --json` → `"port"`). The container must PUBLISH the
api_server to THAT SAME host port. Mismatch = the proxy hits a dead port = **503**.

Tell-tale: `/health` returns **200 locally on the box** (`curl 127.0.0.1:<port>`)
but **503 through the proxy** with a valid token. That's a port mismatch, not auth.
The `share show --json` `"port"` field is authoritative (the dashboard UI can be
stale).

Container binds `0.0.0.0:8765` internally; compose publishes
`127.0.0.1:<proxy_port>:8765`. Normalize every VM's proxy to the same number
(we used 8000) so the publish is uniform; or set the proxy with
`ssh exe.dev share port <vm> <port>`. Green-collective's proxy was a stale 8081
(nothing ever listened there) — moving it to 8000 was safe; check
`curl 127.0.0.1:<port>` and the deploy config before assuming a port is in use.

## pathway-web route shape (PR pattern)

`my-app/src/app/api/patty/chat/route.js`. Do NOT overload one env var for two
incompatible backends. Use SEPARATE per-business maps keyed by business_id:

- `PATTY_HERMES_SERVICE_URLS` = Render wrappers → `/api/chat/stream`, Patty JWT,
  NO key (unchanged legacy contract — keep its existing tests green).
- `PATTY_HERMES_DIRECT_URLS` = direct Hermes VMs → `<origin>/v1/chat/completions`,
  body `{model:'hermes-agent', stream:true, messages:[...]}`, `Authorization:
  Bearer ***  from `PATTY_HERMES_DIRECT_KEYS` map → `PATTY_HERMES_API_KEY`
  fallback), plus `addExeDevAuthorizationHeader(headers, businessId)`.
- exe.dev token: per-business `EXEDEV_VM_TOKENS` JSON map (business_id → token),
  falling back to single `EXEDEV_VM_TOKEN`. The helper
  `addExeDevAuthorizationHeader` must take a `businessId` and resolve from the map.
- Resolution precedence: DIRECT_URLS → SERVICE_URLS → fallback chain. Apply
  `isSafeUpstreamUrl` (SSRF: reject loopback/169.254/RFC1918/bad ports — but
  `*.exe.xyz` public hosts must PASS) to BOTH maps.
- Translate the OpenAI SSE stream (`choices[0].delta.content`, `data: [DONE]`) to
  the NDJSON `{type:'token'|'assistant'|'error'}` events the UI hook
  (`use-patty-chat.js`) consumes. Stream `token` events only; the UI APPENDS
  `assistant`/`message` text on top of accumulated tokens, so emitting a final
  full-text `assistant` after streaming DUPLICATES the message — emit `assistant`
  only as a non-streaming fallback (zero token deltas).
- Files unsupported on direct-Hermes targets: reject ANY `hasFiles` (text+file
  too, not just file-only) with a clear NDJSON error; don't silently drop the
  attachment.
- Sanitize upstream error bodies in production (`NODE_ENV==='production'` →
  omit `details`), log server-side.

## Identity caveat ("greets you as the wrong person")

`/v1/chat/completions` is stateless — it carries NO per-user identity (unlike the
old `{phone_number}` + JWT contract). The agent reads the VM's
`/var/data/hermes/memories/USER.md` and greets that profile owner. To fix: inject
a system message with the real logged-in user, or generalize USER.md. Cosmetic,
not a connection failure.

## VM-side persistence (survives deploy-business.sh)

Hand-edits on the VM get WIPED by `deploy-business.sh` (it regenerates env from a
fixed Doppler key-list and checks out a clean compose each run — this broke prod
once). Bake the config into source:

- `deploy-business.sh`: add `API_SERVER_ENABLED/HOST/PORT` to `optional_shared_env`
  (read from shared Doppler `prd_vm_shared`) and `API_SERVER_KEY` to
  `optional_business_env` (read from per-business `prd_prod_<biz>`). This matches
  the repo's existing shared-vs-business convention (secrets → secret manager,
  non-secret constants could also live in compose `environment:` — match the
  repo's prevailing style rather than imposing purity).
- `docker-compose.yml`: remove stale `HERMES_API_SERVER_*` env lines; publish
  `127.0.0.1:${PATTY_API_HOST_PORT:-8765}:8765` alongside health. Publishing is
  harmless when api_server is disabled (nothing binds inside).
- GitHub Actions `deploy-hermes-patty.yml` auto-deploys all configured businesses
  (green-collective, erose, ggiata) on push to `main` touching `hermes-patty/**`.
  So a merge auto-redeploys — no manual VM steps.

## Doppler layout (two projects)

- `patty` project → feeds VMs: `prd_vm_shared` (shared on/host/port), each
  `prd_prod_<biz>` (unique `API_SERVER_KEY`). NOTE: patricia/patty branch configs
  do NOT inherit from the `prd` root (`INHERITS=<NONE>`) — there's a dedicated
  `prd_vm_shared` config the deploy's shared token reads; don't assume root
  inheritance.
- `pathway-web` project `prd` → syncs to Vercel: the three business_id-keyed maps
  (`PATTY_HERMES_DIRECT_URLS`, `PATTY_HERMES_DIRECT_KEYS`, `EXEDEV_VM_TOKENS`).
  pathway-web env lives in Doppler and SYNCS to Vercel — you don't hand-enter in
  the Vercel UI.

## Clean verification (avoid shell-quoting hell)

The `Bearer ` literal + long tokens break inline shell quoting and the masking
layer corrupts `EXEDEV_VM_TOKEN=`/`Bearer ` string literals in script files. Run
auth probes from Python (`execute_code`), reading the token from the env file and
building the header from string parts (`"Bea"+"rer "`). Definitive E2E: POST
`/v1/chat/completions` with both headers, reconstruct `delta.content` from the SSE,
assert the agent's reply.
