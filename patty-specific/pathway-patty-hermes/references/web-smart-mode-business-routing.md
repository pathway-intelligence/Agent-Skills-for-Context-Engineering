# Web Smart Mode business-to-Hermes routing

Use this when wiring Pathway web `/patty` Smart Mode to the same per-business Render Hermes services that already run Telegram bots.

## Ground truth from the current code shape

- Web Smart Mode route: `my-app/src/app/api/patty/chat/route.js`.
- It resolves scoped business via `getPattyScopedUserContext(userContext, { selectedBusinessId })`.
- It currently chooses one upstream endpoint from env, in priority order roughly:
  `PATTY_AGENT_SERVICE_URL` -> `AGENT_GATEWAY_URL` -> `PATTY_API_BASE` -> `PATTY_API_URL` -> default old `pathway-agents` stream.
- The Render Hermes wrapper (`patty-agent-service/src/server.mjs`) verifies the web JWT, then rejects requests unless:
  `claims.selected_business_id === config.PATTY_BUSINESS_ID`.
- Therefore a single global `PATTY_AGENT_SERVICE_URL` cannot safely serve multiple business-scoped Hermes services. It will either send the wrong tenant to the wrong service or get a correct 403.

## Recommended routing shape

Route by `business_id`, not `restaurant_id`.

The service boundary is `PATTY_BUSINESS_ID`; restaurant/location IDs are inside that business scope. If the user says “4 restaurants” but the Render services use `PATTY_BUSINESS_ID`, sharpen the language: these are business-scoped Patty Hermes services unless the deployment proves otherwise.

Preferred pilot config:

```env
PATTY_HERMES_SERVICE_URLS='{
  "business-id-1": "https://patty-hermes-one.onrender.com",
  "business-id-2": "https://patty-hermes-two.onrender.com"
}'
```

For beta, prefer this static JSON config over building Render automation immediately. It is small, reviewable, and keeps the route contract stable. Later automation should sync Render/deployment state into a fast-readable registry that preserves the same `business_id -> service URL` shape. Do not query Render MCP/API on every chat request; that makes the hot path slow and flaky.

In `/api/patty/chat`:

1. Resolve `pattyUserContext` first.
2. Read `businessId = pattyUserContext.selectedBusinessId`.
3. Parse `PATTY_HERMES_SERVICE_URLS` as a JSON object.
4. If `businessId` has a URL, post to `${url}/api/chat/stream`.
5. If no mapping exists, fall back to the current non-Hermes Smart/Fast implementation explicitly. Do not accidentally reuse a single global Hermes URL for unmapped businesses.
6. Keep `PATTY_AGENT_SERVICE_URL` only as a dev override if useful, not as the multi-business production routing primitive.

## Fallback rule

For unmapped businesses, preserve the current Claude Agents SDK / local web agent behavior. The fallback is “no Hermes pilot route for this business,” not “try whatever Hermes URL is configured.” That avoids a nasty cross-business 403/503 loop and makes rollout opt-in per business.

Important precedence rule: if `PATTY_HERMES_SERVICE_URLS` is configured at all, an unmapped business must skip `PATTY_AGENT_SERVICE_URL`. `PATTY_AGENT_SERVICE_URL` is a single Hermes override and may point at one pilot service such as E+ROSE; using it after a route-map miss sends non-pilot businesses to the wrong business-scoped Hermes instance. Route-map miss should go to `AGENT_GATEWAY_URL` / current Claude Agents SDK stream instead.

Regression test shape:

```js
it("skips the single Hermes override for unmapped businesses when a route map is configured", async () => {
  process.env.PATTY_HERMES_SERVICE_URLS = JSON.stringify({
    "mapped-business-id": "https://patty-hermes-mapped.onrender.com",
  });
  process.env.PATTY_AGENT_SERVICE_URL = "https://patty-hermes-internal-erose.onrender.com";
  process.env.AGENT_GATEWAY_URL = "https://pathway-agents.onrender.com";

  // selectedBusinessId is some unmapped business.
  // Expected upstream: https://pathway-agents.onrender.com/api/chat/stream
  // Not: https://patty-hermes-internal-erose.onrender.com/api/chat/stream
});
```

Expected local debug logs for an unmapped business after the fix:

```text
[PATTY ROUTE] Smart Mode fallback: no Hermes route for business_id = ...
[PATTY ROUTE] SMART /api/patty/chat hit; upstream = https://pathway-agents.onrender.com/api/chat/stream
```

If logs still show `patty-hermes-internal-erose` after editing env or route code, restart the same-worktree Next dev server so Turbopack reloads env and route code.

## Test cases to add

- mapped business A calls `https://service-a/api/chat/stream`.
- mapped business B calls `https://service-b/api/chat/stream`.
- unmapped business falls back to current Claude/legacy route.
- selected business outside user scope still returns 403 before routing.
- malformed `PATTY_HERMES_SERVICE_URLS` fails closed or logs clearly; do not silently route to the wrong tenant.

## ADR threshold

Usually no ADR for the initial 4-business pilot config: env mapping is easy to reverse and unsurprising. Create an ADR only if promoting this to durable DB-managed routing, because that introduces an operational ownership trade-off: deploy-time config vs runtime/admin-controlled tenant routing.
