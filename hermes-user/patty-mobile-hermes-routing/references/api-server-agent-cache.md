# API-server AIAgent cache implementation notes

Use this reference when Patty mobile latency points at Hermes API-server creating a fresh `AIAgent` per `/v1/chat/completions` request.

## Durable pattern

Add caching inside `gateway/platforms/api_server.py`, not the mobile app. Mobile only supplies session headers; Hermes decides whether a hot agent is safe to reuse.

Recommended shape:

- Add `API_AGENT_CACHE_DEFAULT_SIZE = 64`.
- Read max size from platform extra `agent_cache_size` or env `API_SERVER_AGENT_CACHE_SIZE`.
- Store cached agents in `OrderedDict[str, tuple[Any, str]]` for LRU behavior.
- Protect cache with `threading.Lock`.
- Track active cached session keys with a `set[str]` so concurrent same-session requests do not share one stateful `AIAgent`.
- Cache key: `session_id` only when present.
- Signature should mirror constructor inputs that affect frozen prompt/tool/model/memory scope:
  - `_resolve_gateway_model()`
  - `_resolve_runtime_agent_kwargs()` fingerprint via `GatewayRunner._agent_config_signature`
  - sorted `_get_platform_tools(user_config, "api_server")`
  - ephemeral system prompt
  - `GatewayRunner._extract_cache_busting_config(user_config)`
  - `X-Hermes-Session-Key` / `gateway_session_key` included as a cache-busting key, because long-term memory providers scope on it.
- On cache hit, refresh LRU order and reset cheap per-turn state:
  - `_last_activity_ts`
  - `_last_activity_desc`
  - `_api_call_count`
  - per-request stream/tool callbacks
- On cache miss, reserve the session key while constructing outside the lock.
- On same-session overlap, bypass cache and create a fresh uncached agent rather than blocking or sharing state.
- On signature mismatch, evict stale cached agent and soft-release provider clients via `release_clients()` in a daemon thread.
- Always release the active cache-key marker in a `finally` around `run_conversation`.
- Do not leak cache internals into OpenAI-compatible response JSON unless explicitly adding an API field; prefer debug logs such as `API server agent cache hit/miss`.

## Test pattern

Add tests to `tests/gateway/test_api_server.py::TestAgentExecution`:

1. Existing `_run_agent` behavior with `_create_agent` monkeypatched should set `adapter._agent_cache_max_size = 0` or monkeypatch the signature helper. Otherwise signature computation may try to resolve real provider config before the patched `_create_agent` runs.
2. Same-session reuse test:
   - monkeypatch `_api_agent_config_signature` to return a stable value.
   - patch `_create_agent` to return one mock agent.
   - call `_run_agent` twice with the same `session_id`.
   - assert `_create_agent` called once, `run_conversation` called twice, cache key remains present, active marker released.
3. Signature-change rebuild test:
   - monkeypatch signatures to `sig-a`, then `sig-b`.
   - patch `_create_agent` side effect to two mock agents.
   - call twice with same session.
   - assert two agents created and cache now holds the second.

Validation commands used successfully:

```bash
uv run python -m py_compile gateway/platforms/api_server.py
uv run --with pytest --with pytest-asyncio --with aiohttp --with aiosqlite --with pytest-aiohttp pytest tests/gateway/test_api_server.py -q -o 'addopts='
```

## Runtime rollout

The code change does not affect an already-running gateway/API-server process until restart. If restart is blocked by approvals because it kills running agents, tell the user to run it manually when safe:

```bash
hermes gateway restart
```

Then verify debug logs show first `API server agent cache miss for session ...`, followed by `API server agent cache hit for session ...` on subsequent same-session turns.
