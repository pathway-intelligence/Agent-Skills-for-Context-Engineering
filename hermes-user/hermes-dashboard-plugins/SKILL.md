---
name: hermes-dashboard-plugins
description: "Use when building, debugging, deploying, or verifying Hermes dashboard plugins: plugin manifests, dashboard dist assets, optional FastAPI plugin APIs, local smoke tests, and production dashboard verification."
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [hermes, dashboard, plugins, fastapi, verification, deploy]
---

# Hermes Dashboard Plugins

Archived after consolidation into `hermes-dashboard-plugin-operations`. The operational umbrella now contains the class-level instructions and this package's reference file has been copied to `hermes-dashboard-plugin-operations/references/patrick-inspector-dashboard-plugin.md`.

## Original coverage

Use this skill when adding or troubleshooting a Hermes dashboard tab/plugin. Dashboard plugins are not just static files — plugin loader discovery, dashboard asset discovery, and optional backend API mounting all have separate failure modes.

## Required Plugin Shape

A dashboard plugin directory should include:

```text
<plugin-name>/
├── plugin.yaml
├── __init__.py
└── dashboard/
    ├── manifest.json
    ├── dist/
    │   ├── index.js
    │   └── style.css        # optional
    └── plugin_api.py        # optional backend API
```

`plugin.yaml` must define the plugin name/version and be enabled in `config.yaml` under `plugins.enabled`.

`__init__.py` must exist and expose `register(...)`, even for dashboard-only plugins. A no-op is fine:

```python
from __future__ import annotations


def register(*_args, **_kwargs) -> None:
    return None
```

## Dashboard Manifest

`dashboard/manifest.json` usually includes:

```json
{
  "name": "plugin-name",
  "label": "Human Label",
  "description": "What this tab shows",
  "icon": "Shield",
  "version": "0.1.0",
  "tab": { "path": "/plugin-path", "position": "after:kanban" },
  "entry": "dist/index.js",
  "css": "dist/style.css",
  "api": "plugin_api.py"
}
```

`api` is only needed when the plugin ships backend routes. The file must expose a FastAPI `router`.

## Frontend Pattern

Use the host dashboard SDK rather than bundling React or hand-rolling auth:

```javascript
(function () {
  "use strict";
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;
  const React = SDK.React;
  function api(path, options) {
    return SDK.fetchJSON("/api/plugins/plugin-name" + path, options);
  }
  function PluginPage() { return React.createElement("div", null, "Hello"); }
  window.__HERMES_PLUGINS__.register("plugin-name", PluginPage);
})();
```

## Backend API Pattern

Keep backend APIs read-only unless the user explicitly asked for mutation. Sanitize secrets before returning config/env-derived data.

```python
from fastapi import APIRouter
router = APIRouter()

@router.get("/snapshot")
async def snapshot():
    return {"ok": True}
```

## Local Verification

Run syntax checks before claiming the plugin works:

```bash
node --check plugins/<plugin>/dashboard/dist/index.js
python -m py_compile plugins/<plugin>/dashboard/plugin_api.py
```

Smoke-test with a temporary `HERMES_HOME` and verify manifest/tab/API routes. `/api/plugins/<plugin>/...` is token-gated; extract the SPA token from the served HTML and send it as `X-Hermes-Session-Token` rather than treating a plain 401 as failure.

## Production Verification

After deploy/restart, verify from the host running the dashboard:

```bash
curl -fsS http://127.0.0.1:<dashboard-port>/api/status
curl -fsS http://127.0.0.1:<dashboard-port>/dashboard-plugins/<plugin>/manifest.json
curl -fsS http://127.0.0.1:<dashboard-port>/<tab-path> | head
```

## Common Pitfalls

1. Missing `__init__.py` or missing `register()`.
2. Asset success does not prove API success.
3. Plain curl to plugin API returns 401 unless a dashboard session token is supplied.
4. Project-source plugins may be restricted for backend Python imports; put trusted runtime plugins under the configured Hermes plugins directory or bundled service plugin directory.
5. Do not leak plugin API Python source as a static asset.
6. For wrappers that regenerate `HERMES_HOME`, enable the plugin in generated config and bootstrap the directory at startup.

## Reference

- `references/patrick-inspector-dashboard-plugin.md` — original concrete session pattern and pitfalls.
