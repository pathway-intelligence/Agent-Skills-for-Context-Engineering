# Serving a Hermes gateway's HTTP chat API from a PRIVATE exe.dev VM

Scenario: a Hermes gateway runs on a private exe.dev VM (Telegram etc. work
because they're OUTBOUND). You want a *server* (e.g. a Next.js / Vercel route)
to drive the same agent over HTTP — `/patty`-style web chat. Two independent
walls sit between the caller and the agent, and you must clear BOTH. Solving the
exe.dev token alone is not enough.

## Layered model (debug in this order)

```
caller ──▶ [exe.dev proxy wall] ──▶ [host port publish] ──▶ [container app] ──▶ [app auth]
            X-Exedev-Authorization     docker -p host:ctr      what's listening    API_SERVER_KEY
            (VM token)                                          on that port?
```

1. **Wall (401)** — fix with a VM-scoped token in `X-Exedev-Authorization`
   (see `private-vm-http-machine-auth.md`). Once past, you get 200/501/503.
2. **Port (503)** — `share show <vm>` proxy port must match a host port that is
   actually published to the right container port. A 503 *after* the token works
   means the proxy forwards to a dead/wrong port.
3. **What's listening** — a Hermes gateway by default only publishes a **GET-only
   health server** on its HTTP port (`hermes_patty.health.start_health_server`,
   a `http.server` that 501s every POST). That is NOT a chat API. POST to it →
   `501 Unsupported method ('POST')` with a plain Python error page. The real
   chat API is a SEPARATE platform that must be enabled.
4. **App auth (401 from the app, not the wall)** — once the api_server answers,
   it requires its own bearer key.

## The fix: enable Hermes's built-in api_server (OpenAI-compatible)

Hermes ships an `api_server` gateway platform exposing the OpenAI surface
(`POST /v1/chat/completions` with SSE streaming, `/v1/responses`, `/v1/models`,
`/api/sessions/*`). It is NOT enabled by default. Docs:
https://hermes-agent.nousresearch.com/docs/user-guide/features/api-server

Env vars the gateway reads (UN-prefixed names — NOT `HERMES_API_SERVER_*`, which
are stale and force localhost):

| Variable             | Default     | Note |
|----------------------|-------------|------|
| `API_SERVER_ENABLED` | `false`     | Turns it on. |
| `API_SERVER_HOST`    | `127.0.0.1` | **Set `0.0.0.0`** so Docker can publish it to the host for the proxy. |
| `API_SERVER_PORT`    | `8642`      | Any port; publish it to the proxied host port. |
| `API_SERVER_KEY`     | (required)  | Bearer key. The server REFUSES a network bind (host != loopback) without a key — safety guard. So `0.0.0.0` ⇒ key is mandatory. |

Container/compose: publish the api_server port to the host port the exe.dev proxy
forwards to, e.g. `- "127.0.0.1:8000:8765"` (proxy port 8000 → container 8765),
keeping the health publish separate. Remove any stale
`HERMES_API_SERVER_HOST: 127.0.0.1` from compose `environment:` — it shadows the
env-file value and pins localhost.

## Caller (the web route) contract

For a Hermes-VM target, POST `<origin>/v1/chat/completions`, NOT a custom
`/api/chat/stream`:

```
POST https://<vm>.exe.xyz/v1/chat/completions
X-Exedev-Authorization: Bearer <vm-token>      # clears the proxy wall
Authorization: Bearer <API_SERVER_KEY>         # clears the app auth
Content-Type: application/json
Accept: text/event-stream
X-Hermes-Session-Id: <id>                      # optional session continuity

{"model":"hermes-agent","stream":true,"messages":[{"role":"user","content":"..."}]}
```

Response is OpenAI SSE (`data: {choices:[{delta:{content}}]}` … `data: [DONE]`).
If your UI wants NDJSON `{type:'token'|'assistant'|'error'}` events, translate
SSE→NDJSON in the route (accumulate `delta.content`, emit per-chunk token events).

## Verification ladder (run on the VM, then through the proxy)

```bash
# inside / on the box — confirm the api_server (not the health server) answers
KEY=$(cat /srv/<app>/env/.<biz>-api-key.txt)
curl -sS -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer $KEY" \
  http://127.0.0.1:8000/v1/models           # 200 = api_server up & key valid; 401 = bad key; 501 = health server (wrong port)

# through the public proxy — both headers
curl -sS -o /dev/null -w '%{http_code}\n' \
  -H "X-Exedev-Authorization: Bearer <vm-token>" \
  -H "Authorization: Bearer $KEY" \
  https://<vm>.exe.xyz/v1/models
```

A real chat smoke (avoids shell-quoting hell with the key) via python urllib:
read the key from a file, POST a small `{model:"hermes-agent",messages:[...]}`,
assert a reply. 200 + reconstructed assistant text = whole chain works.

## Pitfalls seen

- **501 with a Python error page ≠ your agent.** It's the GET-only health server.
  Grep the image: zero `@app.post`/`FastAPI`/`/v1/chat` means the api_server
  platform isn't running — enable it, don't hunt for a missing route.
- The gateway reads `API_SERVER_*`; the `HERMES_API_SERVER_*` names are stale.
- `0.0.0.0` bind without `API_SERVER_KEY` ⇒ gateway won't start the api_server
  (network-bind safety guard).
- Identity: `/v1/chat/completions` is stateless — no per-user identity passed.
  The agent greets whoever the VM's `USER.md`/memory says (often the account
  owner). To address the real user, inject a system message with their
  name/email, or pass `X-Hermes-Session-Key` for per-user memory scoping.
