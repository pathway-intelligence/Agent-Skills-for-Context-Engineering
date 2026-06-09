# /patty single-business routing triage (E+ROSE case study)

Symptom: at `/patty`, ONE business gets "Something went wrong. Please try again." while every
other business works fine. User even reported it on a plain "hi" (no SQL involved).

## Why this is a routing bug, not a backend bug

`my-app/src/app/api/patty/chat/route.js` resolves the upstream agent endpoint. On `main` the
resolution is a single GLOBAL chain (no per-business awareness):

```js
const endpoint = (
  process.env.AGENT_GATEWAY_URL ? `${...}/api/chat/stream`
  : process.env.PATTY_API_BASE ? `${...}/api/chat/stream`
  : coerceToStream(process.env.PATTY_API_URL) || 'https://pathway-agents.onrender.com/api/chat/stream'
)
```

If upstream returns non-OK, the route replies `{error:'Upstream API error'}` with 502 →
the chat UI renders "Something went wrong. Please try again." Other businesses work because
they're correctly served by the shared global upstream; the odd-one-out business is meant to
run on its own backend but `main` has no way to route there.

The per-business reader lives on branch `feat/patty-hermes-web-routing-config`:

```js
function resolvePattyChatEndpoint(selectedBusinessId) {
  const hasHermesRouteMap = Boolean(process.env.PATTY_HERMES_SERVICE_URLS)
  const hermesServiceUrls = parsePattyHermesServiceUrls(process.env.PATTY_HERMES_SERVICE_URLS)
  const mappedServiceUrl = selectedBusinessId ? hermesServiceUrls[selectedBusinessId] : null
  ...
}
// caller: const endpoint = resolvePattyChatEndpoint(pattyUserContext.selectedBusinessId)
```

So `PATTY_HERMES_SERVICE_URLS` existing in `.env.local` is NOT proof routing works — the CODE
that reads it must also be deployed (right branch / merged).

## Two independent failure modes (E+ROSE hit both)

1. CODE: running `main`, which ignores `PATTY_HERMES_SERVICE_URLS` → every business goes to the
   global `pathway-agents.onrender.com`. Fix: be on `feat/patty-hermes-web-routing-config` (or merge it).
2. MAP VALUE: `.env.local` mapped `3c773c27-d937-4091-843b-4fa67318609d` (E+ROSE) to
   `https://patty-hermes-erose-lxtn.onrender.com`, which returned **503 (dead)**. The only LIVE
   E+ROSE backend was the exe.dev VM `https://hermes-patty-erose.exe.xyz` (**307 = healthy**).

Backend probe results from the session:
```
503  patty-hermes-erose-lxtn.onrender.com        (dead — where main's map pointed)
503  patty-hermes-internal-erose.onrender.com    (dead)
307  hermes-patty-erose.exe.xyz                   (ALIVE — the VM, correctly linked to E+ROSE)
```

## Step-by-step triage

1. Reproduce and note whether other businesses work (they did). One-business failure ⇒ routing.
2. Find/confirm the failing business's live backend: SSH the candidate box, `docker ps`,
   `docker exec <cid> sh -c 'env | grep -iE "PATTY_BUSINESS|SLUG|RESTAURANT"'`. E+ROSE VM showed
   `PATTY_BUSINESS_ID=3c773c27-...`, slug `e-rose`, clean Hermes gateway startup, HTTP 200 on
   `127.0.0.1:8080/` and `/health`. Box = healthy.
3. Tail logs WITH timestamps and compare to box `date -u`. The failing "hi" left NO new log line
   ⇒ request never reached the container ⇒ break is upstream. (The loud `execute_sql` `%`-placeholder
   error in the log was from minutes earlier — a RED HERRING, not the cause of "hi" failing.)
4. Probe public endpoint: `curl -m15 -o /dev/null -w "%{http_code}" https://<vm>.exe.xyz/` → 307
   means exe.dev's auth/proxy is up and bridging to the container.
5. Read `route.js` endpoint resolution + check `.env.local` for `PATTY_HERMES_SERVICE_URLS` and the
   global fallbacks (`AGENT_GATEWAY_URL` etc.). Confirm which branch is running.
6. Probe EVERY candidate backend URL for the business; pick the one that's alive.

## Fix (both parts)

1. In `pathway-web/my-app/.env.local`, point the business's map entry at the live backend, e.g.
   `"3c773c27-...":"https://hermes-patty-erose.exe.xyz"` instead of the dead Render service.
2. Ensure the routing reader is deployed: be on `feat/patty-hermes-web-routing-config` (or merge it),
   otherwise `route.js` ignores the map and the env change does nothing.
3. Before trusting an exe.dev VM as the web backend, verify it serves the web contract
   (`POST /api/chat/stream`, `Authorization: Bearer <jwt>`, JSON `{phone_number, message}`, NDJSON).
   A raw Hermes gateway / minimal health wrapper returns `501 Unsupported method`.

## Side note: the execute_sql `%` placeholder bug (separate issue)

`compat_tools._execute_scoped_sql` (compat_tools.py ~line 323) f-string-injects the agent's SQL
into `f"select * from ({sql}) as patty_query_result limit %s"` and passes a psycopg `%s` param.
When the agent's SQL contains a `LIKE '%x%'`, psycopg sees the bare `%'` and errors:
`only '%s','%b','%t' are allowed as placeholders, got '%''`. Affects ALL businesses. Fix: drop the
bound param and inline the sanitized int — `f"... limit {int(row_limit)+1}"` (row_limit already
comes from `_clamp_max_rows`). This is unrelated to the routing failure above; don't conflate them.
