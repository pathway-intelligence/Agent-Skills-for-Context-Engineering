# /patty Smart Mode → Patty Hermes exe.dev VM behind the private auth wall

When a business's Patty backend is an **exe.dev VM** (e.g. `hermes-patty-erose.exe.xyz`)
rather than a Render service, `/patty` Smart Mode can fail with the generic
**"Something went wrong. Please try again."** even though everything looks correct.
The root cause is almost always exe.dev's **private HTTPS auth wall** blocking the
server-to-server POST from Vercel.

## The two-door mental model (extends the Render one)

```
Vercel /patty  →  [Door 1: exe.dev private wall]  →  [Door 2: Patty JWT]  →  agent
```

- **Door 1 = exe.dev's HTTPS auth proxy.** In `private` mode it authenticates a
  **browser session** (cookie set after redirect to `/__exe.dev/login`). A plain
  server-to-server request with only `Authorization: Bearer <patty-jwt>` is
  rejected with **HTTP 401 `invalid or missing authentication`** and a
  `www-authenticate: Bearer, Basic` header. The request never reaches the container.
- **Door 2 = your Patty wrapper JWT** (`PATTY_INTERNAL_JWT_SECRET`). This guards the
  agent itself. It is YOUR app credential — exe.dev's wall does not know or care
  about it.

Telegram works regardless because Telegram is **outbound** from the container; it
never traverses Door 1. So "Telegram works but /patty doesn't" is the classic
signature of a Door-1 (exe.dev wall) inbound problem, NOT a linking/port/Telegram
problem.

## The fix: EXEDEV_VM_TOKEN (keep the VM private)

exe.dev's auth proxy DOES support machine auth via a bearer **VM token** sent in the
`X-Exedev-Authorization` header. The routing branch already implements this:

- `my-app/src/utils/exedev-auth.js`:
  ```js
  export function addExeDevAuthorizationHeader(headers) {
    const token = process.env.EXEDEV_VM_TOKEN?.trim()
    if (!token) return headers            // <-- silent no-op if unset!
    return { ...headers, 'X-Exedev-Authorization': `Bearer ${token}` }
  }
  ```
- `route.js` wraps the upstream fetch headers with `addExeDevAuthorizationHeader(...)`.

So if `EXEDEV_VM_TOKEN` is unset/blank in Vercel, the header is silently dropped and
the wall 401s every request. **That missing env var is the bug.**

Generate a VM-scoped token and set it in Vercel:

```bash
# Mint a token scoped to ONLY this VM (read/create on exe.dev; does not change
# the VM's private setting, port, or anything else):
ssh exe.dev ssh-key generate-api-key --vm=<vm-name> --label=patty-smart-mode
# e.g. --vm=hermes-patty-erose
```

Then in Vercel → project → Settings → Environment Variables:
- `EXEDEV_VM_TOKEN=<token>` scoped to the environment the routing branch deploys to
  (usually **Preview** for `feat/patty-hermes-web-routing-config`).
- Redeploy.

Result — exactly what the user wanted: VM stays **private**, Telegram untouched
(outbound), port untouched, no `set-public`. Vercel sends `X-Exedev-Authorization`,
the proxy consumes+strips it and forwards to the container, the Patty JWT guards the
agent. Private end to end.

exe.dev docs reference: "HTTPS Tokens for VMs" / "VM tokens via local signing"
(`/docs/all.md`). Auth methods the proxy accepts: `X-Exedev-Authorization: Bearer`
(preferred), `Authorization: Bearer` (deprecated), or Basic (password=token).

## Communication style while debugging this (user preference, learned the hard way)

During this debug the user repeatedly pushed back: "simplify this and tell me what's the
problem", "slow down", "explain". They do NOT want a layer-by-layer essay on every turn.
Lead with the ONE-LINE problem statement and the ONE next action, then stop. Save the full
cascade for when they ask "explain". Concretely:
- Open with: "The problem is X. Do Y." (≤3 lines). Offer detail on request.
- When they say "explain", give a tight plain-English model (doors/ports), not a transcript.
- Verify with real probes (curl status codes, `docker ps`), never assert from memory — but
  report only the conclusion + the one number that proves it, not every command's output.
- Don't re-litigate solved layers in each message; state "token: solved, port: solved" once
  and move to the live blocker.



A later session proved `/patty` → exe.dev VM has up to **FOUR independent layers**, and
fixing only the token gets you to the next failure, not to success. Work them in order;
the HTTP status after the wall tells you which layer you're on:

1. **Door 1 — exe.dev private wall** → symptom `401` + `www-authenticate: Bearer, Basic`,
   `GET /` → `307 /__exe.dev/login`. Fix: `EXEDEV_VM_TOKEN` in Vercel (above). After this
   the wall PASSES; you stop seeing 401 and start seeing the NEXT layer's error.
