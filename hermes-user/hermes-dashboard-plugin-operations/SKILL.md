---
name: hermes-dashboard-plugin-operations
description: Use when creating, debugging, deploying, or verifying Hermes dashboard plugins, especially custom dashboard tabs with plugin_api.py backends and profile-aware runtime inspection.
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [hermes, dashboard, plugins, fastapi, profiles, deployment, verification]
---

# Hermes Dashboard Plugin Operations

## Overview

Use this skill when adding or troubleshooting a Hermes dashboard plugin: a custom tab, dashboard static assets, backend plugin API routes, or profile/runtime inspector UI.

Dashboard plugins are not just static files. A working plugin has both Hermes plugin-loader shape and dashboard asset shape. Missing either side leads to the classic nonsense: manifest/assets may serve, but backend API routes 401/fall through or the tab fails to appear. Do not guess. Verify the plugin registry and routes directly.

## Required Plugin Shape

A dashboard plugin directory should include:

```text
<plugin-name>/
├── plugin.yaml
├── __init__.py
└── dashboard/
    ├── manifest.json
    ├── plugin_api.py        # optional, only for backend routes
    └── dist/
        ├── index.js
        └── style.css        # optional
```

`__init__.py` must expose `register(...)`, even for dashboard-only plugins:

```python
from __future__ import annotations


def register(*_args, **_kwargs) -> None:
    return None
```

Without `__init__.py` or `register()`, Hermes can log plugin-loader warnings and fail to mount backend routes even when `/dashboard-plugins/<name>/manifest.json` appears to work.

## Dashboard Manifest Pattern

`dashboard/manifest.json` should name the tab and assets:

```json
{
  "name": "my-plugin",
  "label": "My Plugin",
  "description": "What this tab shows",
  "icon": "Shield",
  "version": "0.1.0",
  "tab": { "path": "/my-plugin", "position": "after:kanban" },
  "entry": "dist/index.js",
  "css": "dist/style.css",
  "api": "plugin_api.py"
}
```

Frontend bundles should register with the dashboard SDK:

```javascript
(function () {
  "use strict";
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;
  const React = SDK.React;
  // ... component code ...
  window.__HERMES_PLUGINS__.register("my-plugin", MyPluginPage);
})();
```

Use `SDK.fetchJSON('/api/plugins/<name>/...')` for backend calls so auth/session handling works in both loopback and gated dashboard modes.

## Backend API Pattern

`dashboard/plugin_api.py` should expose a FastAPI router:

```python
from fastapi import APIRouter

router = APIRouter()

@router.get('/snapshot')
async def snapshot():
    return {'ok': True}
```

Hermes mounts this under:

```text
/api/plugins/<plugin-name>/snapshot
```

Sanitize secrets aggressively. Redact values whose key names end in token, key, secret, password, credential, dsn, url, or similar. For runtime inspection plugins, read profile configs/docs but never return raw `.env` values.

## Profile-Aware Runtime Inspection

When building an inspector for Hermes profiles, do not show only the default/root `HERMES_HOME`. Collect per-profile views:

- default profile: `HERMES_HOME/`
- named profiles: `HERMES_HOME/profiles/<profile>/`

For each profile, gather:

- `profile.yaml`
- `config.yaml` sanitized
- `SOUL.md`, `SYSTEM.md`, `AGENTS.md`, `CLAUDE.md`, `README.md` when present
- `memories/MEMORY.md` and `memories/USER.md` when present
- `skills/**/SKILL.md` summary/count
- enabled toolsets from that profile config
- model/config quality levers for that exact profile

The UI should include a profile selector/lens. Do not bury profile differences in a single flat docs list — the user needs to compare `default`, worker profiles, reviewer profiles, and templates quickly.

## Construction vs Operations Coverage

This is the umbrella skill for Hermes dashboard plugin work. It covers both:

- **Construction**: plugin directory shape, `plugin.yaml`, `__init__.py/register()`, `dashboard/manifest.json`, frontend SDK registration, optional FastAPI `plugin_api.py`, and temporary `HERMES_HOME` smoke tests.
- **Operations**: profile-aware runtime inspection, local-vs-remote dashboard scope, token-gated API verification, VM/Fleet routing, stale container assets, Kanban dashboard UX, and production dashboard triage.

For a compact original construction-focused runbook, see `references/patrick-inspector-dashboard-plugin.md`. Treat that as a concrete example under this umbrella, not a separate skill root.

## Verification Workflow

Local syntax checks:

```bash
node --check plugins/<name>/dashboard/dist/index.js
python -m py_compile plugins/<name>/dashboard/plugin_api.py
```

Local dashboard smoke test:

```bash
TMP=/tmp/hermes-dashboard-plugin-test
rm -rf "$TMP"
mkdir -p "$TMP/plugins"
cp -R plugins/<name> "$TMP/plugins/"
cat > "$TMP/config.yaml" <<'YAML'
provider: openai
model: test-model
toolsets: [file, terminal]
plugins:
  enabled: [<name>]
YAML
HERMES_HOME="$TMP" hermes dashboard --host 127.0.0.1 --port 9137 --no-open --skip-build
```

