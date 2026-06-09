# Building `PATTY_HERMES_SERVICE_URLS` from Render + repo state

Use this when the user asks for the Vercel env JSON that routes `/patty` web Smart Mode to the same per-business Hermes services used by Telegram.

## Goal

Produce a JSON object:

```json
{"<business_id>":"https://patty-hermes-<business>.onrender.com"}
```

This env var belongs in the Next.js web app/Vercel environment as `PATTY_HERMES_SERVICE_URLS`, not in Render.

## Workflow

1. Select the correct Render workspace before service ops. Never guess; list workspaces and let the user choose.
2. `mcp_render_list_services(includePreviews=true)` and filter to active web services named like `patty-hermes-*` on the Patty Hermes branch. Record:
   - service `name`
   - `suspended` status
   - `serviceDetails.url`
   - `branch`
3. Read the branch Blueprint rather than guessing env:

```bash
git fetch origin <branch> --prune
git show origin/<branch>:render.yaml
```

4. For each service in `render.yaml`, pair `name` with its explicit `PATTY_BUSINESS_ID`.
5. Cross-check business names from production DB when useful:

```bash
cd /Users/akash/Desktop/pathway/pathway-web/patty-agent-service
set -a; source .env.local; set +a
/opt/homebrew/bin/psql "$PATTY_DATABASE_URL" -P pager=off -F $'\t' -A -c "
select business_id, business_name, active_status
from restaurant_businesses
where business_id in ('...');
"
```

Never read `.env.local` with `read_file`; use the source pattern above.

## Primary/base service pitfall

The primary/secret-source service (for example `patty-hermes-ELT`) may not expose `PATTY_BUSINESS_ID` in the Blueprint because sibling services inherit secrets from it. Render MCP service details also do not expose hidden env values.

If logs mention a Hermes profile like `business-<32 hex chars>`, the profile name is the first 32 hex chars of `sha256(PATTY_BUSINESS_ID)`. You can map it back by hashing candidate active business IDs from `restaurant_businesses`:

```python
import hashlib
hashlib.sha256(business_id.encode()).hexdigest()[:32]
```

Use this only as a cross-check; do not invent a mapping if you cannot verify it.

## Output rules

- Return only active/known mappings unless the user explicitly wants suspended services included.
- If a mapped Render service is suspended, say so clearly: the env row is real, but web traffic will fail until the service is resumed.
- Use business IDs, not restaurant IDs or names. The Patty Hermes wrapper enforces `PATTY_BUSINESS_ID`.
- Keep the answer short: the env var name, the compact JSON value, then a tiny verified mapping list.