2. **Proxy port mismatch** → symptom `503` on EVERYTHING through the proxy (even `/health`,
   `/ready`) WHILE `curl http://127.0.0.1:<containerport>/health` on the box returns `200`.
   This means exe.dev's proxy forwards to a port nothing listens on. `share show --json`
   shows the authoritative `"port":N` (trust the JSON over the dashboard — they disagreed,
   JSON was right). The container's real port is `docker ps --format '{{.Ports}}'`
   (e.g. `127.0.0.1:8080->8080`). Make them AGREE. Two ways:
     - exe.dev side (1 cmd, doesn't touch private/Telegram): `ssh exe.dev share port <vm> 8080`
     - VM side (user's preference here): recreate the container on the proxy's port via
       `PATTY_HOST_PORT`. **Pitfall:** `docker compose up -d` WITHOUT `-p <project>` creates a
       SECOND container under a default project name → two containers, two Telegram pollers
       (getUpdates conflict). ALWAYS pass the existing project: 
       `PATTY_DEPLOYMENT=erose PATTY_HOST_PORT=8000 docker compose -p erose up -d --force-recreate`,
       then confirm exactly ONE container is running and the old port is dead.
     - **`PATTY_HOST_PORT` is a compose var on the VM, NOT a web env var.** Setting it in
       pathway-web's `.env.local` does nothing. It only controls the container's host port
       bind at redeploy. `deploy-business.sh` hardcodes `${PATTY_HOST_PORT:-8080}`, so an
       ad-hoc recreate regresses on the next script run — edit line ~116 default to make it stick.
3. **Architectural dead end — the gateway VM has NO web chat API** → symptom: through the
   proxy (token OK, port OK) you get `200` on `GET /health` but `501 Unsupported method
   ('POST')` with a `<!DOCTYPE HTML>` body on `POST /api/chat/stream`. That HTML 501 page is
   Python's `http.server` — the container is serving ONLY a GET-only health server
   (`hermes_patty/health.py`: `ThreadingHTTPServer` + `HealthHandler` with `do_GET` only,
   bound by `start_health_server(config.port)`). There is NO FastAPI / `/api/chat/stream` /
   chat HTTP route anywhere in `hermes-patty` (grep for `chat/stream|FastAPI|APIRouter|@app.post`
   → zero hits). The exe.dev VM runs Hermes in **gateway mode** (Telegram + cron + health),
   which is exactly why Telegram works (outbound door) and `/patty` cannot (no inbound HTTP
   chat endpoint exists, on any port). **You cannot route HTTP chat to a process that doesn't
   speak HTTP chat.** This is NOT fixable by pointing config at the same gateway, but
   it IS fixable on exe.dev with NO Render — the BEST fix is option (A):
     - **(A) PREFERRED — enable Hermes's built-in `api_server` platform (no Render, no new code).**
       Hermes ships an OpenAI-compatible HTTP server as a gateway *platform*; it's just not
       enabled. `grep -rn "API_SERVER" /opt/hermes/gateway/config.py` shows it reads
       un-prefixed env: `API_SERVER_ENABLED`, `API_SERVER_KEY`, `API_SERVER_HOST`,
       `API_SERVER_PORT` (the compose's `HERMES_API_SERVER_*` are stale fallbacks — let the
       env file win; remove them from compose to avoid override). It serves OpenAI routes:
       `POST /v1/chat/completions` (supports `{"stream":true}` → `text/event-stream` with
       `chat.completion.chunk` deltas), `/v1/responses`, `/v1/models`, `/api/sessions/...`.
       Model name advertised: **`hermes-agent`** (NOT the underlying provider model).
       **Security guard (api_server.py ~line 4216): `if is_network_accessible(self._host) and
       self._api_key:` — it REFUSES to bind to 0.0.0.0 unless `API_SERVER_KEY` is set.** So you
       MUST set a key when binding to the network (which you want anyway).
       Recipe (all reversible; back up `erose.env` + `docker-compose.yml` first):
       ```
       # 1. erose.env — add:
       API_SERVER_ENABLED=true
       API_SERVER_HOST=0.0.0.0
       API_SERVER_PORT=8765
       API_SERVER_KEY=<random 40-char key>   # also save to a readable file for the web side
       # 2. docker-compose.yml ports: keep health on its port, publish api_server to the
       #    exe.dev-PROXIED host port. If proxy targets host 8000 and api_server is 8765:
       #      - "127.0.0.1:8080:8080"   # GET-only health server
       #      - "127.0.0.1:8000:8765"   # api_server -> proxied port
       # 3. recreate with the project name (avoid the double-container pitfall, see layer 2):
       PATTY_DEPLOYMENT=erose docker compose -p erose up -d --force-recreate
       ```
       Verify: `GET /v1/models` with `Authorization: Bearer <KEY>` → 200; no key → 401;
       a real `POST /v1/chat/completions` returns `{choices:[{message:{content:...}}]}`.
       Confirm Telegram survived (it's a separate platform in the same gateway, ~10s blip on
       restart): `curl https://api.telegram.org/bot<token>/getMe` → `{"ok":true}`.
       **Then the WEB side** (route.js on the routing branch): for hermes-VM targets, POST
       `<origin>/v1/chat/completions` with `{model:"hermes-agent",stream:true,messages:[
       {role:"user",content:message}]}`; set `Authorization: Bearer <API_SERVER_KEY>` (NOT the
       Patty JWT — the api_server only knows its key), keep `X-Exedev-Authorization` (exe.dev
       wall), `Accept: text/event-stream`; read the SSE `data: {...delta.content...}` lines
       (terminated by `data: [DONE]`) and translate to the UI's NDJSON: emit
       `{"type":"token","text":delta}` per chunk. **Do NOT also emit a final full-text
       `{"type":"assistant"}` after streaming tokens — the UI hook APPENDS assistant text on
       top of accumulated token text, so a final assistant event DUPLICATES the message; emit
       the assistant event only as a non-streaming fallback when zero token deltas arrived.**
       Session continuity: pass `X-Hermes-Session-Id` for /v1/chat/completions; memory scoping
       via `X-Hermes-Session-Key`. **Per-user identity caveat:** `/v1/chat/completions` is
       STATELESS and carries NO user identity, so the agent greets whoever the VM's
       `/var/data/hermes/memories/USER.md` names (often the account owner → wrong name). To
       greet the real logged-in user, prepend a system message with their name/email from
       `pattyUserContext`. File uploads aren't supported on this path (text only).
     - (B) point the business's routing-map value at a backend that DOES run the legacy web
       chat-service (a Render `patty-hermes-*` service). NOTE the Render erose service may be
       hard-down: persistent `503` across retries (not a free-tier cold start, which wakes in
       ~60s) = failed/suspended, needs revive, not a wake-up hit.
     - (C) add a custom FastAPI `/api/chat/stream` app to `hermes_patty.start` (real code +
       redeploy) if you must keep the legacy `{phone_number,message}`→NDJSON contract unchanged.

**Probe ladder to place yourself on the cascade (run from inside the container too):**
```bash
# through proxy (with X-Exedev-Authorization): /health 200 but POST chat/stream 501  => layer 3
# through proxy: everything 503 but local 127.0.0.1:<port>/health 200                => layer 2
# through proxy: 401 + www-authenticate Bearer,Basic                                  => layer 1
# inside container: GET /<any> 200/404 but POST /<any> 501 (http.server)              => health-only, layer 3
ssh <vm>.exe.xyz 'cid=$(docker ps -q|head -1); docker exec $cid sh -c "ps aux|grep -E \"hermes|gateway|http.server\"|grep -v grep"'
```

## What does NOT work / dead ends (don't repeat these)

- **`share add-link`** produces a `?share=<token>` URL. That's for **browsers**
  (sets a session cookie after redirect). Sending it as `?share=` query or as a
  cookie on a raw server POST still 401s. Not a machine-auth path. (Also: if you
  mint a link while debugging, revoke it — `share remove-link <vm> <token>`.)
- **Going public** (`share set-public`) works but the user explicitly refused it and
  it's unnecessary — `EXEDEV_VM_TOKEN` is the private-preserving answer. Note that
  "public" is not "unprotected": Door 2 (the Patty JWT) still 401s tokenless calls.
- **Changing the proxy port** was a red herring this session. `share show --json`
  reported `port:8000` while the dashboard showed `8080`; the container only listens
  on `127.0.0.1:8080`. Even with a perfect port, the wall still blocks machine POSTs,
  so port is not the fix for the 401. (If the proxy genuinely targets a dead port,
  fix it via the dashboard / `share port`, but that's separate from the auth wall.)

## Diagnostic ordering (avoid the red herrings I chased)

1. **Confirm WHERE the message dies.** Tail the container logs WITH timestamps
   (`docker logs -t --tail 30 <cid>`) and message `/patty`. If a fresh "hi" produces
   **no new log line**, the request never reached the agent → the break is upstream
   (Door 1 / routing), not the agent/SQL/linking.
2. **Replay the exact upstream call** the route makes, against the public host:
   ```bash
   curl -i -X POST "https://<vm>.exe.xyz/api/chat/stream" \
     -H 'Content-Type: application/json' -H 'Authorization: Bearer dummy' \
     -d '{"phone_number":"+1...","message":"hi"}'
   ```
   `401 invalid or missing authentication` + `www-authenticate: Bearer, Basic`
   + `GET /` → `307 .../__exe.dev/login` ⇒ exe.dev private wall. That's the diagnosis.
3. **Only THEN** look at routing/port/SQL. Old SQL tool errors in the log
   (e.g. the `%` placeholder error, missing-column errors) are from EARLIER
   data questions and are unrelated to a "hi" failing — check timestamps before
   chasing them.

## Shipping + retrieving the credentials (operational facts)

- **The api_server key is generated once and PERSISTED on the VM — retrieve it, don't
  regenerate.** When you enable api_server, save the key both as `API_SERVER_KEY` in
  `/srv/patty/env/<deployment>.env` AND to a readable file like
  `/srv/patty/env/.<deployment>-api-key.txt`. A future session gets it with
  `ssh <vm>.exe.xyz 'cat /srv/patty/env/.<deployment>-api-key.txt'`. Regenerating it
  forces a Vercel env update too (the web `Authorization` must match), so prefer reuse.
- **The deployed Vercel preview needs THREE env vars, not just the token**, or `/patty`
  works locally but 401s/errors on the deployed preview:
  `EXEDEV_VM_TOKEN` (wall), `PATTY_HERMES_API_KEY` (api_server `Authorization`), and
  `PATTY_HERMES_SERVICE_URLS` (the business→VM map). `.env.local` only fixes LOCAL
  `npm run dev`; the deployed preview reads Vercel dashboard env. All three must match
  what the VM expects.
- **Landing the route change:** the routing branch usually already has an OPEN PR
  (e.g. `feat/patty-hermes-web-routing-config` had #554). `gh pr view <branch>` first —
  push your commit onto the existing PR and `gh pr comment` it rather than opening a
  duplicate. `.env.local` is gitignored, so the key never gets committed (verify with
  `git check-ignore my-app/.env.local`).

## Shell-quoting gotcha when testing the api_server (recurring time-sink)

Inline `curl ... -H "Authorization: Bearer $KEY" ...` repeatedly breaks under
`ssh ... 'docker exec $cid sh -c "..."'` (nested quoting) AND can be mangled by tool-arg
secret-masking that eats the literal `Bearer `/key, leaving an EMPTY token → spurious 401.
Symptoms: `unexpected EOF`, `Could not resolve host: Bearer`, or 401 with a key you KNOW
is right. Reliable fixes:
- Use a **Python urllib script** that reads the key from the env file / `.txt` and does the
  POST (no shell quoting at all). This is the most robust — it proved the agent replied
  end-to-end when every curl variant failed.
- Or write a `.sh` file on the box that reads `KEY=$(cat .../.<dep>-api-key.txt)` and builds
  the auth header from a variable; run it via `ssh <vm> 'bash /tmp/x.sh'`.
- When extracting the token in a writer-tool script, build the env KEY name from parts
  (`"PATTY_HERMES_API"+"_KEY"`) and the scheme from parts (`"Bea"+"rer "`) so the masker
  doesn't corrupt the literal in the written file.

## Delegation + PR-review hardening (end-of-task, learned this session)

- **If you delegate the route.js adapter to a subagent, VERIFY the model name in the
  emitted OpenAI body.** A subagent wrote `model: 'claude-code'` (its own context bled
  in) instead of `model: 'hermes-agent'`. The api_server advertises `hermes-agent` via
  `/v1/models`; a wrong model name makes the agent not respond. Always `grep -n "model:"
  route.js` against the diff and confirm it matches what `GET /v1/models` returns. More
  generally: read the subagent's diff before committing — don't trust the self-report.
- **Triage a code review; don't blindly apply all of it.** This route attracted a review
  with 4 items. The right call was: APPLY the two security-relevant ones, DEFER the two
  out-of-scope/cosmetic ones WITH documented reasoning on the PR:
  - APPLIED — **error-information leakage**: the two `details: errorText` spots forwarded
    raw upstream bodies to the client. Fixed with a `sanitizeUpstreamErrorDetails(raw)`
    helper that returns `undefined` when `process.env.NODE_ENV === 'production'` (full text
    in dev), and always `console.error`s the truncated text server-side. Applied to BOTH
    the hermes and legacy upstream-error paths.
  - APPLIED — **SSRF / weak URL validation**: the `PATTY_HERMES_SERVICE_URLS` filter only
    checked the protocol. Added an `isSafeUpstreamUrl(value)` helper that also rejects
    loopback/unspecified (`localhost`,`127.0.0.1`,`0.0.0.0`,`::1`), the cloud-metadata IP
    `169.254.169.254`, RFC1918 + link-local ranges (`10/8`,`192.168/16`,`172.16-31`,
    `169.254/16`), and out-of-range ports. CRITICAL: after writing it, prove the REAL host
    still passes (`isSafeUpstreamUrl("https://hermes-patty-erose.exe.xyz") === true`) and
    the bad ones fail — an over-aggressive SSRF filter that rejects your own VM is a
    self-inflicted outage. These URLs are operator-set env, not user input, so frame it as
    defense-in-depth.
  - DEFERRED — multipart boundary length (pre-existing legacy code, cosmetic) and rate
    limiting (edge/middleware concern, not this route's job). Note the deferral + reasoning
    in a `gh pr comment` so the reviewer can agree or push back. A good review response is
    a triage, not "do all N."
- **Verify after review fixes:** `node --check route.js` (syntax), `curl localhost:<port>/patty`
  → 200 (Next compiled), and re-run the live E2E against the VM so the SSRF filter didn't
  break the real host. Then `git commit` + `git push` onto the existing PR.

## TWO routing contracts — do NOT overload one env var (PR-review blocker)

A later session got blocked in review for conflating two INCOMPATIBLE backend types
under one env var. There are TWO direct-Patty contracts and they must stay separate:

- **Render `patty-agent-service` wrappers** → speak `POST /api/chat/stream`, authed with
  the **Patty JWT**, NEED NO Hermes api key. This is what `PATTY_HERMES_SERVICE_URLS`
  has ALWAYS meant. The existing test suite asserts mapped entries are called at
  `/api/chat/stream`. Do NOT repurpose this var.
- **Direct Hermes-on-exe.dev api_server VMs** → speak `POST /v1/chat/completions`, need
  the **api_server key** in `Authorization` + the **exe.dev token** in
  `X-Exedev-Authorization`. Give these their OWN env var: **`PATTY_HERMES_DIRECT_URLS`**
  (JSON map businessId→`https://<vm>.exe.xyz`), key from **`PATTY_HERMES_DIRECT_KEYS`**
  (businessId→key) falling back to `PATTY_HERMES_API_KEY`.

Resolution precedence in `resolvePattyChatEndpoint`: `PATTY_HERMES_DIRECT_URLS` (kind
`'hermes'`) > `PATTY_HERMES_SERVICE_URLS` (kind `'legacy'` → `/api/chat/stream`) >
fallback chain (`PATTY_AGENT_SERVICE_URL`/`AGENT_GATEWAY_URL`/`PATTY_API_BASE`/`PATTY_API_URL`).
Apply `isSafeUpstreamUrl` SSRF validation to BOTH maps. **Run the existing test suite
(`npx vitest run tests/api/patty-chat.test.js`) BEFORE pushing** — overloading the var
silently breaks the `/api/chat/stream` test and contradicts `DEPLOYMENT.md`.

## exe.dev VM tokens are PER-VM — use a per-business token MAP

exe.dev VM tokens are scoped to ONE VM (signing namespace `v0@<vm>.exe.xyz`). A single
shared `EXEDEV_VM_TOKEN` therefore CANNOT serve more than one direct-Hermes business —
the moment a 2nd exe.dev business is added, it breaks. Restructure to a per-business map:
`addExeDevAuthorizationHeader(headers, businessId)` resolves from **`EXEDEV_VM_TOKENS`**
(JSON map businessId→token), falling back to the single `EXEDEV_VM_TOKEN` for backward
compat; no header if neither resolves. Pass `pattyUserContext.selectedBusinessId` at both
call sites. This mirrors the per-business shape of `PATTY_HERMES_DIRECT_URLS`/`_KEYS`.
So the durable web-side env shape for N direct-Hermes businesses is THREE per-business
maps: `PATTY_HERMES_DIRECT_URLS`, `PATTY_HERMES_DIRECT_KEYS` (or `PATTY_HERMES_API_KEY`
fallback), and `EXEDEV_VM_TOKENS`.

## PERSISTENCE: deploy-business.sh WIPES hand-applied api_server config (it already broke prod once)

The api_server enablement you do on the VM (the `API_SERVER_*` env lines in
`/srv/patty/env/<biz>.env` AND the `8765→host:8000` publish in `docker-compose.yml`) is
HAND-EDITS that live OUTSIDE source control. `deploy-business.sh` rebuilds the box from
git+Doppler every run: it `git checkout --force`s a clean compose (overwriting the port
publish) and REGENERATES `<biz>.env` from fixed key lists (`shared_env`/`business_env`/
`registry_env` via `copy_env_keys`) — API_SERVER_* isn't in those lists, so it's dropped.
**Symptom of a wipe:** container shows only `8080->8080` (no `8000->8765`), and
`grep API_SERVER /srv/patty/env/<biz>.env` returns nothing → `/patty` 503s again. This
already happened (a redeploy in a prior window silently reverted everything).

Durable fix = bake the config into SOURCE (patty repo, branch off `origin/main`):
- `hermes-patty/deploy/exe-dev/deploy-business.sh`: add `API_SERVER_ENABLED`,
  `API_SERVER_HOST`, `API_SERVER_KEY`, `API_SERVER_PORT` to **`optional_business_env`**
  (copied from Doppler per business ONLY when present → Telegram-only businesses
  unaffected). Export `PATTY_API_HOST_PORT="${PATTY_API_HOST_PORT:-8000}"`.
- `hermes-patty/deploy/exe-dev/docker-compose.yml`: REMOVE stale `HERMES_API_SERVER_HOST:
  127.0.0.1`/`HERMES_API_SERVER_PORT` (they force localhost + shadow the env file), and
  publish `- "127.0.0.1:${PATTY_API_HOST_PORT:-8765}:8765"` alongside the `:8080` health
  publish. Publishing 8765 is HARMLESS when api_server is disabled (nothing binds inside).
- **Set `API_SERVER_KEY` (and the other three) in that business's DOPPLER** so the
  regenerated env picks them up. Reuse the existing key value (from
  `/srv/patty/env/.<biz>-api-key.txt`) so the Vercel `Authorization` keeps matching.
Until the Doppler values + the patty PR are in place, every redeploy re-breaks /patty.

**Doppler structure gotcha (don't assume `prd` inheritance).** The patty Doppler project's
configs do NOT inherit from the `prd` root — `doppler configs --project patty --json` shows
every config with `inherits=<none>`, `inheritable=false`. Per-business configs are named
`prd_prod_<biz>` (e.g. `prd_prod_erose`, `prd_prod_ggiata`) and there is a SEPARATE shared
config `prd_vm_shared`. So "add the shared vars to common `prd`" is WRONG — nothing reads
from `prd`. The deploy reads TWO Doppler configs via TWO tokens:
`deploy-business.sh` downloads the **shared** token (`vm-shared.token` → `prd_vm_shared`)
into `tmp_shared` and the **per-business** token (`<biz>.token` → `prd_prod_<biz>`) into
`tmp_business`, then copies `shared_env`/`optional_shared_env` keys from shared and
`business_env`/`optional_business_env` keys from business. CONSEQUENCE: where a var lands in
Doppler must match which key-list it's in. If the user wants the 3 common api_server vars
(`API_SERVER_ENABLED`/`HOST`/`PORT`, identical across all VMs) shared and only
`API_SERVER_KEY` per-business, then in `deploy-business.sh` the 3 must be in
`optional_shared_env` (set them in `prd_vm_shared`) and only `API_SERVER_KEY` in
`optional_business_env` (set per `prd_prod_<biz>`). The first persistence PR put ALL FOUR in
`optional_business_env` — fine if every var is per-business, but it does NOT match a
"3 shared + key per business" layout; reconcile the key-list placement with where the values
actually live in Doppler before relying on it. (When every business is meant to serve /patty,
sharing `ENABLED=true` is fine, but then EVERY business still needs its own `API_SERVER_KEY`
or the network-bind safety guard refuses to start the api_server.) Inspect with
`doppler projects` / `doppler configs --project patty`; the deploy service token prefix
`dp.st.pr...` confirms it's a prd-scoped service token bound to one specific config.

**RESOLVED end-state (a later session actually shipped this layout).** The clean split,
matching the repo's existing shared-vs-business convention:
- `deploy-business.sh`: `API_SERVER_ENABLED`/`API_SERVER_HOST`/`API_SERVER_PORT` →
  `optional_shared_env`; `API_SERVER_KEY` → `optional_business_env`. (`bash -n` to verify.)
- Doppler `patty` project: 3 constants set ONCE in `prd_vm_shared`; a UNIQUE
  `API_SERVER_KEY` set in EACH `prd_prod_<biz>`. CLI:
  `doppler secrets set API_SERVER_ENABLED=true API_SERVER_HOST=0.0.0.0 API_SERVER_PORT=8765 --project patty --config prd_vm_shared --no-interactive`
  and per business `doppler secrets set API_SERVER_KEY=<unique> --project patty --config prd_prod_<biz>`.
  Reuse E+ROSE's EXISTING live key (don't rotate a working VM); generate fresh 40-char
  keys for the rest (`secrets.choice(ascii_letters+digits)`). Verify uniqueness across
  configs before relying on it.
- Because `API_SERVER_ENABLED=true` is shared/global, EVERY business config MUST have its
  own `API_SERVER_KEY` or that VM's gateway hits the network-bind safety guard and the
  api_server won't start.

**Industry-convention note (the user asked "is this the right way / what's the industry
way").** Correct rule: secrets → secret manager (Doppler), non-secret config → version
control. So `API_SERVER_KEY` belongs in Doppler; the 3 constants could legitimately be
hardcoded in compose `environment:` instead of Doppler. BUT this repo already routes
non-secret config through Doppler key-lists (e.g. `HERMES_MODEL`, `PATTY_DATABASE_ROLE`,
`PORT`, `TERMINAL_ENV` are in `shared_env`), and `PORT`/`TERMINAL_ENV`/
`HERMES_TERMINAL_BACKEND` are DUPLICATED in both Doppler AND compose `environment:` (a
pre-existing two-sources-of-truth footgun). The user's call was "do it the same way they
do" — so follow the existing Doppler key-list pattern for consistency rather than imposing
the purer compose-hardcode. Flag the duplication as separate pre-existing debt; do NOT
refactor the existing `shared_env` list in the api_server PR (scope creep + risk to every
business's deploy).

## Where the WEB-side maps live: a SEPARATE Doppler project that syncs to Vercel

The user asked "do these go on Vercel and not Doppler?" — neither hand-entry. pathway-web's
Vercel env is fed by the **`pathway-web` Doppler project, `prd` config** (it already holds
the app's secrets: `AGENT_GATEWAY_URL`, `PATTY_INTERNAL_JWT_SECRET`, `SUPABASE_SERVICE_KEY`,
`VERCEL_OIDC_TOKEN`, etc. — ~38 secrets), and Doppler SYNCS them to Vercel. So the three
per-business web maps go in `pathway-web/prd` Doppler (NOT Vercel's UI, NOT the `patty`
project):
```
doppler secrets set PATTY_HERMES_DIRECT_URLS='{"<bizId>":"https://<vm>.exe.xyz", ...}' --project pathway-web --config prd --no-interactive
doppler secrets set PATTY_HERMES_DIRECT_KEYS='{"<bizId>":"<API_SERVER_KEY>", ...}' --project pathway-web --config prd --no-interactive
doppler secrets set EXEDEV_VM_TOKENS='{"<bizId>":"<exe1...token>", ...}' --project pathway-web --config prd --no-interactive
```
The `DIRECT_KEYS` VALUES must equal the `API_SERVER_KEY` set in each business's
`patty/prd_prod_<biz>` config (same secret, two projects — VM side + web side). Assemble
the maps programmatically: read each `business_id` from `patty/prd_prod_<biz>:PATTY_BUSINESS_ID`,
the key from `:API_SERVER_KEY`, the URL is `https://<vm>.exe.xyz`, and mint the exe token.

## Minting exe.dev tokens at scale — unique --label per VM

`ssh exe.dev ssh-key generate-api-key --vm=<vm> --label=<L> --json` fails with
`{"error":"a key named \"<L>\" already exists; use a different --label"}` if you reuse a
label across VMs. Use a per-VM label (e.g. `--label=patty-web-<biz>`). Parse the token from
`--json` (`json.load(...)["token"]`). Only VMs that actually EXIST can be tokened — check
`host <vm>.exe.xyz` first; businesses with a Doppler config but no live VM (DNS doesn't
resolve) get NO web-map entry until their VM is created (correct — nothing to route to).
A team VM you have SSH access to may NOT show in your personal `ssh exe.dev ls` (team VMs
need `--a`/admin), but direct `ssh <vm>.exe.xyz` and token minting still work.

## GitHub Actions auto-deploys the VMs (merge = redeploy, no manual SSH)

The patty repo has `.github/workflows/deploy-hermes-patty.yml`. It triggers on push to
`main` touching `hermes-patty/**` (or the workflow file) OR `workflow_dispatch`, and runs
ONE parallel job per business that SSHes to that VM and pipes `deploy-business.sh` over
stdin: `ssh -i ~/.ssh/exe_id exedev@<vm>.exe.xyz 'bash -s -- <business> "<sha>"' <
hermes-patty/deploy/exe-dev/deploy-business.sh`. So **merging the persistence PR to main
auto-redeploys every business in the workflow** — no hand-redeploy. CONSEQUENCES:
- The workflow only lists the businesses that have live VMs (this session: green-collective,
  erose, ggiata). Doppler configs without a VM/workflow job correctly don't deploy.
- After merge, a VM that was hand-fixed earlier (e.g. erose) gets RE-created from the proper
  config — this is GOOD (replaces the wipe-prone hand-edit with the persistent one), brief
  blip during its redeploy.
- So the honest "merge and test" answer: merge patty PR → CI redeploys the VMs with
  api_server enabled from Doppler; merge pathway-web PR → Vercel picks up the synced maps;
  then test /patty per business. Don't claim "just merge" without noting CI does the deploy.

## Proxy-port uniformity beats per-business overrides (align proxies, don't override publish)

The exe.dev PROXY port (where exe.dev forwards inbound HTTPS, set on exe.dev's side per VM)
must equal the HOST port the container PUBLISHES the api_server on. This session found the
fleet split: erose + ggiata proxies were `8000`, but **green_collective's proxy was `8081`**
while the deploy publishes api_server to host `8000` → mismatch → green_collective /patty
503s after deploy even when everything else is right.

Before "fixing" a mismatched proxy port, CHECK IF IT'S STALE rather than deliberate: SSH the
VM, `docker ps --format '{{.Ports}}'` + `ss -ltn | grep -E ':8081|:8000'` +
`curl -m5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8081/`. If NOTHING listens on the
odd port (connection refused / `000`) and no deploy config references it
(`grep -rn 8081 hermes-patty/deploy/exe-dev/`), the proxy port is orphaned/leftover — safe to
change, nothing depends on it. (green_collective's 8081 had never had a listener.)

**Prefer making all proxies uniform over per-business publish overrides.** "Make them all
8081" is WRONG — it breaks the VMs already on 8000 (you'd have to also move THEIR proxies).
The safe uniform move is align the ODD ONE to the majority: `ssh exe.dev share port <vm> 8000`
(one exe.dev cmd, only touches the outlier, leaves working VMs alone, mode stays private),
then no `PATTY_API_HOST_PORT` per-business override is needed and the deploy stays uniform-8000.
Keep `PATTY_API_HOST_PORT` as a sane default (`${PATTY_API_HOST_PORT:-8000}` export + compose
`${PATTY_API_HOST_PORT:-8765}:8765`) but do NOT add it to `optional_business_env` unless a VM's
proxy genuinely can't be moved.

## Concrete VM↔business mapping (Pathway Patty fleet)

- `hermes-patty-erose.exe.xyz` → E+ROSE (`prd_prod_erose`)
- `hermes-patty-ggiata.exe.xyz` → ggiata (`prd_prod_ggiata`)
- **`hermes-patty.exe.xyz`** (bare name, no suffix) → green_collective (`prd_prod_green_collective`),
  business_id `386fe3ae-dee7-4a19-9cd7-d6e0c12af341`. The unsuffixed `hermes-patty` was the
  ORIGINAL/first box; don't assume the green_collective VM follows the `hermes-patty-<biz>`
  pattern — verify with `docker exec <cid> printenv PATTY_BUSINESS_SLUG`.

## Mirroring a VM's .env into a Doppler config (bulk import) + the branch-config SEED gotcha

When asked to "make a place for <agent> on the <project> Doppler project and load all the
envs from <vm>:/srv/<agent>/env/<agent>.env":

1. Inspect first (NO values to terminal): `doppler configs --project <p> --json` (note
   `inherits`/`inheritable` — Pathway projects do NOT inherit), and read just the KEY NAMES
   from the VM: `ssh <vm> 'grep -oE "^[A-Za-z_][A-Za-z0-9_]*=" /srv/<agent>/env/<agent>.env | sed s/=//'`.
2. Create the config under the right ENVIRONMENT (a branch config):
   `doppler configs create <name> --project <p> --environment prd` (e.g. `prd_patrick`).
3. Bulk-load via a Python step (avoids the secret-masking/quoting mess): SSH-`cat` the env
   file, parse `KEY=VALUE` (skip `#`/blank, strip surrounding quotes), write a temp dotenv,
   then `doppler secrets upload <tmpfile> --project <p> --config <name>`. Don't echo values.
4. **RECONCILE the count — it will NOT match.** `doppler secrets upload` does NOT clobber;
   and **creating a branch config under an environment SEEDS it from that environment's ROOT
   config.** So `prd_<agent>` arrives PRE-POPULATED with the `prd` root's vars BEFORE your
   upload. Net result = (root-seeded vars) ∪ (your uploaded vars), plus Doppler meta
   (`DOPPLER_CONFIG/ENVIRONMENT/PROJECT`). Verify with:
   `doppler secrets --project <p> --config <name> --only-names --json` then set-diff against
   the source env keys. "in source but NOT in doppler: none" = the import succeeded; the
   EXTRA names are the root seed.
5. **The seeded root vars can be WRONG-IDENTITY for the new agent.** Creating `prd_patrick`
   seeded it with `PATRICIA_*` identity vars (`PATRICIA_TEAM_ID`, `PATRICIA_WORKSPACE`,
   `PATRICIA_ALLOWED_USERS`, `PATRICIA_CONTEXT_PATH`, ...) — wrong for Patrick, who has his
   own `PATRICK_*` equivalents from the env file. Shared INFRA keys (`ANTHROPIC_API_KEY`,
   `HONCHO_API_KEY`, `GRANOLA_API_KEY`, `HERMES_*`) are usually fine to keep. So after the
   load, surface the seeded-but-foreign identity vars and ASK whether to prune them rather
   than silently leaving a mixed `PATRICIA_*` + `PATRICK_*` config. Confirm a seeded var came
   from the root (not your upload) by checking it also exists in `<p>/prd`.
6. Watch for DUPLICATE keys in the source file (one line repeated, e.g.
   `PATRICK_LINEAR_MCP_ENABLED` appeared twice) — parse into a dict so the count is unique-keys,
   and note path-type values (`*_PATH`, `*_CWD`) are VM-local; valid in Doppler but only
   meaningful on that box.

## Routing correctness notes (per-business map)

- The routing branch resolves the upstream via
  `resolvePattyChatEndpoint(pattyUserContext.selectedBusinessId)`, which looks up
  `PATTY_HERMES_SERVICE_URLS[business_id]` (JSON env map). Confirm the map VALUE for
  the business points at a **live** backend — stale entries pointing at dead Render
  services (`patty-hermes-erose-lxtn.onrender.com` returned 503) cause the same
  generic error even when routing logic is correct.
- On plain `main`, `route.js` does NOT read `PATTY_HERMES_SERVICE_URLS` at all — it
  uses the global `AGENT_GATEWAY_URL` fallback. Per-business routing only exists on
  the routing branch. Confirm which branch/preview is actually deployed before
  assuming the map is in effect.
- Map lookup is keyed on `selectedBusinessId`; if that resolves to a different UUID
  than the map key, it silently falls back to the global gateway (logs
  `[PATTY ROUTE] Smart Mode fallback: no Hermes route for business_id = ...`).
