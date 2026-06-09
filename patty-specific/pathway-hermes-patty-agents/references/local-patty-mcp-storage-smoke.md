# Local Patty MCP Storage Smoke

Use this when a PR changes Patty MCP tools that read/write Supabase Storage, especially business report archive tools. If the code path is pure MCP/tool logic and not Render-wrapper behavior, test locally against real Supabase before deploying.

## When to use

- New or changed `sdk_agent/mcp_tools/*` storage tools.
- Business-scoped upload/fetch behavior needs verification.
- The user asks "can't we just run it locally?" or a deploy feels heavy for a small tool change.

## Pattern

1. Source the env the user selected. Do not print secrets.

```bash
set -a
source .env.prod   # or the selected env symlink
set +a
```

2. Confirm required values are present or set safe non-secret defaults:

```bash
export PATTY_WORKSPACE_BUCKET=${PATTY_WORKSPACE_BUCKET:-patty-workspaces}
export PATTY_BUSINESS_ID=${PATTY_BUSINESS_ID:-<known-test-business-id>}
```

For this repo, `report_tools._get_supabase()` accepts `SUPABASE_SERVICE_ROLE_KEY` or falls back to `SUPABASE_KEY`. Do not paste keys into chat.

3. If the global Python environment lacks repo dependencies, create a throwaway local venv and install the minimum storage deps. This is a setup fix, not a durable limitation.

```bash
python3 -m venv .venv-pr-smoke
. .venv-pr-smoke/bin/activate
python -m pip install -q 'supabase==2.18.1' 'storage3==0.12.1'
```

4. Load only the target tool module if importing the package pulls unrelated dependencies. Stub the `claude_agent_sdk.tool` decorator shape if needed so the tool handlers can be called directly. Then set `ConversationStateManager` via `set_request_state()` with the test business id.

5. Smoke the behavior:

- Upload a small text report.
- Fetch it with `return_mode=text` and assert the exact content comes back.
- Fetch it with `return_mode=link` and verify a signed URL is returned, but do not dump the full signed URL into logs.
- Upload a tiny PDF/binary via base64 input if binary behavior changed.
- Fetch binary with `return_mode=auto` and verify it returns a link without inline bytes.
- Verify rejected modes or path traversal cases if those were changed.
- Remove every uploaded test object from Supabase Storage after the smoke.

## Minimal local handler skeleton

```python
import asyncio, importlib.util, os, sys, types
from pathlib import Path

claude_agent_sdk = types.ModuleType('claude_agent_sdk')
def tool(name, description, input_schema):
    def decorator(handler):
        return types.SimpleNamespace(name=name, description=description, input_schema=input_schema, handler=handler)
    return decorator
claude_agent_sdk.tool = tool
sys.modules['claude_agent_sdk'] = claude_agent_sdk

sys.path.insert(0, str(Path('menu-manager-sdk').resolve()))
from sdk_agent.state import ConversationStateManager
from sdk_agent.request_context import set_request_state

spec = importlib.util.spec_from_file_location(
    'report_tools_local_smoke',
    Path('menu-manager-sdk/sdk_agent/mcp_tools/report_tools.py').resolve(),
)
report_tools = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report_tools)

set_request_state(ConversationStateManager(
    phone_number='+100****0000',
    auth_user_id='local-smoke',
    business_id=os.environ['PATTY_BUSINESS_ID'],
    restaurants=[],
))

tools = {t.name: t for t in report_tools.create_report_tools()}
```

## Reporting

Report the business id/name used, bucket, relative path/storage path, mode results, and cleanup confirmation. Mask signed URLs as `Signed URL: SET` unless the user specifically needs the URL.
