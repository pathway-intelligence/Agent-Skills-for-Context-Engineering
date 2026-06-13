# Patty mobile async runs + Hermes API-server agent cache

Use this note when Patty mobile latency/background behavior comes up again.

## Durable lessons

1. Verify both IDs, not just transcript continuity.
   - `X-Hermes-Session-Id` scopes the short-term transcript and is also the API-server agent-cache key.
   - `X-Hermes-Session-Key` scopes long-term memory. Mobile should send a stable per-user+business key, e.g. `agent:main:patty-mobile:<businessId>:<userId>`.
   - If only `X-Hermes-Session-Id` is sent, transcript/cache continuity may work while memory attribution is still ambiguous.

2. API-server cached agents must be used by both sync and async entrypoints.
   - `/v1/chat/completions` can reuse cached AIAgent instances for same-session turns.
   - `/v1/runs` should call the same cached-agent acquisition path, otherwise async/background runs regress to fresh-agent-per-request.
   - Always release the active cache marker in a `finally` block after a run completes/fails/cancels.

3. Same-session concurrency must not share one live AIAgent.
   - AIAgent is mutable mid-turn.
   - If the cache key is already active, bypass the cache and create a fresh uncached agent for the overlapping request.
   - Different session IDs can run concurrently with separate cached agents.

4. Backgrounding mobile requires more than switching to `/v1/runs`.
   - Server-side run continues after `run_id` is created.
   - App-side polling pauses when React Native is suspended.
   - Add foreground refresh (`AppState` active) to remount/reload the active session transcript so completed answers appear when the user returns.
   - A polished version still needs durable pending-run tracking and push/local notifications.

5. Keep the sync path until async is production-proven.
   - Sync `/v1/chat/completions` is still the streaming/OpenAI-compatible fallback.
   - Async `/v1/runs` is better for leaving the app during long work, but polling/focus-refresh/notifications need hardening.
   - Do not remove sync until all target VMs support `/v1/runs`, pending runs are tracked durably, and foreground/notification UX is verified.

## Validation pattern from the session

- Hermes targeted validation:
  - `uv run python -m py_compile gateway/platforms/api_server.py`
  - `uv run --with pytest --with pytest-asyncio --with aiohttp --with aiosqlite --with pytest-aiohttp pytest tests/gateway/test_api_server.py -q -o 'addopts='`
- Mobile validation:
  - `npm run typecheck -- --pretty false` from `mobile-app`
- Pathway web changed-file lint:
  - `npx eslint src/app/api/patty/mobile/chat/route.js src/app/api/patty/mobile/chat/runs/[runId]/route.js` from `my-app`
- Full `my-app` lint may fail from unrelated repo-wide legacy warnings; use targeted lint for changed API files and report the blocker clearly.

## Push / staging pitfall

The Pathway mobile worktree often has unrelated dirty/untracked feature files. Stage only relevant files/hunks for Patty mobile async/routing changes. Do not `git add .`.

Hermes core changes may live in `~/.hermes/hermes-agent` and may not be pushable to upstream `NousResearch/hermes-agent` with the user’s current GitHub account. If push fails for permissions, leave a local branch/commit and report exact branch + SHA.
