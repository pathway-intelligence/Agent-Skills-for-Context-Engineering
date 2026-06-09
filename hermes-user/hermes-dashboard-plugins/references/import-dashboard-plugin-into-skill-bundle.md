# Importing a dashboard plugin into a Pathway skill bundle

Use this when the user says imported skills are being collected in a repo/bundle and asks to import a Hermes dashboard plugin there too.

## Pattern

Source plugin layout usually lives under:

```text
~/.hermes/plugins/<plugin-name>/
├── agents.json or plugin-owned config
└── dashboard/
    ├── manifest.json
    ├── plugin_api.py
    └── dist/
        ├── index.js
        └── style.css
```

Import it into the bundle under a class-level plugin category, for example:

```text
<bundle-root>/plugins/<plugin-name>/
```

Do not copy `__pycache__/` or `*.pyc`.

## Wiring pass

When the plugin has fleet/service config such as `agents.json`, actively fill every endpoint that can be discovered from loaded skills, repo docs, and live local listeners:

- Local Hermes dashboard: usually `http://127.0.0.1:9119`.
- Remote Hermes dashboards behind SSH tunnels: record both the local URL and the tunnel command/remote target.
- Business services without dashboards: use `service_url` plus `health_url` so the card can still open/probe the service.
- If a provider tool requires explicit workspace selection (for example Render MCP), do not select it silently. Record service names/IDs already found and leave URL fields unconfigured.

If the frontend assumes only `dashboard_url`, patch it to use `dashboard_url || service_url` and label the action as `Open dashboard` vs `Open service`.

## Manifest bookkeeping

If the bundle has a manifest, add an item like:

```json
{
  "kind": "dashboard-plugin",
  "source": "~/.hermes/plugins/<plugin-name>",
  "category": "plugins",
  "name": "<plugin-name>",
  "dest": "skills/plugins/<plugin-name>",
  "sha256": "<tree hash>"
}
```

Recompute total counts and by-kind/by-category counts; do not leave stale counts. Add a `SOURCE.md` beside the imported plugin with provenance and any discovered endpoint wiring.

## Live sync and verification

If the user asked to “hook it up” here, update the live plugin as well as the imported copy when appropriate:

```text
~/.hermes/plugins/<plugin-name>
```

Verification checklist:

```bash
python3 -m json.tool plugins/<plugin-name>/agents.json >/tmp/plugin-agents.json
python3 -m json.tool plugins/<plugin-name>/dashboard/manifest.json >/tmp/plugin-manifest.json
python3 -m py_compile plugins/<plugin-name>/dashboard/plugin_api.py
node --check plugins/<plugin-name>/dashboard/dist/index.js
curl -sS http://127.0.0.1:9119/api/dashboard/plugins
curl -sS -o /tmp/plugin.js -w 'js=%{http_code} bytes=%{size_download}\n' \
  http://127.0.0.1:9119/dashboard-plugins/<plugin-name>/dist/index.js
curl -sS -o /tmp/plugin.css -w 'css=%{http_code} bytes=%{size_download}\n' \
  http://127.0.0.1:9119/dashboard-plugins/<plugin-name>/dist/style.css
```

For plugin API routes behind dashboard auth, raw curl returns 401. Fetch `/`, extract `window.__HERMES_SESSION_TOKEN__`, and call the API with `X-Hermes-Session-Token` to verify a real 200. Count 2xx-4xx probe responses as reachable for auth-gated dashboards; timeouts/connection refused are offline.
