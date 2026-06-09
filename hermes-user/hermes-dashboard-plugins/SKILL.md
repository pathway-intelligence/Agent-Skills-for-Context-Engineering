---
name: hermes-dashboard-plugins
description: Build, install, and verify Hermes dashboard plugins (manifest + static JS/CSS + optional FastAPI plugin_api.py), especially lightweight local plugin UIs such as fleet/status boards. Use when a user asks to add a Hermes dashboard tab/sidebar/card, expose plugin-backed data under /api/plugins/<name>, or build a dashboard plugin without forking Hermes.
---

# Hermes Dashboard Plugins

Use this when extending the Hermes web dashboard with a plugin rather than changing core Hermes. The usual shape is a user plugin under `~/.hermes/plugins/<plugin-name>/dashboard/` with a `manifest.json`, browser assets in `dist/`, and optionally `plugin_api.py` exposing a FastAPI `router`.

## Default approach

1. Load the authoritative Hermes docs / `hermes-agent` skill for current details. This skill is the practical checklist; upstream Hermes remains source of truth.
2. Prefer a plugin over a fork when the ask is a new dashboard page/tab/sidebar, status board, or light UI over existing data.
3. Put trusted user plugins in `~/.hermes/plugins/<name>/dashboard/` so backend `plugin_api.py` routes are imported. Project plugins may not auto-import Python backend routes.
4. Minimal files:
   - `dashboard/manifest.json`
   - `dashboard/dist/index.js`
   - `dashboard/dist/style.css`
   - optional `dashboard/plugin_api.py`
5. Frontend registration pattern:
   - Read `window.__HERMES_PLUGIN_SDK__` and `window.__HERMES_PLUGINS__`.
   - Use `SDK.React` and `SDK.fetchJSON`.
   - Register with `window.__HERMES_PLUGINS__.register("plugin-name", Component)`.
6. Backend route pattern:
   - `router = APIRouter()` in `plugin_api.py`.
   - Routes mount at `/api/plugins/<plugin-name>/...`.
7. Restart the Hermes dashboard process after adding or changing `plugin_api.py`; plugin Python routes are mounted at startup. Static JS/CSS can often reload without restart, but route discovery/API import needs restart or rescan plus restart depending on what changed.
8. Verify with real outputs before final response:
   - plugin manifest appears in `/api/dashboard/plugins`
   - static assets return HTTP 200 under `/dashboard-plugins/<name>/dist/...`
   - API route works with a browser/session token, not unauthenticated raw curl if dashboard auth is active
   - JS syntax (`node --check`) and Python compile (`python -m py_compile`) pass

## Auth and probing pitfalls

- Use `SDK.fetchJSON(...)` in plugin JS. Do not hand-roll auth headers in the browser; `fetchJSON` handles loopback session-token and gated OAuth/cookie modes.
- Raw curl to `/api/plugins/<name>/...` may return 401. That is not necessarily a plugin failure; it often means the dashboard auth gate is working. Fetch the SPA once, extract the injected session token, or verify through the browser/SKD path.
- A dashboard or health endpoint returning HTTP 401/403 can still prove the service is alive. For status boards, treat `2xx-4xx` as service reachable and `5xx/timeout/connection refused` as degraded/offline unless the user needs semantic health.
- Do not write `~/.hermes/config.yaml` directly. Security-sensitive config writes can be guarded. Use `hermes config set` for simple scalar settings, or keep plugin-owned editable data in the plugin directory (for example `~/.hermes/plugins/<name>/agents.json`) when the CLI cannot represent nested lists cleanly.

## Visual/UI guidance for this user

When the user says “easy but visually finely as possible,” do not overbuild. Ship a polished static bundle:

- One focused page, no iframe soup unless explicitly requested.
- Cards, status dots, clear action buttons, compact text.
- New-tab links for remote dashboards in v1; embedding can come later.
- Auto-refresh status on a modest interval (e.g. 15s) if the page is a status board.
- Match the host dashboard before inventing a new visual language. Hermes dashboard plugins should usually inherit host tokens (`--midground`, `--background-base`, `--color-card`, `--color-border`, `--theme-radius`, `--theme-font-*`) instead of hardcoded neon gradients/glassmorphism. If the user asks for it to “match the vibe,” strip custom spectacle first: thin borders, muted card backgrounds, compact typography, native button styling, subtle accent bars/dots.
- Keep final response short: files changed, URL, verified outputs, known blanks to fill.

## Reference notes

- `references/pathway-fleet-dashboard-plugin.md` captures the Pathway fleet board pattern: `agents.json` config, 401-as-reachable health probes, local Patrick SSH tunnel, and verification commands.
- `references/import-dashboard-plugin-into-skill-bundle.md` captures the import workflow for copying an existing dashboard plugin into a repo/skill bundle, wiring known endpoints, updating bundle manifests, syncing the live plugin, and verifying authenticated plugin API routes with the injected dashboard session token.
- `references/hermes-native-visual-tokens.md` captures the native dashboard token/style recipe for making plugin UIs visually match Hermes instead of feeling like a separate app.