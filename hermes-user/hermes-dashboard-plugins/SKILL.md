---
name: hermes-dashboard-plugins
description: Build, update, and validate Hermes dashboard plugins, including Pathway fleet-style plugins with plugin APIs, static bundles, and dashboard tabs.
version: 1.0.0
author: Hermes
license: proprietary
platforms: [macos, linux]
metadata:
  hermes:
    tags: [hermes, dashboard, plugins, pathway, validation]
---

# Hermes Dashboard Plugins

## When to use

Use this skill when creating, modifying, debugging, or importing Hermes dashboard plugins: plugin manifests, `dashboard/plugin_api.py`, static `dist/index.js`/`dist/style.css`, dashboard tabs, plugin-owned JSON config, or Pathway agent fleet dashboards.

## Core pattern

1. Locate the live plugin under `~/.hermes/plugins/<plugin-name>/` and any repo/bundle copy separately. Do not assume updating one updates the other.
2. Preserve the standard dashboard plugin shape:
   - `dashboard/manifest.json`
   - `dashboard/plugin_api.py` when backend routes are needed
   - `dashboard/dist/index.js`
   - `dashboard/dist/style.css`
   - plugin-owned config files such as `agents.json`
3. Use the host SDK in plain JS plugins:
   - `const SDK = window.__HERMES_PLUGIN_SDK__`
   - `const React = SDK.React`
   - `SDK.fetchJSON("/api/plugins/<plugin-name>/<route>")`
   - `window.__HERMES_PLUGINS__.register("<plugin-name>", Page)`
4. Backend plugins should expose `router = APIRouter()`. Hermes mounts routes at `/api/plugins/<plugin-name>/...`.
5. Restart the dashboard after changing `plugin_api.py`; routes are imported at dashboard server startup. Static JS/CSS changes can usually be picked up by reload, but API route changes cannot.

## Validation checklist

Run real checks before handoff:

1. Python backend syntax:
   `python -m py_compile ~/.hermes/plugins/<plugin-name>/dashboard/plugin_api.py`
2. JS bundle syntax:
   `node --check ~/.hermes/plugins/<plugin-name>/dashboard/dist/index.js`
3. JSON config syntax:
   `python -m json.tool ~/.hermes/plugins/<plugin-name>/<config>.json >/tmp/<plugin-name>-json-check.json`
4. Static asset serving:
   `curl -sS -o /tmp/plugin-index -w '%{http_code}' http://127.0.0.1:9119/dashboard-plugins/<plugin-name>/dist/index.js`
   `curl -sS -o /tmp/plugin-css -w '%{http_code}' http://127.0.0.1:9119/dashboard-plugins/<plugin-name>/dist/style.css`
5. API route behavior:
   - unauthenticated curl may return 401 on protected dashboard APIs; this is not a plugin failure by itself.
   - verify backend logic by direct Python import or authenticated browser/session-token fetch when auth blocks raw curl.
6. If you restarted a dashboard to load plugin API changes, verify the target port is listening and assets still return 200.

## Capabilities tabs for agent-fleet plugins

When adding a tab that shows what another Hermes agent has:

1. Add a plugin API route such as `/agents/{agent_id}/capabilities`.
2. Return normalized `skills.items` and `toolsets.items`, with counts and explicit `error` fields when data is blocked.
3. For the same local dashboard, prefer in-process introspection over HTTP self-curl because protected endpoints can return 401:
   - skills: `tools.skills_tool._find_all_skills()`, `hermes_cli.skills_config.get_disabled_skills()`
   - toolsets: `hermes_cli.tools_config._get_effective_configurable_toolsets()`, `_get_platform_tools()`, `_toolset_has_keys()`, `toolsets.resolve_toolset()`
4. For remote/tunneled dashboards, proxy `/api/skills` and `/api/tools/toolsets`; forward `X-Hermes-Session-Token`, `Authorization`, and `Cookie` headers when present.
5. In the UI, show auth/proxy errors plainly. Do not invent empty success states when a remote agent blocks access.

## Pitfalls

- Do not count HTTP 401 from the dashboard API as proof the plugin route is broken; protected APIs are expected to reject unauthenticated curl.
- Do not rely on browser visual validation alone for plugin API changes. Syntax and direct backend checks catch raw Python/JS mistakes faster.
- Do not leave stale dashboard servers running after route edits; restart the active listener so the new `plugin_api.py` is loaded.
- Do not bake session-specific agent URLs into generic code. Keep editable fleet data in plugin-owned JSON config.

## References

- `references/pathway-fleet-capabilities-tab.md` — session-specific notes for adding a skills/tools capabilities tab to the Pathway agent fleet plugin.
