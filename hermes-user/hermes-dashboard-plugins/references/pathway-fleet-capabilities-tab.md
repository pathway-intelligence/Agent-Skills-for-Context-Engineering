# Pathway fleet capabilities tab

## Context

A Pathway agent fleet dashboard plugin needed a second tab showing each agent's skills and tools, not just status cards. The live plugin was under:

`~/.hermes/plugins/pathway-agents/`

Relevant files:

- `dashboard/plugin_api.py`
- `dashboard/dist/index.js`
- `dashboard/dist/style.css`
- `agents.json`

## Useful implementation pattern

Backend:

- Add `/agents/{agent_id}/capabilities` to `plugin_api.py`.
- Find the agent from plugin-owned `agents.json` / config / defaults.
- Determine base URL from `dashboard_url` or `service_url`.
- For `127.0.0.1:9119`, do in-process introspection instead of HTTP:
  - `_find_all_skills(skip_disabled=True)`
  - `get_disabled_skills(load_config())`
  - `_get_effective_configurable_toolsets()`
  - `_get_platform_tools(config, "cli", include_default_mcp_servers=False)`
  - `_toolset_has_keys(name, config)`
  - `resolve_toolset(name)`
- For remote/tunneled agents, fetch:
  - `<base>/api/skills`
  - `<base>/api/tools/toolsets`
- Forward likely auth/session headers from the dashboard request:
  - `X-Hermes-Session-Token`
  - `Authorization`
  - `Cookie`
- Normalize skills and toolsets before returning them so frontend code can stay simple.

Frontend:

- Add tab state (`fleet` vs `capabilities`).
- Add a card action like `Skills & tools` that selects that agent and opens the capabilities tab.
- Capabilities tab should include:
  - agent selector
  - refresh button
  - counts: skills, enabled toolsets, enabled tools
  - skill list with disabled markers
  - toolset list with enabled/off badges and tool chips
  - explicit blocked/error messages when auth/proxy fetches fail

## Verification recipe

Run these before handoff:

```bash
/Users/akash/.hermes/hermes-agent/venv/bin/python -m py_compile ~/.hermes/plugins/pathway-agents/dashboard/plugin_api.py
node --check ~/.hermes/plugins/pathway-agents/dashboard/dist/index.js
python3 -m json.tool ~/.hermes/plugins/pathway-agents/agents.json >/tmp/pathway_agents_json_check.json
```

Then direct-import the plugin API to prove local introspection works without relying on dashboard auth:

```bash
/Users/akash/.hermes/hermes-agent/venv/bin/python - <<'PY'
import importlib.util
from pathlib import Path
p = Path('/Users/akash/.hermes/plugins/pathway-agents/dashboard/plugin_api.py')
spec = importlib.util.spec_from_file_location('pa_plugin_api', p)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
class Req:
    headers = {}
cap = mod.get_agent_capabilities('local-hermes', Req())
print('agents', len(mod.get_agents()['agents']))
print('local skills', cap['skills']['count'], 'error', cap['skills']['error'])
print('local toolsets', cap['toolsets']['count'], 'enabled', cap['toolsets']['enabled_count'], 'tools', cap['toolsets']['tool_count'], 'error', cap['toolsets']['error'])
PY
```

Finally restart the dashboard after `plugin_api.py` changes, then verify assets serve:

```bash
curl -sS -o /tmp/pa_index -w '%{http_code}\n' http://127.0.0.1:9119/dashboard-plugins/pathway-agents/dist/index.js
curl -sS -o /tmp/pa_css -w '%{http_code}\n' http://127.0.0.1:9119/dashboard-plugins/pathway-agents/dist/style.css
```

A raw unauthenticated call to `/api/plugins/pathway-agents/agents/local-hermes/capabilities` may return 401. That only proves dashboard auth is working; use direct import or an authenticated dashboard session to verify route logic.