Verify registry/assets:

```bash
curl -fsS http://127.0.0.1:9137/api/dashboard/plugins
curl -fsS http://127.0.0.1:9137/dashboard-plugins/<name>/manifest.json
curl -fsS http://127.0.0.1:9137/dashboard-plugins/<name>/dist/index.js | head
```

Backend plugin routes are session-token protected. Extract the SPA token from `/` and pass it as `X-Hermes-Session-Token`:

```bash
TOKEN=$(python3 - <<'PY'
import re, urllib.request
html = urllib.request.urlopen('http://127.0.0.1:9137/').read().decode()
print(re.search(r'__HERMES_SESSION_TOKEN__="([^"]+)"', html).group(1))
PY
)
curl -fsS -H "X-Hermes-Session-Token: $TOKEN" \
  http://127.0.0.1:9137/api/plugins/<name>/snapshot
```

## Local vs Remote Dashboard Scope

Dashboard plugin lists are per `HERMES_HOME`. Do not expect local Hermes, Patrick VM Hermes, and profile-specific Hermes homes to show one merged plugin universe.

Common Pathway operator split:

- Local Hermes dashboard: usually `http://localhost:9119`, `HERMES_HOME=~/.hermes`; this is where Pathway fleet plugins such as `pathway-agents`, `pathway-product-roadmap`, and local operator tabs live.
- Patrick VM dashboard tunnel: commonly `http://localhost:9919`, forwarding to VM `127.0.0.1:9119`, `HERMES_HOME=/var/data/hermes`; this shows Patrick runtime plugins such as `patrick-inspector` plus bundled plugins.
- Project/source plugins under a repo are not automatically visible in local `~/.hermes/plugins` unless installed/copied there or loaded by the active dashboard source rules.

When updating the local Pathway Agents fleet tab (`/pathway-agents`), remember it is backed by local plugin data, typically `~/.hermes/plugins/pathway-agents/agents.json`. Exposing a VM through exe.dev does not automatically add it to the tab. Add/update an agent card there and prefer explicit Hermes dashboard URLs like `https://<vm>.exe.xyz/dashboard` with `health_url=https://<vm>.exe.xyz/api/dashboard/plugins`; root URLs can work but confuse operators and may look like a generic service link. See `references/pathway-agents-fleet-cards.md` for the card shape and token-authenticated API verification.

When a user says “I can’t see all plugins” or “where is the fleet tab”, first identify which port/dashboard they are looking at. Verify with `/api/status` (`hermes_home`, `config_path`) and `/api/dashboard/plugins`. If needed, install/copy the plugin into the target `HERMES_HOME/plugins` and restart the dashboard, instead of opening the wrong URL and claiming success.

## Remote/VM Dashboard Verification

Public exe.dev URLs can be protected by an outer login wall. If the dashboard is bound on the VM loopback, open it through an SSH tunnel instead of assuming the public URL proves anything:

```bash
ssh -f -N -L 127.0.0.1:9919:127.0.0.1:9119 \
  -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o ExitOnForwardFailure=yes \
  exedev@hermes-patrick.exe.xyz
open -a Vivaldi http://localhost:9919/<plugin-tab>
```

Verify via the tunnel:

```bash
curl -fsS http://127.0.0.1:9919/api/dashboard/plugins
curl -fsS http://127.0.0.1:9919/dashboard-plugins/<name>/manifest.json
```

If the user wants the dashboard reachable through Pathway fleet forwarding, loopback-only binding is the wrong dish. Update the VM compose/service to publish the dashboard on a fleet-reachable interface, typically:

```yaml
ports:
  - "${PATRICK_DASHBOARD_BIND_HOST:-0.0.0.0}:${PATRICK_DASHBOARD_HOST_PORT:-9119}:9119"
```

Then redeploy and verify both routing and safety:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@hermes-patrick.exe.xyz '
  cd /srv/patrick/deploy-checkouts/patrick/hermes-patrick/deploy/exe-dev
  docker compose -p hermes-patrick ps hermes-dashboard
  ss -ltnp | grep -E ":9119\\b"
  curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
