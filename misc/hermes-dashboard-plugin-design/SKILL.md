---
name: hermes-dashboard-plugin-design
description: Use when building or restyling Hermes dashboard plugins so custom UI feels native to the existing Hermes dashboard instead of a mismatched standalone app.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [hermes, dashboard, plugins, ui, design-system, frontend]
    related_skills: [hermes-agent, macos-computer-use, hermes-agent-skill-authoring]
---

# Hermes Dashboard Plugin Design

## Overview

Use this when creating a Hermes dashboard plugin tab, sidebar panel, status board, or any custom plugin UI that should look like it belongs inside Hermes.

The key idea: do not bring your own visual universe. Hermes already has a design language. Use its CSS variables, spacing, typography, card surfaces, muted text, and restrained status treatment. A plugin should feel like a native dashboard page with one or two distinctive accents, not a neon microsite stapled onto the side.

This skill was distilled from building the Pathway Agents fleet dashboard plugin: a local Hermes dashboard tab listing agent instances, status probes, and dashboard links. The first pass worked but looked too flashy; the successful pass used Hermes-native tokens and simplified layout.

## When to Use

- User asks to build a Hermes dashboard plugin.
- User asks for a local dashboard page inside Hermes.
- User says the UI should match the Hermes dashboard vibe.
- You have a plugin with JS/CSS under `~/.hermes/plugins/<name>/dashboard/dist/` and it looks visually out of place.
- You need a compact operational board: agents, services, tools, status dots, links, metrics, health checks.

Don't use this for:
- Standalone marketing pages or public websites.
- Heavy React app development that needs a bundler, routing, state libraries, or a full design system.
- Core Hermes dashboard changes inside the Hermes repo; use this for plugin UI patterns, not for replacing host components.

## Plugin Skeleton

A lightweight dashboard plugin can be fully static on the frontend with an optional Python API backend:

```text
~/.hermes/plugins/<plugin-name>/
├── dashboard/
│   ├── manifest.json
│   ├── plugin_api.py        # optional but useful for status/data
│   └── dist/
│       ├── index.js         # browser bundle, can be plain IIFE
│       └── style.css
└── data.json                # optional editable plugin config/data
```

`manifest.json` shape:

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

Frontend registration pattern:

```js
(function () {
  "use strict";
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;

  const React = SDK.React;
  const h = React.createElement;

  function api(path, options) {
    return SDK.fetchJSON("/api/plugins/<plugin-name>" + path, options);
  }

  function Page() {
    return h("main", { className: "my-shell" }, "Hello");
  }

  window.__HERMES_PLUGINS__.register("<plugin-name>", Page);
})();
```

Backend route pattern:

```python
from __future__ import annotations
from typing import Any, Dict

from fastapi import APIRouter

router = APIRouter()

@router.get("/status")
def status() -> Dict[str, Any]:
    return {"ok": True}
```

Hermes mounts it at:

```text
/api/plugins/<plugin-name>/status
```

Important: plugin Python routes are mounted at dashboard server startup. If you add or change `plugin_api.py`, restart `hermes dashboard`.

## Native Hermes Visual Recipe

### 1. Use Hermes tokens, not hardcoded palettes

Prefer host-provided CSS variables:

```css
.my-shell {
  color: var(--midground, #ffe6cb);
  font-family: var(--theme-font-sans, system-ui, -apple-system, Segoe UI, sans-serif);
}

.my-card {
  border: 1px solid var(--color-border, rgba(255, 230, 203, .15));
  border-radius: var(--theme-radius, .5rem);
  background: var(--color-card, color-mix(in srgb, var(--midground-base, #ffe6cb) 4%, var(--background-base, #041c1c)));
  box-shadow: inset 0 1px 0 color-mix(in srgb, var(--midground-base, #ffe6cb) 8%, transparent);
}
```

Useful tokens:

```css
--background-base
--midground
--midground-base
--color-card
--color-border
--color-foreground
--color-muted-foreground
--color-success
--color-warning
--color-destructive
--theme-radius
--theme-font-sans
--theme-font-mono
--theme-font-display
--theme-spacing-mul
```

Hermes dashboard defaults are dark teal canvas + cream foreground. The plugin should inherit this and work across themes.

### 2. Avoid full-page backgrounds unless necessary

Bad plugin smell:

```css
background: radial-gradient(...), linear-gradient(...);
border-radius: 28px;
box-shadow: 0 24px 70px rgba(...);
```

That screams standalone app. Inside Hermes, the backdrop already exists.

Better:

