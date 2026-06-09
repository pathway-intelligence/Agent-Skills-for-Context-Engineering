# Patty mobile transport options

Two ways the mobile app can get identity + chat. The user's stated goal is "not a
port of the website", which led to picking DIRECT-TO-VM after first building the
via-website path. Both contracts documented so you can switch without re-reading
the pathway-web source.

## Option A — via the website (rejected by user as "just the website")

Pros: zero VM secrets on device; reuses the website's per-business VM routing
(PR #554) and SSE->NDJSON translation; superadmin business list is a server call.
Cons: every runtime call goes to workwithpathway.com -> feels like a port; needs
a website deployment whose Supabase project matches the app's.

Key fact: the website middleware ALREADY accepts a Supabase Bearer token on
`/api/*` for mobile clients (validates via `supabase.auth.getUser(token)`, builds
context via `getUserContext(email)` which uses the SERVICE key server-side,
injects `x-user-context`, skips CSRF). So no new auth work is needed IF you use
this path.

Endpoints:
- `GET /api/user/context` -> `{ userId, email, role, isSuperAdmin, businessId,
  businessName, selectedBusinessId, selectedBusinessName, gatedPages }`
- `GET /api/businesses` -> `{ businesses: [{business_id, business_name}] }`
  (already 403s non-superadmins)
- `POST /api/patty/chat` (Bearer). Body `{ message, session_id?,
  selected_business_id?, page_context? }`. Streams `application/x-ndjson`.

NDJSON envelope (one JSON object per line):
- `{ session_id: string }`         first line; persist for the turn
- `{ type: 'token', text: string }` streaming delta — accumulate
- `{ type: 'assistant', text }`     non-streaming full-reply fallback
- `{ type: 'error', error: string }`

The website resolves business->VM: `PATTY_HERMES_DIRECT_URLS` (direct Hermes VM,
OpenAI SSE) else `PATTY_HERMES_SERVICE_URLS` (legacy Render wrapper). Direct-VM
auth server-side = `Authorization: Bearer <api_server_key>` (from
PATTY_HERMES_DIRECT_KEYS / PATTY_HERMES_API_KEY) PLUS `X-Exedev-Authorization:
Bearer <exedev token>` (from EXEDEV_VM_TOKENS, per-business — exe.dev tokens are
single-VM scoped). The route translates the VM's SSE to the NDJSON above. That
routing code lives on branch `feat/patty-hermes-web-routing-config`, NOT on main.

## Option B — direct to the VM (current build, website-free)

Pros: genuinely separate; no website needed; works against any Supabase the app
points at. Cons: identity now depends on Supabase RLS being correct; VM URL/key
sit in the app bundle (acceptable as a TRIAL stopgap only — production needs a
token-minting edge function so secrets never ship).

Identity: read straight from Supabase with the user's token.
- role: `select role from users where email = <lower(email)>`
- superadmin: `select business_id, business_name from restaurant_businesses`
  (filter out the all-zeros sentinel id, order by name)
- regular: `select business_id, restaurant_businesses(business_id, business_name)
  from user_restaurants where user_id=<id> and business_id is not null`
RLS MUST allow each user to read their own users/user_restaurants rows and
(if superadmin) all restaurant_businesses. No RLS => blank/"not ready".

Chat: `POST <vm>/v1/chat/completions` with
`{ model:'hermes-agent', stream:true, messages:[...history, {role:'user',content}] }`,
headers `Authorization: Bearer <VM_API_KEY>` (if set) + optionally
`X-Supabase-Token: <user access token>`. Parse OpenAI SSE: lines `data: <json>`,
extract `choices[0].delta.content` (or `.message.content`), stop on `data: [DONE]`.
Replay thread history each turn (the VM call is stateless from the app's side);
re-key the runtime on businessId so a switch clears the thread.
