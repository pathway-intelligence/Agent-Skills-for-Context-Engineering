# exe.dev VM: raw Hermes gateway vs patty-agent-service wrapper (E+ROSE 501)

## Symptom chain (the order it actually unfolded)

`/patty` fails for ONE business ("Something went wrong"), Telegram works. The full
debug walked through FOUR independent layers, each of which had to be right, before
the real blocker surfaced:

1. Routing map / branch — `feat/patty-hermes-web-routing-config` reads
   `PATTY_HERMES_SERVICE_URLS[selectedBusinessId]`; `main` ignores it. Map value must
   point at the LIVE backend (E+ROSE's Render `*-lxtn` was 503-dead; only the exe.dev
   VM `hermes-patty-erose.exe.xyz` was alive at 307).
2. exe.dev private wall (Door 1) — server POST 401s until you send
   `X-Exedev-Authorization: Bearer <vm-token>` via `EXEDEV_VM_TOKEN`. Token must be
   scoped to the RIGHT vm (namespace `v0@hermes-patty-erose.exe.xyz`) and live where
   the running app reads env (Vercel preview OR the specific worktree's `.env.local`,
   and the dev server must be RESTARTED after the edit).
3. Proxy port — `share show --json` said `port:8000`; container published
   `8080/tcp -> 127.0.0.1:8000`. Proxy reached a GET-only HEALTH server.
4. **The real blocker: there is no `/api/chat/stream` on this image at all.**

## Why Telegram works but /patty can't (architecturally)

The deployed `hermes-patty-erose` runs RAW Hermes, gateway-mode:
- `python -m hermes_patty.start` → `start_health_server(config.port)` binds 8080 with
  `http.server.BaseHTTPRequestHandler` + `do_GET` only → 200 on GET /health,/ready;
  **501 Unsupported method on ANY POST**. That's the 501 the browser surfaced.
- `hermes gateway run` → Telegram (OUTBOUND polling — never touches the HTTP proxy,
  which is why Telegram works regardless of every inbound problem above).
- `hermes_patty.mcp_server` → Patty MCP tools.
- The Hermes **api_server platform** IS enabled (`config.yaml` shows
  `api_server: [hermes-api-server]`, `enabled: true`) and listens on
  `HERMES_API_SERVER_PORT=8765`, bound `127.0.0.1`, NOT published to the host. It
  serves OpenAI shapes only: `POST /v1/chat/completions`, `/v1/responses`,
  `/api/sessions/{id}/chat/stream` — gated by `API_SERVER_KEY` (GET /v1/models → 401,
  not 404).

pathway-web POSTs `<url>/api/chat/stream` with `{phone_number, message}` expecting
NDJSON. NOTHING in the image answers that path. Confirmed by:
`grep -rln 'chat/stream|@app.post|@router.post|FastAPI(|APIRouter(' /app` → empty.

## The probe sequence (copy/paste, read-only first)

```bash
cid=$(ssh <vm>.exe.xyz 'docker ps -q | head -1')
# what's actually running
ssh <vm>.exe.xyz "docker exec $cid ps aux | grep -viE 'ps aux|grep'"
# is there ANY web chat app in the image?
ssh <vm>.exe.xyz "docker exec $cid sh -c \"grep -rln 'chat/stream|@app.post|FastAPI(|APIRouter(' /app 2>/dev/null | grep -v node_modules\""
# which port is the health server vs the api_server?
ssh <vm>.exe.xyz "docker exec $cid sh -c 'for p in 8080 8765 8642; do echo -n \"\$p \"; curl -sS -m5 -o /dev/null -w \"%{http_code}\\n\" http://127.0.0.1:\$p/v1/models; done'"
# host publish mapping (ground truth)
ssh <vm>.exe.xyz "docker port $cid"
# health server is GET-only?  (501 on POST = http.server)
ssh <vm>.exe.xyz "docker exec $cid sh -c 'curl -sS -m5 -o /dev/null -w \"%{http_code}\\n\" -X POST http://127.0.0.1:8080/health'"
```

Read: `404` everywhere on a port = not the API; `401` on `/v1/models` = api_server
present but key-gated; `501` on POST + `200` on GET = the GET-only health server.

## Decision (do not auto-execute on a team VM)

Making `/patty` → this VM work is a BUILD task, not a config flag. Pick WITH the user:
- **Path 1 (recommended):** adapt the web route — when target is a Hermes VM, POST
  `/v1/chat/completions` `{model, messages}`, parse OpenAI/SSE, send `API_SERVER_KEY`;
  publish api_server on the proxied host port bound `0.0.0.0`.
- **Path 2:** build an aiohttp `/api/chat/stream` adapter into `hermes_patty`
  (`{phone_number, message}` → NDJSON), bind it to the proxied host port; web unchanged.

Render is NOT required when the user insists on exe.dev — both paths keep it on the VM.

## Path 1 EXECUTED (E+ROSE, proven end-to-end)

