# Gateway prompt-budget debugging for deployed Hermes coding agents

Use this when Slack/Telegram/API gateway turns fail with provider prompt-token/cost limits, especially OpenRouter HTTP 402.

## First distinction

Do not assume all Slack messages are being continued as one giant context. Check the actual request dump.

For Slack, healthy session keys for channel work should include the channel and `thread_ts`, for example:

```text
agent:main:slack:group:<channel_id>:<thread_ts>
```

If the failed request contains only one system message and one user message, the issue is not cross-thread history. It is usually system prompt, tool schema, MCP schema, or injected context bloat.

## Request dump probe

Inside the deployed container, inspect `$HERMES_HOME/sessions/request_dump_*.json` with the Hermes venv Python so dependencies match runtime:

```bash
cat > /tmp/analyze_request_dump.py <<'PY'
import json, glob, os
from pathlib import Path

pattern = os.environ.get('DUMP_PATTERN', '/var/data/hermes/sessions/request_dump_*.json')
for path in sorted(glob.glob(pattern))[-5:]:
    root = json.loads(Path(path).read_text())
    body = root.get('request', {}).get('body', {})
    messages = body.get('messages') or []
    tools = body.get('tools') or []
    print('FILE', os.path.basename(path), 'bytes', Path(path).stat().st_size)
    print('model', body.get('model'), 'messages', len(messages), 'tools', len(tools))
    for i, msg in enumerate(messages):
        content = msg.get('content') or ''
        if isinstance(content, list):
            content = json.dumps(content)
        print(f'{i:02d}', msg.get('role'), len(str(content)), str(content)[:160].replace('\n', ' '))
    print('tool_schema_chars', sum(len(json.dumps(t)) for t in tools))
    for t in tools:
        name = (t.get('function') or {}).get('name') or t.get('name')
        print(' ', name, len(json.dumps(t)))
PY
/opt/hermes/.venv/bin/python /tmp/analyze_request_dump.py
```

## Known Patrick/Slack failure shape

Observed OpenRouter 402:

```text
Prompt tokens limit exceeded: 35082 > 30905
```

Actual failed payload shape:

```text
messages: 2
system chars: ~36k
user chars: ~2.3k
tools: 70
tool schema chars: ~105k
```

Root cause was not Slack threading. The gateway platform config included broad platform bundles and MCP schemas:

- `hermes-slack` / `hermes-telegram` expanded to the full Hermes core toolset.
- Linear MCP auto-enabled because `LINEAR_API_KEY` existed, adding dozens of Linear schemas.
- Extra always-on toolsets such as memory/session_search/messaging were not needed for every Slack coding turn.

## Fix pattern

For lightweight coding-orchestrator chat paths, use explicit platform toolsets rather than broad platform bundles:

```yaml
toolsets:
  - terminal
  - file
  - web
  - skills
  - clarify
  - kanban
platform_toolsets:
  slack:
    - terminal
    - file
    - web
    - skills
    - clarify
    - kanban
  telegram:
    - terminal
    - file
    - web
    - skills
    - clarify
    - kanban
```

In wrapper-generated config, emit those narrow lists from source. Avoid:

```yaml
platform_toolsets:
  slack: [hermes-slack, ...]
  telegram: [hermes-telegram, hermes-email, ...]
```

unless the agent truly needs the entire core schema bundle.

Default large MCPs off unless explicitly requested:

```python
linear_mcp_enabled = bool_env('PATRICK_LINEAR_MCP_ENABLED', False)
```

## Verification checklist

After deploy, verify the live runtime, not just source:

```bash
grep -A20 -n 'platform_toolsets:' /var/data/hermes/config.yaml
grep -n 'hermes-slack\|hermes-telegram\|mcp-linear' /var/data/hermes/config.yaml /var/data/hermes/.env || true
HERMES_HOME=/var/data/hermes PYTHONPATH=/opt/hermes:/app/hermes-patrick/src \
  /opt/hermes/.venv/bin/python - <<'PY'
from hermes_cli.config import load_config
from hermes_cli.tools_config import _get_platform_tools
cfg = load_config()
tools = sorted(_get_platform_tools(cfg, 'slack'))
print(tools)
print('count', len(tools))
PY
curl -fsS http://127.0.0.1:<port>/health
curl -fsS http://127.0.0.1:<port>/ready
```

A good slim Patrick-style Slack path resolved to only:

```text
['clarify', 'file', 'kanban', 'skills', 'terminal', 'web']
```
