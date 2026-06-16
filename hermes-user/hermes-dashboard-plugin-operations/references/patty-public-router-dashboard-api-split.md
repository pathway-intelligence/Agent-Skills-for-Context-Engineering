# Patty public-router dashboard/API split

Session lesson from exposing a Patty business Hermes dashboard through exe.dev.

## Symptom

- VM-local dashboard works on `127.0.0.1:9119`.
- Public hostname health works, but `/dashboard` returns `404: Not Found`.
- After proxying only `/dashboard` and assets, the dashboard becomes glitchy: Kanban flashes/reloads and logs show repeated invalid API key warnings for `/api/sessions?...`.
- Dashboard `/api/status` may report `gateway_running:false` even though the gateway is healthy, because dashboard and gateway run in sibling containers.

## Cause

The public exe.dev route was pointing at the Patty API/gateway port (`host :8000 -> container :8765`) while the Hermes dashboard ran separately on `:9119`. The Hermes dashboard SPA owns top-level routes and its full `/api/*` namespace. Sending `/api/sessions`, `/api/status`, or `/api/plugins/kanban/*` to the Patty API server causes 401 invalid-key loops and flicker.

## Correct routing pattern

For a public hostname intended to serve the Hermes dashboard, put a small front router on the public host port:

- Route to `hermes-dashboard:9119`:
  - `/`
  - `/dashboard`, `/dashboard/`
  - typo compatibility `/dashbaord`
  - top-level SPA routes such as `/sessions`, `/kanban`, `/settings`
  - `/assets/*`
  - `/dashboard-plugins/*`
  - `/favicon.ico`
  - **all `/api/*` dashboard endpoints**
- Route to `hermes-patty:8765`:
  - `/health`
  - `/ready`
  - `/v1/*`

If the dashboard container's `/api/status` says `gateway_running:false` because the gateway is in a sibling container, either explain the split or merge status at the router layer using the sibling gateway `/health`.

## Verification checklist

VM-local curls through the public router:

```bash
curl -D - http://127.0.0.1:8000/dashboard
curl -D - http://127.0.0.1:8000/sessions
curl -D - http://127.0.0.1:8000/kanban
curl -D - http://127.0.0.1:8000/api/dashboard/plugins
curl -D - http://127.0.0.1:8000/health
curl -D - http://127.0.0.1:8000/v1/capabilities
```

Then extract the dashboard SPA session token and verify token-authenticated endpoints:

```bash
curl -H "X-Hermes-Session-Token: $TOKEN" \
  http://127.0.0.1:8000/api/sessions?limit=5\&offset=0
curl -H "X-Hermes-Session-Token: $TOKEN" \
  http://127.0.0.1:8000/api/plugins/kanban/boards
```

Expected: dashboard routes/API show the router dashboard header and return 200 with token; `/health` and `/v1/*` show the API header. Public unauthenticated URL should hit the exe.dev auth wall (401), not backend 404.
