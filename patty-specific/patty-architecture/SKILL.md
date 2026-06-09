---
name: patty-architecture
description: >
  Reference for Patty agent architecture. Use when working on agent code,
  MCP tools, request handling, state management, or understanding how Patty works.
---

# Patty Agent Architecture

Patty is an AI agent built on the Claude Agent SDK that helps restaurant owners manage their business. This document describes the architecture for any developer working on the codebase.

## Directory Structure

```
menu-manager-sdk/
├── sdk_agent/
│   ├── agent.py              # Core MenuManagerAgent class
│   ├── state.py              # ConversationStateManager dataclass
│   ├── request_context.py    # Request-scoped state via contextvars
│   ├── shared_mcp_servers.py # MCP server factory & caching
│   └── mcp_tools/            # Tool implementations (21 modules)
│       ├── __init__.py       # Tool creator exports
│       ├── sku_tools.py      # SKU management tools
│       ├── recipe_tools.py   # Recipe/dish/ingredient tools
│       ├── analytics_tools.py
│       └── ...
├── services/                 # Business logic layer
│   ├── analytics_service.py
│   ├── recipe_services.py
│   └── ...
├── api/
│   ├── main.py               # FastAPI app setup
│   └── chat_webhook.py       # POST /api/chat endpoint
└── run_cli.py                # CLI entry point for testing
```

## Core Components

### 1. MenuManagerAgent (`sdk_agent/agent.py`)

The main orchestrator. Creates a Claude SDK client with:
- Dynamic system prompt (date, business context, Patty persona)
- MCP servers for tool access
- Hooks for permission control and UI streaming
- Allowed tools whitelist

```python
agent = MenuManagerAgent(
    phone_number="+15551234567",
    auth_user_id="uuid",
    business_id="uuid",
    restaurants=[{"id": "uuid", "name": "Nashville", ...}],
    business_context="Optional narrative about the business"
)

async with agent:
    await agent.send_message("What were my sales yesterday?")
    async for msg in agent.receive_response():
        print(msg)
```

### 2. Request Context (`sdk_agent/request_context.py`)

Thread-safe per-request state using Python `contextvars`. Tools access state without recreating MCP servers.

```python
from sdk_agent.request_context import get_request_state, set_request_state, clear_request_state

# At request start
set_request_state(agent.state)

# Inside any MCP tool
state = get_request_state()
business_id = state.business_id

# At request end
clear_request_state()
```

### 3. ConversationStateManager (`sdk_agent/state.py`)

Dataclass holding all per-request state:

```python
@dataclass
class ConversationStateManager:
    # Required - user identity
    phone_number: str
    auth_user_id: str
    business_id: str
    restaurants: list[dict]  # [{id, name, address, lat, lon}, ...]

    # Browser state (transient)
    browser_session_id: Optional[str]
    browser_connect_url: Optional[str]

    # Credentials (cleared after request)
    credentials: Optional[dict]

    # UI streaming
    ui_events: list
```

### 4. MCP Servers (`sdk_agent/shared_mcp_servers.py`)

MCP servers are created once and cached globally. Tools access per-request state via `get_request_state()`.

```python
# Servers are cached by test_mode
servers = get_mcp_servers(test_mode=False)

# Returns dict of 17 servers:
# recipes, analytics, procurement, browser, credentials, inventory,
# reviews, devin, skus, forecast, events, weather, feed, labor,
# dates, charts, purchases
```

## MCP Tool Pattern

All tools follow this pattern:

```python
from mcp import tool
from sdk_agent.request_context import get_request_state

def create_example_tools(test_mode: bool = False):
    service = ExampleService(test_mode=test_mode)

    @tool(
        "tool_name",
        "Description of what this tool does",
        {
            "business_id": str,  # REQUIRED for security
            "param1": str,
            "param2": int,
        },
    )
    async def tool_name(args: dict[str, Any]) -> dict[str, Any]:
        try:
            state = get_request_state()
            business_id = args.get("business_id")

            # Validate business_id matches state
            if business_id != state.business_id:
                return {"content": [{"type": "text", "text": "Unauthorized"}], "is_error": True}

            result = service.do_something(args)

            return {"content": [{"type": "text", "text": str(result)}]}
        except Exception as e:
            return {"content": [{"type": "text", "text": f"Error: {e}"}], "is_error": True}

    return [tool_name]
```

