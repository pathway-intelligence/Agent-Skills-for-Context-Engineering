# Patty Hermes web Smart Mode routing env

Use this when connecting Pathway web `/patty` Smart Mode to already-deployed per-business Patty Hermes Render services.

## Shape

The web app reads a Vercel/Next env var named:

```text
PATTY_HERMES_SERVICE_URLS
```

Value is a single JSON object string:

```json
{"<business_id>":"https://<render-service>.onrender.com"}
```

Common mistakes:
- The key is singular `SERVICE`, not `PATTY_HERMES_SERVICES_URLS`.
- In Vercel UI, enter key and value separately; do not include `KEY=` and do not wrap the JSON in shell quotes.
- In a `.env` file, use `PATTY_HERMES_SERVICE_URLS='<json>'`.
- Use Pathway `business_id`, not `restaurant_id` or restaurant name.
- This env belongs on the Next.js web app in Vercel, not on Render. Render hosts the Hermes services.
- Restart/redeploy the web app after changing it; env vars are read at server startup.

## Current verified 3-active-service example from the Patty Hermes rollout

```json
{"bfec801c-740b-5898-a341-72a7c7c94d2a":"https://patty-hermes-ggiata.onrender.com","3c773c27-d937-4091-843b-4fa67318609d":"https://patty-hermes-erose-lxtn.onrender.com","8a99d080-84ff-4f8a-a92a-e997e48f277e":"https://patty-hermes-burger-joint.onrender.com"}
```

Mappings:
- Ggiata Delicatessen → `bfec801c-740b-5898-a341-72a7c7c94d2a` → `https://patty-hermes-ggiata.onrender.com`
- E+ROSE → `3c773c27-d937-4091-843b-4fa67318609d` → `https://patty-hermes-erose-lxtn.onrender.com`
- Patty's Burger Joint → `8a99d080-84ff-4f8a-a92a-e997e48f277e` → `https://patty-hermes-burger-joint.onrender.com`

A fourth Green Collective service existed in the same session but was suspended; do not include suspended services in the active routing env unless they have been resumed.

## Verification pattern

1. Use Render MCP to list Patty Hermes web services and confirm `suspended:"not_suspended"`.
2. Use the Render service URL from `serviceDetails.url`.
3. Read the branch `render.yaml` for explicit `PATTY_BUSINESS_ID` values when MCP service details do not expose env vars.
4. If a base/fromService service hides its business id, correlate profile hashes only as a last resort; prefer direct blueprint/env evidence.
5. Cross-check business ids against `restaurant_businesses` / `restaurant_locations` in the live DB when names are ambiguous.
6. Locally, ensure the worktree actually contains the routing code and `.env.local` / `.env.development.local` has the env var, then restart the matching Next dev server before testing `/patty`.