```css
.my-shell {
  min-height: 100%;
  padding: calc(1.5rem * var(--theme-spacing-mul, 1));
}
```

Let the host provide the page mood.

### 3. Cards should be quiet

Use thin borders, subtle inset highlights, modest radius:

```css
.my-card {
  padding: 1rem;
  border: 1px solid var(--color-border);
  border-radius: var(--theme-radius);
  background: var(--color-card);
}
```

Avoid giant glows and heavy shadows. If you need identity, use one narrow accent line:

```css
.my-card::before {
  content: "";
  position: absolute;
  left: -1px;
  top: .85rem;
  bottom: .85rem;
  width: 2px;
  background: var(--item-accent);
  opacity: .75;
}
```

### 4. Typography should be dashboard-style

Use display font for page titles, mono for labels/metrics, sans for normal body:

```css
.kicker {
  font-family: var(--theme-font-mono);
  font-size: .72rem;
  font-weight: 700;
  letter-spacing: .16em;
  text-transform: uppercase;
  color: color-mix(in srgb, var(--midground-base) 55%, transparent);
}

h1 {
  font-family: var(--theme-font-display);
  font-size: clamp(1.9rem, 4vw, 3.25rem);
  line-height: .95;
  letter-spacing: -.04em;
}
```

Do not overdo huge hero type. Hermes pages are operational tools, not launch pages.

### 5. Buttons should feel like Hermes controls

Primary action:

```css
.btn-primary {
  color: var(--background-base);
  background: var(--midground);
  border: 1px solid var(--midground);
}
```

Secondary action:

```css
.btn {
  color: var(--color-foreground, var(--midground));
  background: color-mix(in srgb, var(--midground-base) 5%, transparent);
  border: 1px solid var(--color-border);
  border-radius: var(--theme-radius);
}

.btn:hover:not(:disabled) {
  background: color-mix(in srgb, var(--midground-base) 9%, transparent);
}
```

### 6. Status indicators: small, clear, restrained

```css
.status {
  display: inline-flex;
  align-items: center;
  gap: .42rem;
  padding: .35rem .5rem;
  border: 1px solid var(--color-border);
  border-radius: 999px;
  background: color-mix(in srgb, var(--midground-base) 3%, transparent);
  font-family: var(--theme-font-mono);
  font-size: .72rem;
}

.dot {
  width: .5rem;
  height: .5rem;
  border-radius: 999px;
}
.online .dot { background: var(--color-success); }
.degraded .dot { background: var(--color-warning); }
.offline .dot { background: var(--color-destructive); }
```

Tiny glow is fine; nightclub glow is not.

## Operational Dashboard Layout Pattern

For fleet/status boards, this layout works beautifully:

1. Header panel:
   - short kicker
   - compact title
   - one-line purpose
   - refresh button
   - small auto-refresh hint
2. Scoreboard:
   - three or four compact stat tiles
   - mono numbers
   - uppercase labels
3. Responsive card grid:
   - each card has avatar/initials
   - title/subtitle
   - status pill
   - tags
   - probe/detail row
   - primary action + muted URL/code
4. Footer:
   - short config file hint, not marketing copy

Keep copy short. Hermes operators know what they're doing. Don't narrate the obvious.

## Data / Config Pattern

For quick personal plugins, prefer plugin-local JSON over mutating global config:

```text
~/.hermes/plugins/<plugin-name>/agents.json
```

When displaying profile/agent capability metrics, label the layer precisely. A raw installed-skill count is a catalog size, not proof of runtime role behavior. If a fleet uses broad per-profile skill catalogs plus role-specific preloads, show both values instead of a single misleading “Skills” number:

```text
Runtime skills: 20 · Catalog: 90
```

Use fields like `role_skill_count` / `role_skills` for the active invocation contract, and keep `skill_count` for installed files only. Never let a dashboard imply that identical installed catalogs mean identical runtime roles.

Backend loader pattern:

```python
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


def plugin_data_file() -> Path:
    return Path(__file__).resolve().parents[1] / "agents.json"


def coerce_rows(value: Any) -> Optional[List[Dict[str, Any]]]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except Exception:
            return None
    if isinstance(value, list):
        rows = [x for x in value if isinstance(x, dict) and x.get("name")]
        return rows or None
    return None


def load_file_rows() -> Optional[List[Dict[str, Any]]]:
    path = plugin_data_file()
    if not path.exists():
        return None
    try:
        return coerce_rows(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        return None
```

Use global `~/.hermes/config.yaml` only when the setting truly belongs to Hermes runtime configuration. Global config has guardrails for good reasons; don't fight them for simple plugin data.

