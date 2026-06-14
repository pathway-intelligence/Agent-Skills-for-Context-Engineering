# Pathway fleet dashboard plugin pattern

Session-derived details from building a lightweight Pathway agents dashboard plugin.

## Use case

The user wanted a quick but visually polished Hermes dashboard plugin to list Pathway agents (Patrick, Patricia, Patty E+Rose, Patty ELT, etc.) with status dots and dashboard links. The correct v1 was plugin-only, static/new-tab links, no Hermes fork, no iframe embedding.

## Working plugin layout

```text
~/.hermes/plugins/pathway-agents/
├── agents.json
└── dashboard/
    ├── manifest.json
    ├── plugin_api.py
    └── dist/
        ├── index.js
        └── style.css
```

Manifest essentials:

```json
{
  "name": "pathway-agents",
  "label": "Pathway Agents",
  "description": "Fleet view for Pathway Hermes agents and dashboards.",
  "icon": "Network",
  "version": "0.1.0",
  "tab": { "path": "/pathway-agents", "position": "after:analytics" },
  "entry": "dist/index.js",
  "css": "dist/style.css",
  "api": "plugin_api.py"
}
```

## Backend lessons

- Put editable fleet data in plugin-owned `agents.json` when nested-list config via `hermes config set` would serialize as a YAML string. Let `plugin_api.py` prefer file config, then optional config.yaml override, then defaults.
- `plugin_api.py` should expose `router = APIRouter()` and route `/agents`; Hermes mounts it at `/api/plugins/pathway-agents/agents`.
- For a capabilities tab, add `/agents/{agent_id}/capabilities` and have it return normalized `skills.items` plus `toolsets.items`. For the local dashboard (`127.0.0.1:9119`), introspect in-process with `_find_all_skills()`, `get_disabled_skills()`, `_get_effective_configurable_toolsets()`, `_get_platform_tools()`, and `resolve_toolset()` instead of HTTP, because unauthenticated self-curl returns 401. For remote/tunneled agents, proxy `/api/skills` and `/api/tools/toolsets` and forward `X-Hermes-Session-Token`, `Authorization`, and `Cookie` headers when present; show HTTP/auth errors in the UI instead of pretending the data exists.
- Restart the dashboard after adding/changing `plugin_api.py`; API routes are imported at web-server startup.
- For Hermes dashboards behind auth, a health probe returning HTTP 401 can be counted as `online` because the service is reachable and auth is doing its job. Treat 2xx-4xx as reachable for simple fleet status; timeouts/connect errors are offline.

## Frontend lessons

- Use the host SDK:
  - `const SDK = window.__HERMES_PLUGIN_SDK__`
  - `const React = SDK.React`
  - `SDK.fetchJSON("/api/plugins/pathway-agents/agents")`
  - `window.__HERMES_PLUGINS__.register("pathway-agents", Page)`
- Build as plain JS/CSS for a simple local plugin. No full build pipeline required for a polished v1.
- New-tab dashboard buttons avoid CORS/auth/iframe issues.

## Importing the plugin into a repo skill bundle

When the user says the current repo is importing all skills and asks to import the Pathway Agents dashboard plugin there, treat the plugin as an artifact in addition to a live Hermes plugin:

1. Copy `~/.hermes/plugins/pathway-agents/` into the repo bundle under `plugins/pathway-agents/`, excluding `__pycache__` and `*.pyc`.
2. Preserve the dashboard shape (`dashboard/manifest.json`, `dashboard/plugin_api.py`, `dashboard/dist/index.js`, `dashboard/dist/style.css`) plus `agents.json`.
3. Add `plugins/pathway-agents/SOURCE.md` with provenance and the wired dashboard/service endpoints.
4. Update the repo bundle `MANIFEST.json` with a `kind: dashboard-plugin` item and recompute total/by-kind/by-category counts if that manifest tracks them.
5. If you improve the imported artifact and the user wants it live now, sync the changed files back to `~/.hermes/plugins/pathway-agents/` as well.
6. Verify both bundle and live copies: JSON syntax, `python -m py_compile plugin_api.py`, `node --check index.js`, `/api/dashboard/plugins`, static asset HTTP 200s, and authenticated `/api/plugins/pathway-agents/agents` using the dashboard session token. Raw unauthenticated curl to plugin APIs may 401 and still be healthy.

Endpoint wiring lessons from the import session:

- Keep `http://127.0.0.1:9119` for the local Hermes dashboard.
- Keep Patrick as `http://127.0.0.1:9120` with tunnel target `hermes-patrick.exe.xyz:9119`.
- Patricia's dashboard target can be recorded as `http://127.0.0.1:9121` -> `patricia.exe.xyz:9119`; it will show offline until the local SSH tunnel is running.
- Patty E+Rose may be a service rather than a dashboard; record `service_url`/`health_url` separately and let the frontend button say "Open service" when no `dashboard_url` exists.
- Render service IDs alone are not enough to build public dashboard links if the Render workspace is not selected; record them as unconfigured rather than guessing.

## Verification commands used

```bash
# Dashboard process / tunnel presence
lsof -nP -iTCP:9119 -sTCP:LISTEN
lsof -nP -iTCP:9120 -sTCP:LISTEN

# Static checks
/Users/akash/.hermes/hermes-agent/venv/bin/python -m py_compile ~/.hermes/plugins/pathway-agents/dashboard/plugin_api.py
node --check ~/.hermes/plugins/pathway-agents/dashboard/dist/index.js

# Manifest discovery
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins

# Static asset serving
curl -sS -o /tmp/pa_asset -w '%{http_code}' http://127.0.0.1:9119/dashboard-plugins/pathway-agents/dist/index.js
curl -sS -o /tmp/pa_asset -w '%{http_code}' http://127.0.0.1:9119/dashboard-plugins/pathway-agents/dist/style.css
```

For plugin API verification with dashboard auth, raw curl may 401. Either use browser/plugin UI or fetch the SPA and provide `X-Hermes-Session-Token` from `window.__HERMES_SESSION_TOKEN__`.

## Pathway-specific defaults from this session

- Local Hermes dashboard: `http://127.0.0.1:9119`
- Forwarded Patrick dashboard: `http://127.0.0.1:9120`
- Patrick remote source: `hermes-patrick.exe.xyz:9119` forwarded locally
- Initial wired agents: Patrick + Local Hermes
- Placeholder agents needing dashboard URLs: Patricia, Patty E+Rose, Patty ELT
