---
name: pathway-dashboard-plugin-operations
description: Use when operating, debugging, or extending Pathway Hermes dashboard plugins, especially Pathway Fleet, Patrick Inspector, dashboard plugin registration, local-vs-VM dashboard routing, and Open Dashboard links.
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [pathway, hermes, dashboard, plugins, fleet, patrick, operations]
    related_skills: [pathway-kanban-operations, pathway-agent-runtime-prompts, exe-dev-vm-deploys]
---

# Pathway Dashboard Plugin Operations

## Overview

Use this skill when working on Pathway Hermes dashboard plugins: Fleet, Patrick Inspector, Product Roadmap, Linear Tickets, or other plugin-backed tabs under Hermes Dashboard.

The core lesson: Hermes dashboards are scoped by `HERMES_HOME`. Local Hermes, Patrick VM, Patricia VM, and profile-specific homes are separate kitchens. Plugin registration, routes, and visible tabs do not automatically merge across them.

## When to Use

Use for:

- “I can’t see plugin X on my dashboard.”
- “Open dashboard” links in Pathway Fleet.
- Adding or fixing a Hermes dashboard plugin tab.
- Debugging plugin API 401s, missing tabs, or static assets that load while backend routes do not.
- Distinguishing local dashboard `localhost:9119` from SSH tunnel dashboards such as `localhost:9919` or VM-local dashboards.
- Updating Fleet agent cards such as Patrick, Patricia, Patty, or business agents.

## Dashboard Scoping Model

Hermes dashboard plugin discovery is per `HERMES_HOME`:

- Local Hermes dashboard usually runs at `http://localhost:9119` with `HERMES_HOME=~/.hermes`.
- Patrick VM dashboard runs inside the VM with `HERMES_HOME=/var/data/hermes` and is commonly reached through an SSH tunnel or exe.dev public URL.
- A tunnel such as `localhost:9919 -> VM 127.0.0.1:9119` shows the VM plugin set, not the local plugin set.

Do not tell the user a plugin is missing until you have checked the dashboard plugin API for the specific dashboard they are looking at.

## Dashboard Plugin Anatomy

A Hermes dashboard plugin needs more than static files:

- `plugin.yaml`
- `__init__.py`
- a `register(...)` function, even if it is dashboard-only and returns `None`
- `dashboard/manifest.json`
- `dashboard/dist/index.js`
- optional `dashboard/dist/style.css`
- optional `dashboard/plugin_api.py` exposing a FastAPI `router`

If `__init__.py` or `register()` is missing, static assets may appear present but backend routes can fail or fall through. Check dashboard logs for “Failed to load plugin” or “has no register() function”.

## Verification Commands

For local dashboard:

```bash
curl -fsS http://127.0.0.1:9119/api/status
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
```

For plugin backend routes requiring dashboard auth, first extract the SPA session token from `/`, then call with `X-Hermes-Session-Token`.

For Patrick VM through SSH tunnel:

```bash
ssh -f -N -L 127.0.0.1:9919:127.0.0.1:9119 -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o ExitOnForwardFailure=yes exedev@hermes-patrick.exe.xyz
curl -fsS http://127.0.0.1:9919/api/dashboard/plugins
```

Use the correct URL for the user’s intent:

- Local Fleet dashboard: `http://localhost:9119/pathway-agents`
- Patrick public dashboard button target: `https://hermes-patrick.exe.xyz/dashboard`
- Patrick VM tunnel inspector/debug view: `http://localhost:9919/patrick` when a tunnel is open

## Pathway Fleet Agent Cards

Pathway Fleet uses a plugin data file and a backend fallback:

- `~/.hermes/plugins/pathway-agents/agents.json`
- `~/.hermes/plugins/pathway-agents/dashboard/plugin_api.py`

When changing an agent card’s URL, update both the JSON and the backend `DEFAULT_AGENTS` fallback, then verify the live `/api/plugins/pathway-agents/agents` response.

For mirrored skill/plugin bundles, also update the mirrored copy if present so future syncs do not revert the change.

Patrick’s Fleet “Open dashboard” should point to:

```text
https://hermes-patrick.exe.xyz/dashboard
```

Keep Patrick health/probe URLs separate from the dashboard link. It is acceptable for the health check to use a localhost tunnel while the Open Dashboard button uses the public exe.dev URL.

## Common Pitfalls

1. Wrong dashboard: the user may be on a tunnel dashboard while expecting local Fleet plugins. Check the port and `api/status.hermes_home` first.
2. Static asset fallacy: `/dashboard-plugins/<name>/manifest.json` loading does not prove backend API routes mounted.
3. Missing plugin entrypoint: dashboard-only plugins still need `__init__.py` and `register()`.
4. Duplicate plugin directories: local `~/.hermes/plugins/pathway-agents` and mirrored `pathway-pathway-agents` copies can diverge. Update the active copy and the mirrored source when appropriate.
5. Button URL vs health URL: “Open dashboard” should be human-facing. Probes can use tunnels or health endpoints.
6. Public exe.dev auth wall: a public URL may show exe.dev login but still be the correct human-facing dashboard target.

## Reference

- `references/patrick-fleet-dashboard-routing.md` captures the session-specific details behind Patrick Inspector, Fleet visibility, local vs VM dashboards, and the Patrick Open Dashboard URL update.