VM side (env file `/srv/patty/env/<business>.env` is source of truth; back it up + compose first):
```
API_SERVER_ENABLED=true
API_SERVER_HOST=0.0.0.0
API_SERVER_PORT=8765
API_SERVER_KEY=<head -c 32 /dev/urandom | base64 | tr -d /+= | head -c 40>
```
- SAFETY GUARD (`api_server.py`): `if is_network_accessible(self._host) and self._api_key` — binding `0.0.0.0` REQUIRES the key or it won't start. So the key is mandatory.
- Gateway reads UN-prefixed names (`gateway/config.py` lines ~1565-1582: `API_SERVER_ENABLED/_KEY/_PORT/_HOST`). The compose `HERMES_API_SERVER_*` lines are stale OLD names — REMOVE them from compose `environment:` so the env file wins, otherwise the hardcoded `HERMES_API_SERVER_HOST: 127.0.0.1` keeps it loopback-only.
- compose ports: keep `127.0.0.1:8080:8080` (health) and ADD `127.0.0.1:8000:8765` (api_server → the proxied host port 8000). The api_server's internal port is 8765; publish it to whatever host port exe.dev's proxy already targets.
- Recreate: `cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev && PATTY_DEPLOYMENT=<business> docker compose -p <business> up -d --force-recreate`. ALWAYS `-p <business>` (else a stray `exe-dev-hermes-patty-1` spawns and double-polls Telegram).
- Store the key readable for the web side: `grep '^API_SERVER_KEY=' <env> | cut -d= -f2 > /srv/patty/env/.<business>-api-key.txt`.

Verify (the masking of `Bearer ` in inline shell breaks curl — use a python urllib block reading the key, hitting host `127.0.0.1:8000`):
- `GET /v1/models` with key → 200 (without key → 401 = auth works).
- `POST /v1/chat/completions {model:"hermes-agent",stream:true,messages:[{role:"user",content:"say OK"}]}` → `text/event-stream`, `model: hermes-agent`, reply `OK`.
- Telegram alive: `curl https://api.telegram.org/bot$(docker exec $cid printenv TELEGRAM_BOT_TOKEN)/getMe` → `ok:true`.

Web side (`my-app/src/app/api/patty/chat/route.js` on `feat/patty-hermes-web-routing-config`):
- `resolvePattyChatEndpoint()` returns `{url, kind}`; map-sourced (`PATTY_HERMES_SERVICE_URLS`) → `kind:'hermes'`, URL coerced to `<origin>/v1/chat/completions`. Legacy stays `/api/chat/stream`.
- Hermes body `{model:"hermes-agent", stream:true, messages:[...]}`. MODEL NAME MUST BE `hermes-agent` — a subagent wrote `claude-code` (leaked from its own runtime context) and it would have silently failed; ALWAYS confirm the model via the VM's `GET /v1/models`.
- Headers: `Authorization: Bearer *** (NOT the Patty JWT) + `X-Exedev-Authorization: Bearer *** (wall). Skip JWT signing for hermes targets. Key from env `PATTY_HERMES_API_KEY` (or per-business `PATTY_HERMES_API_KEYS` JSON map); add it to the running worktree's `.env.local` and RESTART next dev.
- SSE→NDJSON: read upstream `data:` lines, accumulate `choices[0].delta.content`, emit `{"type":"token","text":delta}` per chunk; surface `{"session_id":...}`; on error `{"type":"error","error":...}`. Response `Content-Type: application/x-ndjson`.
- DUPLICATE-MESSAGE PITFALL: the UI hook (`use-patty-chat.js`) APPENDS `assistant`/`message` text ON TOP of the already-accumulated `token` buffer. So do NOT emit a final full-text `assistant` event after streaming tokens — it doubles the reply. Emit `assistant` ONLY as the non-streaming fallback (when zero token deltas were produced); `finalizeStream()` uses the token buffer otherwise.
- `X-Hermes-Session-Id` header carries session continuity for `/v1/chat/completions`. Files unsupported on hermes targets (text-only); return a clear error event for file-only messages.

E2E proof through the PUBLIC proxy (both gates) before declaring done:
`POST https://<vm>.exe.xyz/v1/chat/completions` with `X-Exedev-Authorization: Bearer *** + `Authorization: Bearer *** + body asking for an exact phrase; reconstruct the SSE deltas → agent returns the exact phrase. (E+ROSE: requested "PATTY E2E OK", got "PATTY E2E OK".)

## Style note (user enforced this session)

Measure, don't theorize. Match log timestamps to YOUR failing message before blaming
any error (a stale `execute_sql` `%`-placeholder error minutes earlier was a red
herring; your "hi" produced ZERO new log lines → request never arrived). When the user
says "explain"/"simplify", give the 3-line root cause + fix, drop the theatrics. Honor
hard constraints literally ("don't touch exe.dev / Telegram FOR SURE") and find the
path that leaves them untouched. Say "I was wrong" fast when a probe disproves you, and
trust user-supplied env-var names (`EXEDEV_VM_TOKEN`) as strong leads to go read the
consuming code.