**Key Rules:**
1. `business_id` is REQUIRED on all tools for security
2. Access request state via `get_request_state()`
3. Return `{"content": [{"type": "text", "text": "..."}]}`
4. Return `{"is_error": True}` on failures
5. Services are instantiated once (in `create_*_tools`), tools access per-request state

## Request Flow

```
HTTP POST /api/chat
    │
    ├─► JWT Verification
    │   └─► Extract business_id from claims (security boundary)
    │
    ├─► Fetch User Context
    │   └─► Supabase: user_restaurants, restaurant_locations
    │
    ├─► Create Fresh Agent (per-request)
    │   ├─► MenuManagerAgent(phone, auth_user_id, business_id, restaurants)
    │   └─► set_request_state(agent.state)
    │
    ├─► Message Exchange
    │   ├─► agent.send_message(request.message)
    │   └─► agent.receive_response() → stream responses
    │
    ├─► Log Conversation
    │   └─► Insert into chat_conversations
    │
    └─► Cleanup
        ├─► agent.stop()
        └─► clear_request_state()
```

## Hooks System

Hooks intercept tool calls for validation, context injection, and UI streaming:

| Hook | Matcher | Purpose |
|------|---------|---------|
| `UserPromptSubmit` | Always | Force date resolution before responding |
| `PreToolUse` | `execute_sql` | Scope SQL to business_id, enforce LIMIT |
| `PreToolUse` | Analytics tools | Inject date/timezone context |
| `PostToolUse` | `build_chart` | Queue UI payload for streaming |

## Allowed Tools Whitelist

Tools must be explicitly whitelisted in `agent.py`:

```python
allowed_tools=[
    # SDK sandbox
    "Bash", "Read", "Write", "Edit", "Skill",

    # Database
    "mcp__supabase__execute_sql",

    # Domain tools (prefix: mcp__{server}__{tool})
    "mcp__recipes__get_dish_id",
    "mcp__analytics__get_sales_snapshot",
    "mcp__skus__search_skus",
    "mcp__skus__create_sku",
    # ... 40+ tools total
]
```

## Adding a New Tool

1. **Create tool file** in `sdk_agent/mcp_tools/`:
   ```python
   # sdk_agent/mcp_tools/example_tools.py
   def create_example_tools(test_mode: bool = False):
       @tool("example_action", "Description", {"business_id": str, ...})
       async def example_action(args): ...
       return [example_action]
   ```

2. **Export from `__init__.py`**:
   ```python
   from .example_tools import create_example_tools
   ```

3. **Register server** in `shared_mcp_servers.py`:
   ```python
   servers["example"] = create_sdk_mcp_server(
       name="example",
       version="1.0.0",
       tools=create_example_tools(test_mode=test_mode)
   )
   ```

4. **Whitelist tools** in `agent.py`:
   ```python
   allowed_tools=[
       ...
       "mcp__example__example_action",
   ]
   ```

## Skills System

Skills are markdown files in `.claude/skills/` that guide agent behavior:

```
.claude/skills/
└── sku-management/
    └── SKILL.md
```

Skills define:
- When to activate (trigger phrases)
- Available tools
- Workflow steps
- Behavioral rules
- Confirmation formats

## Security Boundaries

1. **business_id from JWT**: Never trust business_id from request body
2. **Tool-level validation**: All tools require business_id argument
3. **SQL scoping**: Hooks enforce business_id in WHERE clauses
4. **Credential isolation**: Cleared after each request via `clear_request_state()`

## Environment Variables

**Required:**
- `SUPABASE_URL`, `SUPABASE_KEY`
- `ANTHROPIC_API_KEY`

**Optional:**
- `BROWSERBASE_API_KEY` - Remote browser
- `DEVIN_API_KEY` - Devin AI delegation
- `WEATHERBIT_API_KEY` - Weather data

## Key Files Reference

| File | Purpose |
|------|---------|
| `sdk_agent/agent.py` | Core agent orchestration |
| `sdk_agent/state.py` | Request state dataclass |
| `sdk_agent/request_context.py` | Thread-safe state access |
| `sdk_agent/shared_mcp_servers.py` | MCP server factory |
| `sdk_agent/mcp_tools/*.py` | Tool implementations |
| `services/*.py` | Business logic layer |
| `api/chat_webhook.py` | HTTP endpoint |