'
```

Expected fleet-forwardable socket evidence is `0.0.0.0:9119->9119/tcp` in compose output or `0.0.0.0:9119` in `ss`. Keep the service behind fleet/exe.dev access control; Hermes dashboard `--insecure` must not be exposed naked to the public internet.

For Patty business VMs, exe.dev may route the public hostname to the Hermes API server host port (commonly host `:8000` -> container `:8765`) while the dashboard is alive separately on `:9119`. Symptom: `/health` works but `/dashboard` returns `404: Not Found`; VM-local `curl http://127.0.0.1:9119/dashboard` returns 200. Do not patch the health shim and call it done — wrong oven. Add a small public-router/front proxy on the host public port. For a dashboard-hosted public URL, route the Hermes dashboard SPA and its whole dashboard API namespace to `hermes-dashboard:9119`: `/`, `/dashboard`, typo `/dashbaord`, top-level SPA routes such as `/sessions` and `/kanban`, `/assets/`, `/dashboard-plugins/`, `/api/*`, and `/favicon.ico`. Route Patty's external callable API/health paths (`/health`, `/ready`, `/v1/*`) to `hermes-patty:8765`. Do not send `/api/sessions`, `/api/status`, `/api/plugins/kanban/*`, or other dashboard bundle `/api/*` calls to the Patty API server; that produces invalid-key loops and glitchy reload flashes. If dashboard and gateway run in sibling containers, `/api/status` from the dashboard container may report `gateway_running:false`; either explain that split or merge status at the router layer with actual `/health` from the gateway container. Remove the direct host mapping from the API service so the router owns the public port. Verify on the VM with `curl -D - http://127.0.0.1:8000/dashboard`, `curl -D - http://127.0.0.1:8000/sessions`, token-authenticated `/api/sessions`, token-authenticated `/api/plugins/kanban/boards`, and `/health`; headers should show dashboard for dashboard routes and API for `/health`/`/v1/*`. Then verify the unauthenticated public URL returns the exe.dev auth wall (401) rather than backend 404.

If the user says the tab is missing, check the plugin registry endpoint first. Do not just open the public URL and declare victory — that is a muppet move.

When improving a dashboard plugin, verify both the source tree and the live container/assets. Bundled plugin assets may exist in multiple containers (for example a gateway/runtime container and a dashboard container); patching only one leaves the browser serving stale JS/CSS. After copying files, verify with a cache-busted fetch for the exact class/function names you added, and restart the dashboard container if needed.

## Kanban Dashboard UX / Patrick Board Finder Lessons

When improving or debugging the Kanban dashboard for Patrick-style board-per-request usage, treat board discovery as a first-class UX problem, not a raw `<select>` problem:

- Verify against the actual Kanban plugin API (`/api/plugins/kanban/boards`, `/api/plugins/kanban/board?board=<slug>`) with a dashboard session token. Do not infer current state from session history or chat transcripts when the user asks about Kanban.
- The Kanban UI stores the selected board in `localStorage` under `hermes.kanban.selectedBoard`; query params like `?board=<slug>` may be used by backend fetches but are not necessarily honored as a deep-link selector. If adding deep links, explicitly wire URL parsing into the frontend.
- Patrick board display names can be misleading because follow-up messages can mutate the visible name to nonsense like `Patrick • slack • ?` or `Patrick • slack • is this done`. Board search/switching should index immutable slug plus derived discovery fields: original root task title, latest task title, last comment preview, active task titles, assignees, and status counts.
- For progress visibility, show board-level KPIs (percent done, running, blocked/review, ready) and a clickable "needs attention" list above the columns; also show latest worker summaries/results directly on task cards so operators do not have to open every drawer.
- On Patrick VM, dashboard assets/API may need to be copied into both the Patrick runtime container and the dashboard container. Verify the served assets over the dashboard tunnel after restart (`/dashboard-plugins/kanban/dist/index.js`, `/style.css`) rather than assuming a copy into one container is live.

## Common Pitfalls

1. Static-only plugin: manifest and JS serve, but no `__init__.py/register()`, so Hermes plugin loading is incomplete.
2. Backend route 401 confusion: `/api/plugins/<name>/...` requires a dashboard session token. Use `SDK.fetchJSON` in the UI and `X-Hermes-Session-Token` in curl probes.
3. Public URL auth wall: exe.dev may show login even when VM-local dashboard is healthy. Tunnel to localhost for operator verification.
4. Default-profile tunnel vision: runtime inspectors must show named profiles separately. Workers/reviewers often have different prompts, skills, models, and tools.
5. Secrets in snapshots: config inspection must redact secret-like keys before returning JSON.
6. Dashboard-as-truth fallacy: `/api/dashboard/plugins` proves registration; plugin API and asset curls prove route mounting/assets; UI opening proves final render.

## Related Reference

See `references/patrick-inspector-profile-lens.md` for the Patrick inspector implementation notes and the exact verification pattern used for profile-aware dashboard data.

See `references/patrick-inspector-dashboard-plugin.md` for the original compact dashboard-plugin construction example: plugin shape, manifest/API pattern, temporary `HERMES_HOME` smoke test, and token-gated backend route verification.

See `references/kanban-board-finder-progress.md` for the Patrick Kanban board-finder/progress UX pattern: live Kanban API verification, immutable-slug/root-title search, misleading mutable display names, progress KPIs, and Patrick VM dual-container deployment verification.

See `references/patty-public-router-dashboard-api-split.md` for the Patty business VM public-router pattern: dashboard hostnames must route the SPA and full `/api/*` dashboard namespace to the dashboard container while `/health` and `/v1/*` go to the Patty API/gateway container.

See `references/patty-public-dashboard-router.md` for Patty business VM public routing: splitting dashboard SPA/API routes from Patty `/v1`/health routes, avoiding `/api/sessions` invalid-key flicker loops, and merging split-container gateway status.
