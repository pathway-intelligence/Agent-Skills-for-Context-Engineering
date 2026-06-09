# ContextVar Workspace Pattern (Pathway Patty case study)

Concrete instance of the "process-global state leaks across concurrent tenants"
problem and its fix. Source: pathway-agents docs/workspace-isolation-issue.md
(menu-manager-agent, the Patty/Paddy agent).

## The bug

`agent.py` set a PROCESS-GLOBAL env var to tell MCP tools where to write:

```python
os.environ["MENU_MANAGER_WORKSPACE_DIR"] = str(self.workspace_dir)
```

Every concurrent agent instance on the same FastAPI process overwrites it. Last
writer wins. All tools — regardless of which request invoked them — read the one
global pointer.

Three tools resolved their write path off the global and so wrote one business's
financial data into another's workspace dir:
- get_location_daily (labor spend/hours/headcount)
- get_sales_timeseries (revenue per restaurant/day)
- get_daily_history (weather tied to a location's lat/lon)

```python
workspace_dir = os.getenv("MENU_MANAGER_WORKSPACE_DIR")  # GLOBAL — leak
out_path = Path(workspace_dir) / output_file
```

Race timeline:
```
T0 Req A (Biz A) sets os.environ = ".../biz-a__user-a__prod"
T1 Req B (Biz B) sets os.environ = ".../biz-b__user-b__prod"   <- overwrites
T2 Req A's labor tool reads os.environ -> gets Biz B's path
   -> Business A's labor costs written into Business B's workspace
```

Why it hadn't blown up: concurrent cross-business requests were rare at low
scale; the scheduled-reports cron ran sequentially with a sleep. It is a
when-not-if as usage grows.

## The fix (already half-present in the codebase)

The repo ALREADY had the right primitive in request_context.py:

```python
from contextvars import ContextVar
_current_state: ContextVar[Optional["ConversationStateManager"]] = ContextVar(
    "current_state", default=None)
```

`ContextVar` is async-safe and per-task — exactly what's needed. Steps:

1. Add a ContextVar for workspace dir in request_context.py.
2. Set it per-request in agent.py (from the SERVER-DERIVED tenant id) instead of
   os.environ.
3. Update all three tools to read the ContextVar instead of os.getenv.
4. Clear it in agent.stop() / on request teardown.

## Generalizable rule

Any state that varies per request but is stored process-globally
(`os.environ`, module-level variables, singletons) is a cross-tenant leak in a
concurrent async service. Move it to a `ContextVar` set at request entry. Audit
for: `os.environ[...] =` writes inside request handlers, module globals mutated
per request, and singletons holding request-scoped data.

## Secondary issue worth flagging

No workspace cleanup/TTL: `agent.stop()` preserved the dir and never cleared the
env var; files accumulate indefinitely. Add teardown + a GC/TTL when touching this.
