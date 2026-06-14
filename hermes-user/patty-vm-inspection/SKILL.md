---
name: patty-vm-inspection
description: Inspect deployed Patty/Hermes business VMs directly when dashboards or APIs are not publicly exposed; inventory skills, toolsets, MCP tools, health, and runtime wiring without changing exposure.
version: 1.0.0
author: Hermes
license: proprietary
---

# Patty VM Inspection

## When to use

Use this when the user asks to inspect a deployed Patty business VM or asks what an agent has available, especially when:

- The Patty dashboard is not exposed or is auth-gated.
- The user wants a skills/tools/capabilities inventory.
- The target is a business-scoped VM on exe.dev such as Patty E+Rose.
- You need to verify the running container, Hermes profile, model/provider, enabled toolsets, or deployed Patty MCP tools.

Do not use this to mutate production data or expose a service publicly. This skill is for read-only inspection and local reporting.

## Core rule

If the user asks to see what is on a Patty VM and it is not exposed, do not change public exposure just to inspect it. Go straight to the VM/container, query read-only runtime state, and generate a local artifact such as HTML plus raw JSON.

## Standard workflow

1. SSH into the VM using the configured exe.dev SSH key.
2. Identify running containers:
   - `docker ps --format 'table {{.ID}}\t{{.Image}}\t{{.Names}}\t{{.Ports}}'`
3. Find the Patty/Hermes container and inspect safe runtime facts only:
   - container name/image/ports;
   - `HERMES_HOME`, `HERMES_PROVIDER`, `HERMES_MODEL`, `PATTY_BUSINESS_SLUG`, `PATTY_EXTRA_TOOL_GROUPS`;
   - env variable names are safe, but do not print secret values.
4. Run read-only Python inside the container from the Hermes source directory, usually `/opt/hermes`, using the container venv when present:
   - `/opt/hermes/.venv/bin/python`
5. Collect:
   - Hermes skills via `tools.skills_tool._find_all_skills()` and `hermes_cli.skills_config.get_disabled_skills()`;
   - Hermes toolsets via `hermes_cli.tools_config._get_effective_configurable_toolsets()`, `_get_platform_tools()`, `_toolset_has_keys()`, `gui_toolset_label()`, and `toolsets.resolve_toolset()`;
   - deployed Patty MCP/custom tools by parsing code under `/app/patty-mcp-tools` and `/app/hermes-patty` for tool/MCP decorators.
6. Write results locally:
   - concise HTML report for the user;
   - raw JSON next to it for auditability.
7. Verify:
   - JSON parses with `python -m json.tool`;
   - HTML parses or at least contains expected sections;
   - spot-check known tools if relevant, e.g. `get_sales_snapshot`, `create_scheduled_report`.

## Safety and secrecy

- Never print API keys, database URLs, JWT secrets, bearer tokens, or raw `.env` values.
- Prefer env variable names and explicitly safe values only.
- Do not expose or open ports unless the user explicitly asks for exposure.
- Do not run writes inside the production container except temporary read-only probe scripts copied to `/tmp`.
- Keep generated reports on the local machine unless the user asks to upload or share them.

## HTML report shape

For capability inventories, the user prefers a local artifact over a giant chat dump.

Include:

- hero/title with target VM and business slug;
- stats for skills, toolsets, enabled toolsets, unique tools, and Patty MCP candidates;
- Hermes toolset cards with enabled/off and configured/no-key status;
- Patty MCP/custom tool table with name, file, docstring summary, decorator;
- Hermes skills table with name, description, category, path;
- raw JSON file path and generation timestamp.

## Pitfalls

- Public `https://<vm>/health` or `/v1/models` may redirect to exe.dev auth; that does not mean the VM is unreachable.
- The running service container may differ from the helper/sandbox container. Use `docker ps` and inspect the container with the Patty image and published ports.
- The app source may be under `/opt/hermes` while Patty tool code lives under `/app/patty-mcp-tools` or `/app/hermes-patty`.
- Running Python from the wrong directory can fail imports. Use `cd /opt/hermes` before importing Hermes internals.
- If copying a probe script into `/tmp` hits permissions weirdness, verify readability from inside the container and run it with Python directly rather than trying to chmod.

## References

- `references/patty-erose-capabilities-inventory.md` — concrete E+Rose capability report pattern from an unexposed dashboard session.
