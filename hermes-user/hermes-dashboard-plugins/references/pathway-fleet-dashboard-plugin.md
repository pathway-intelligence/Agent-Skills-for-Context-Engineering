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
