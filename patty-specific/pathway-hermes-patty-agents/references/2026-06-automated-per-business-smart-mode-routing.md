# Automated per-business Smart Mode routing (June 2026)

## Durable lesson

For per-business Patty Hermes Render services, do not use a manually maintained Vercel env JSON map as the production source of truth. Use a Supabase routing registry keyed by `business_id`, and have the Render/onboarding automation write the generated service URL there after service creation and health verification.

## Recommended flow

```text
business onboarding script
  -> create/update Render service from template/blueprint
  -> configure env: PATTY_BUSINESS_ID, TELEGRAM_BOT_TOKEN, PATTY_USER_ID, shared secrets
  -> wait for Render URL and /health OK
  -> upsert Supabase patty_agent_services row
  -> web /patty Smart Mode routes by selectedBusinessId at request time
```

Web and Telegram remain separate doors into the same per-business Render-hosted Hermes runtime:

```text
web /patty Smart Mode -> Next /api/patty/chat -> service_url/api/chat/stream
Telegram -> Hermes gateway in same Render service
```

## Suggested table

```sql
create table if not exists patty_agent_services (
  business_id uuid primary key references restaurant_businesses(business_id),
  render_service_id text,
  service_name text not null,
  service_url text not null,
  branch text,
  active boolean not null default true,
  health_status text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
```

Keep infra metadata in this table instead of stuffing deployment URLs directly into `restaurant_businesses`.

## Next.js resolver shape

Use `getPattyScopedUserContext(...)` first. Then resolve by `pattyUserContext.selectedBusinessId`:

```js
const CACHE_TTL_MS = 60_000
const cache = new Map()

export async function getPattyAgentServiceUrl(businessId) {
  const cached = cache.get(businessId)
  if (cached && cached.expiresAt > Date.now()) return cached.url

  const supabase = createAdminClient()
  const { data, error } = await supabase
    .from('patty_agent_services')
    .select('service_url, active')
    .eq('business_id', businessId)
    .maybeSingle()

  if (error) throw new Error(`Failed to resolve Patty service: ${error.message}`)
  if (!data?.active || !data?.service_url) return null

  const url = data.service_url.replace(/\/$/, '')
  cache.set(businessId, { url, expiresAt: Date.now() + CACHE_TTL_MS })
  return url
}
```

In `my-app/src/app/api/patty/chat/route.js`:

```js
const serviceUrl =
  await getPattyAgentServiceUrl(pattyUserContext.selectedBusinessId) ||
  process.env.PATTY_AGENT_SERVICE_URL // local/dev fallback only

if (!serviceUrl) {
  return new Response(
    JSON.stringify({ error: `No Patty Hermes service configured for business ${pattyUserContext.selectedBusinessId}` }),
    { status: 501, headers: { 'Content-Type': 'application/json' } }
  )
}

const endpoint = coerceToStream(serviceUrl)
```

## Why not Vercel env as the long-term registry?

A Vercel env map (`PATTY_AGENT_SERVICE_URLS`) is acceptable for two-business pilots, but poor automation:

- every business add mutates Vercel env
- may require redeploy/restart
- stale values are easy
- weak admin visibility
- not ideal for dynamic service creation

Keep `PATTY_AGENT_SERVICE_URL` only as a local/dev or emergency fallback.

## Why not self-register from the Render app on boot?

The Render app can self-register, but the orchestrating onboarding script is cleaner because it knows the service ID, URL, business ID, branch, token setup, and can health-check after deployment. Self-registration can run multiple times and can register before the service is truly healthy.

## Testing checklist

- Seed `patty_agent_services` with E+Rose and Ggiata rows.
- Select E+Rose in `/patty`; confirm Smart Mode hits E+Rose Render URL.
- Select Ggiata; confirm it hits Ggiata Render URL.
- Select unmapped business; expect clear 501/no-service error, not silent legacy fallback.
- Confirm Render wrapper still rejects selected-business mismatch with 403.
