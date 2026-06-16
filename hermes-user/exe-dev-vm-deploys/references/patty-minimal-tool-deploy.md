# Patty minimal-tool deployment smoke pattern

Use when reducing a per-business Hermes Patty VM to a skills-first model with a single business-data read tool.

## Desired runtime shape

- Default `PATTY_TOOL_GROUPS` should be empty for the minimal model.
- The Patty MCP catalog should expose only `run_sql_query` for business-data reads.
- Read workflows should live in skills (`patty-sales-data`, `patty-purchase-data`, labor, recipe/SKU/inventory, reports), not bespoke read tools.
- Bash/Read/code_execution remain for local file/report prep, not business DB access.

## Local verification

Run unit tests and direct tool catalog inspection before deploy:

```bash
uv run --with pyyaml python -m unittest hermes-patty/tests/test_service.py

python - <<'PY'
import os, sys
from pathlib import Path
root = Path.cwd()
sys.path.insert(0, str(root / 'hermes-patty/src'))
os.environ.update({
    'PATTY_BUSINESS_ID': 'biz-1',
    'PATTY_USER_ID': 'user-1',
    'HERMES_INTERNAL_API_KEY': 'secret',
    'HERMES_PROVIDER': 'custom',
    'HERMES_MODEL': 'dummy',
})
from hermes_patty.config import service_config
from hermes_patty.patty_tools import create_patty_tools
config = service_config(require_patty_scope=False)
print(config.patty_tool_groups)
print(list(create_patty_tools(config).keys()))
PY
```

Expected:

```text
[]
['run_sql_query']
```

## VM smoke checks

After tar-stream/preloaded deploy, verify inside the VM/container:

```bash
ssh exedev@<vm>.exe.xyz 'cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev && docker compose -p <business> ps'
ssh exedev@<vm>.exe.xyz 'curl -fsS http://127.0.0.1:8080/health && curl -fsS http://127.0.0.1:8080/ready'
ssh exedev@<vm>.exe.xyz "cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev && docker compose -p <business> exec -T hermes-patty python -c 'from hermes_patty.config import service_config; from hermes_patty.patty_tools import create_patty_tools; c=service_config(require_patty_scope=False); print(c.patty_business_id); print(c.patty_tool_groups); print(list(create_patty_tools(c).keys()))'"
```

Expected:

- `/health` and `/ready` both OK with `gateway_status: ready`.
- Runtime tool list is exactly `['run_sql_query']`.

## Scoped SQL probe

Exercise the real tool, not just import it:

```python
import asyncio
from hermes_patty.config import service_config
from hermes_patty.patty_context import build_state
from hermes_patty.patty_tools import create_patty_tools
from patty_tools.request_context import set_request_state

async def main():
    c = service_config(require_patty_scope=False)
    set_request_state(build_state(c))
    tool = create_patty_tools(c)['run_sql_query']
    quote = chr(39)
    sql = 'select current_setting(' + quote + 'app.business_id' + quote + ', true) as business_id'
    result = await tool.handler({'sql': sql, 'max_rows': 5})
    print(result.get('is_error', False))
    print(result['content'][0]['text'])

asyncio.run(main())
```

Expected: `is_error` false and the deployed business id in the returned row.

## Readiness pitfall

If `/health` is OK but `/ready` reports `gateway_status: http_401`, inspect API key generation. Business env may contain `API_SERVER_KEY` but not `HERMES_INTERNAL_API_KEY`; `service_config()` must fall back to `API_SERVER_KEY` when deriving the readiness probe key. Otherwise the wrapper probes `/v1/capabilities` with a different bearer from the api_server.

## Sidecar pitfall

A deploy script using `docker compose up -d --remove-orphans hermes-patty` can remove dashboard/router sidecars while the main Patty service is healthy. Verify all expected services with `docker compose ps`; patch the deploy command to include intended sidecars before declaring the business fully healthy.
