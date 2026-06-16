# Patty public dashboard router pattern

Use when a Patty business VM exposes both a Hermes dashboard container and a Patty/Hermes gateway API container behind an exe.dev hostname.

## Symptom

- Public `/health` works.
- Public `/dashboard`, `/sessions`, or `/kanban` returns 404, reloads, flickers, or appears to think Hermes is stopped.
- VM-local dashboard is healthy: `curl http://127.0.0.1:9119/dashboard` returns the Hermes dashboard shell.
- Public host port is wired to the Patty API server (`host :8000 -> container :8765`) rather than the dashboard (`:9119`).

## Root cause

The Hermes dashboard SPA owns top-level routes and its own `/api/*` namespace:

- `/`, `/dashboard`, `/sessions`, `/kanban`, `/settings`, etc.
- `/assets/*`
- `/dashboard-plugins/*`
- `/api/status`, `/api/sessions*`, `/api/dashboard/*`, `/api/plugins/*`, and many other dashboard `/api/*` endpoints

The Patty callable API owns:

- `/health`
- `/ready` if implemented by that deployment
- `/v1/*`

Routing dashboard `/api/sessions*` to the Patty API server causes repeated `401 invalid_api_key` responses and browser reload/flicker loops. Routing `/sessions` to the Patty API server causes 404.

## Correct router split

Put a small front router on the public host port. Route:

- `clean == /health` or `/ready`, and `/v1/*` -> `hermes-patty:8765`
- everything else -> `hermes-dashboard:9119`

Include typo handling for `/dashbaord` -> `/dashboard` if useful for operator ergonomics.

## Status endpoint nuance

In split-container Patty deployments, dashboard `/api/status` may report `gateway_running:false` because the gateway is running in the sibling `hermes-patty` container, not in the dashboard container. If this confuses operators, merge `/api/status` at the public router layer:

1. Fetch dashboard `/api/status` from `hermes-dashboard:9119`.
2. Probe `hermes-patty:8765/health`.
3. If healthy, override/add:
   - `gateway_running: true`
   - `gateway_state: running_external`
   - `gateway_health_url: /health`
   - `external_gateway_note` explaining the split-container deployment.

## Verification recipe

From the VM:

```bash
for p in / /sessions /kanban /dashboard /api/status /api/sessions?limit=5\&offset=0 /api/plugins/kanban/boards /health /v1/capabilities; do
  curl -sS -o /tmp/r -D /tmp/h -w "${p} HTTP %{http_code} %{content_type}\n" "http://127.0.0.1:8000$p"
  grep -i 'x-patty-public-router' /tmp/h || true
  head -c 120 /tmp/r; echo
 done
```

Expected unauthenticated behavior:

- Dashboard shell routes -> 200 HTML, router header `dashboard`.
- Dashboard API routes -> 401 `{"detail":"Unauthorized"}` without SPA token, router header `dashboard`.
- Dashboard API routes with `X-Hermes-Session-Token` extracted from the shell -> 200.
- `/health` -> 200 from Patty API, router header `api`.
- `/v1/capabilities` -> 401 invalid API key without Patty API key, router header `api`.
- Patty API logs should not show repeated invalid-key spam for dashboard browser `/api/sessions*` requests.

## Pitfalls

- Do not patch the health shim to proxy dashboard paths if exe.dev is not actually hitting the health shim. Confirm host-port wiring first.
- Do not special-case only `/api/dashboard/*` and `/api/plugins/*`; the dashboard bundle uses many `/api/*` endpoints, especially `/api/sessions*` and `/api/status`.
- Do not trust `/api/status gateway_running:false` at face value in split-container deployments; check the sibling gateway container and `/health`.
- Do not expose `--insecure` dashboard naked; keep it behind exe.dev/team auth or equivalent access control.