## Health Probe Pattern

For dashboards behind auth, HTTP 401/403 can still prove that the service is alive. Treat 2xx-4xx as reachable/online, and 5xx as degraded:

```python
import time
import urllib.error
import urllib.request


def probe_url(url: str, timeout: float = 1.6):
    if not url:
        return {"status": "unconfigured", "ok": False, "detail": "No health URL configured"}
    started = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": "Hermes-Plugin/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = int(getattr(resp, "status", 0) or 0)
            elapsed = round((time.monotonic() - started) * 1000)
            ok = 200 <= code < 500
            return {"status": "online" if ok else "degraded", "ok": ok, "code": code, "latency_ms": elapsed, "detail": f"HTTP {code}"}
    except urllib.error.HTTPError as exc:
        code = int(exc.code)
        elapsed = round((time.monotonic() - started) * 1000)
        ok = 200 <= code < 500
        return {"status": "online" if ok else "degraded", "ok": ok, "code": code, "latency_ms": elapsed, "detail": f"HTTP {code}"}
    except Exception as exc:
        elapsed = round((time.monotonic() - started) * 1000)
        return {"status": "offline", "ok": False, "latency_ms": elapsed, "detail": str(exc)[:180]}
```

This prevents an auth-gated dashboard from falsely showing offline just because raw curl gets a 401. That's alive, chef. Protected, but alive.

## Verification Workflow

After creating or restyling a plugin:

```bash
python -m py_compile ~/.hermes/plugins/<plugin>/dashboard/plugin_api.py
node --check ~/.hermes/plugins/<plugin>/dashboard/dist/index.js
curl -sS -o /tmp/plugin.js -w '%{http_code} bytes=%{size_download}\n' http://127.0.0.1:9119/dashboard-plugins/<plugin>/dist/index.js
curl -sS -o /tmp/plugin.css -w '%{http_code} bytes=%{size_download}\n' http://127.0.0.1:9119/dashboard-plugins/<plugin>/dist/style.css
curl -sS -o /tmp/plugin-page.html -w '%{http_code}\n' http://127.0.0.1:9119/<plugin-route>
```

Check plugin discovery:

```bash
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
```

If plugin API returns 401 to raw curl, fetch a dashboard session token from the HTML or verify through the browser. Do not mistake auth for failure.

Visual verification on macOS:

```bash
open -a Vivaldi http://127.0.0.1:9119/<plugin-route>
screencapture -x /tmp/plugin.png
file /tmp/plugin.png
```

Then inspect with vision. If CuaDriver capture returns 0x0, use macOS `screencapture` for eyes and `computer_use`/AppleScript only for activation/navigation.

## Common Pitfalls

1. **Making a plugin look like a standalone product page.** Big radial gradients, glass cards, huge shadows, and oversized buttons look impressive for 15 seconds and then feel wrong. Use Hermes tokens and quiet cards.

2. **Ignoring theme variables.** Hardcoded colors break when the user switches dashboard themes. Use CSS variables with fallbacks.

3. **Overusing accent colors.** Give each item one small accent: a thin left bar, avatar border, or latency text. Not all three glowing like a Christmas tree.

4. **Forgetting to restart dashboard after adding Python API.** Static JS/CSS can refresh, but plugin API routes are mounted at startup.

5. **Writing simple plugin data into global config.** Use plugin-local JSON unless the setting belongs in Hermes runtime config.

6. **Treating HTTP 401 as offline.** For auth-gated dashboards, 401/403 often means the server is alive. Use status `online` with detail `HTTP 401`.

7. **Verbose footer/config copy.** The dashboard is for operators. A short file path is enough.

8. **Not validating assets.** Always `node --check`, `py_compile`, and `curl` the served assets. Don't just assume the browser loaded them.

## Verification Checklist

- [ ] `manifest.json` has name, label, tab path, entry, css, and optional api.
- [ ] Frontend registers with `window.__HERMES_PLUGINS__.register(name, Page)`.
- [ ] API routes compile and dashboard was restarted if API changed.
- [ ] JS passes `node --check`.
- [ ] CSS asset returns HTTP 200 from `/dashboard-plugins/<name>/...`.
- [ ] Page route returns HTTP 200.
- [ ] Visual design uses Hermes CSS variables, not an unrelated palette.
- [ ] Cards are subtle: thin border, small radius, low/no shadow.
- [ ] Status indicators use `--color-success`, `--color-warning`, `--color-destructive`.
- [ ] Layout is responsive and compact.
- [ ] Screenshot confirms the plugin looks native inside the real dashboard.
