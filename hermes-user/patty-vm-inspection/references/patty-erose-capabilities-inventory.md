# Patty E+Rose capability inventory pattern

Session pattern for a business-scoped Patty Hermes VM where the dashboard/capability route was not exposed publicly.

## Target symptoms

- Public `https://hermes-patty-erose.exe.xyz/health` and `/v1/models` returned exe.dev login redirects.
- SSH to `exedev@hermes-patty-erose.exe.xyz` worked.
- `docker ps` showed the active service container:
  - image: `pathway/patty-python-erose:local`
  - name: `erose-hermes-patty-1`
  - ports: `127.0.0.1:8080->8080`, `127.0.0.1:8000->8765`

## Safe facts captured

Inside the running container, safe runtime facts included:

- `HERMES_HOME=/var/data/hermes`
- `HERMES_PROVIDER=openrouter`
- `HERMES_MODEL=qwen/qwen3.7-plus:nitro`
- `PATTY_BUSINESS_SLUG=e-rose`
- `PATTY_EXTRA_TOOL_GROUPS=prep_invoice_read`

Do not print secret env values such as API keys, database URLs, or JWT secrets.

## Query technique

Copy a temporary Python probe to the VM/container and run from `/opt/hermes` with `/opt/hermes/.venv/bin/python` so Hermes imports resolve.

Collect:

- Skills:
  - `from tools.skills_tool import _find_all_skills`
  - `from hermes_cli.skills_config import get_disabled_skills`
- Toolsets:
  - `from hermes_cli.tools_config import _get_effective_configurable_toolsets, _get_platform_tools, _toolset_has_keys, gui_toolset_label`
  - `from toolsets import resolve_toolset`
- Patty MCP/custom tools:
  - parse `/app/patty-mcp-tools` and `/app/hermes-patty` Python files with `ast`;
  - record functions with decorators containing `tool`, `mcp`, or `function_tool`;
  - include function name, file path, first docstring line, decorators.

## Report shape produced

Local files:

- `/Users/akash/Desktop/patty-erose-capabilities.html`
- `/Users/akash/Desktop/patty-erose-capabilities.json`

Counts from that run:

- 30 Hermes skills loaded
- 27 Hermes toolsets total
- 17 enabled toolsets
- 35 unique Hermes tools from enabled toolsets
- 90 Patty MCP tool candidates

Verification:

- `python3 -m json.tool /Users/akash/Desktop/patty-erose-capabilities.json`
- HTML parser feed or basic section checks for:
  - `Capabilities inventory`
  - `Hermes toolsets`
  - `Patty MCP tool candidates`
  - `Skills`
- Spot-check known Patty tools in the HTML/JSON, e.g. `create_scheduled_report`, `get_sales_snapshot`.

## Pitfalls observed

- Public HTTP probes showed 307 redirects to exe.dev auth; SSH/container inspection was the correct path.
- There was also a helper container (`hermes-...`) that was not the Patty service container; inspect the container with the Patty image and published service ports.
- `/opt/hermes` existed inside the Patty container even when `/app` was only Patty code. Use `/opt/hermes` as the Hermes source/import root.
- Temporary scripts copied into `/tmp` can have permission ownership quirks. Before retrying blindly, inspect with `ls -l` inside the container and verify Python can `open()` the file.
