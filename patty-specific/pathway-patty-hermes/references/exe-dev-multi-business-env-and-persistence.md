# Multi-business env restructure + VM-side persistence (E+ROSE session)

This captures the two structural fixes done AFTER the initial Path-1 (native Hermes
`api_server`) wiring worked for a single business — both are required before a SECOND
direct-Hermes business can be added, and before redeploys stop silently breaking `/patty`.

## Why a single shared token / single hand-edit can't scale

Two independent "single-value" assumptions break with >1 business:

1. **exe.dev VM token is VM-scoped.** Minted with namespace `v0@<vm>.exe.xyz`. A token
   for `hermes-patty-erose` is REJECTED by any other VM's wall. So one
   `EXEDEV_VM_TOKEN` env can only ever authenticate ONE VM. (This was also the original
   single-business bug: a token minted for the shared `hermes-patty` VM 401'd against
   `hermes-patty-erose`.)
2. **VM-side api_server config was hand-applied**, living only in
   `/srv/patty/env/<business>.env` + `docker-compose.yml` on the box. `deploy-business.sh`
   re-clones the deploy checkout from git and regenerates the env from Doppler on every
   run, OVERWRITING hand edits. A background redeploy mid-session silently reverted
   everything and produced a fresh `503` that LOOKED like a code regression but was the VM
   losing its api_server config.

## Fix A — pathway-web: per-business EXEDEV token map

File: `my-app/src/utils/exedev-auth.js`. New signature + resolver:

```js
export function addExeDevAuthorizationHeader(headers, businessId) {
  const token = resolveExeDevToken(businessId)
  if (!token) return headers
  return { ...headers, 'X-Exedev-Authorization': `Bearer ${token}` }
}

function resolveExeDevToken(businessId) {
  const raw = process.env.EXEDEV_VM_TOKENS              // JSON map businessId -> token
  if (raw && businessId) {
    try {
      const parsed = JSON.parse(raw)
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
        const token = parsed[businessId]
        if (typeof token === 'string' && token.trim()) return token.trim()
      }
    } catch (e) { console.warn('[EXEDEV AUTH] Ignoring invalid EXEDEV_VM_TOKENS JSON:', e?.message || e) }
  }
  const shared = process.env.EXEDEV_VM_TOKEN?.trim()    // single-business fallback
  return shared || null
}
```

- BOTH call sites in `my-app/src/app/api/patty/chat/route.js` pass
  `pattyUserContext.selectedBusinessId` (the direct-Hermes branch AND the legacy branch;
  legacy Render wrappers don't use the exe token but passing it is harmless — no token
  resolves, no header added).
- Keep the single `EXEDEV_VM_TOKEN` as a backward-compat fallback so existing
  single-business setups don't break.
- The live `.env.local` / Vercel entry: add `EXEDEV_VM_TOKENS='{"<biz-id>":"exe1..."}'`.
  Per-business shape now mirrors `PATTY_HERMES_DIRECT_URLS` (urls) and
  `PATTY_HERMES_DIRECT_KEYS` (api keys) — adding the Nth business = three map entries.
- Tests: assert map-hit resolves the right token into `X-Exedev-Authorization`, fallback
  to `EXEDEV_VM_TOKEN` when the map lacks the business, and no header when neither set.

## Fix B — patty repo: persist api_server config across deploys

Branch off `origin/main` (do NOT push to a random feature branch). Three changes:

`hermes-patty/deploy/exe-dev/deploy-business.sh`:
- Add `API_SERVER_ENABLED`, `API_SERVER_HOST`, `API_SERVER_KEY`, `API_SERVER_PORT` to the
  **`optional_business_env`** list (NOT `business_env` — optional means businesses without
  them in Doppler still pass the completeness check, so Telegram-only boxes are unaffected
  and api_server stays disabled).
- `export PATTY_API_HOST_PORT="${PATTY_API_HOST_PORT:-8000}"` beside the existing
  `PATTY_HOST_PORT` export.

`hermes-patty/deploy/exe-dev/docker-compose.yml`:
- REMOVE stale `HERMES_API_SERVER_HOST: 127.0.0.1` and `HERMES_API_SERVER_PORT: "8765"`
  env lines (they force localhost and shadow the env-file values the gateway reads via the
  UN-prefixed `API_SERVER_*` names).
- ADD a second ports publish: `- "127.0.0.1:${PATTY_API_HOST_PORT:-8765}:8765"` alongside
  the unchanged `- "127.0.0.1:${PATTY_HOST_PORT:-8080}:8080"` health publish.
- Design choice: always-publish (ungated). Safe because nothing binds inside the container
  on 8765 when `API_SERVER_ENABLED` is unset — the host port simply isn't answered. No
  compose profile needed; zero impact on Telegram-only businesses.

Verify: `bash -n deploy-business.sh` and YAML-load the compose. Commit on a fresh branch,
open a PR; don't merge silently — it touches deploy machinery for ALL businesses.

## Where the VALUES live: Doppler (the part code can't do for you)

The code change makes `deploy-business.sh` READ `API_SERVER_*` from Doppler. The values
must be SET there or the next deploy regenerates the env without them.

- Add the four to the business's **PER-BUSINESS (branch) Doppler config** (e.g.
  `prd_erose`), NOT the root `prd`:
  - `API_SERVER_KEY` is a per-VM secret → must be branch-level.
  - Enabling per-business opts each business INTO `/patty` explicitly; a root
    `API_SERVER_ENABLED=true` would expose an HTTP agent endpoint on EVERY business,
    including Telegram-only ones.
- Doppler "branch configs" are per-environment overrides inheriting from a root — NOT tied
  to git branches. Don't add to a git-branch-named config.
- Find the right config: the VM's per-business Doppler service token
  (`/srv/patty/doppler-tokens/<business>.token`, value prefix `dp.st.pr...`) is scoped to
  exactly one project+config. Look it up in the Doppler dashboard to see which config the
  VM deploys from.
- The `API_SERVER_KEY` value MUST equal what pathway-web sends
  (`PATTY_HERMES_DIRECT_KEYS` / `PATTY_HERMES_API_KEY`). Reuse the existing key; do NOT
  regenerate, or you flip the VM back to 401.

## Regression-detection reflex

If a previously-working `/patty` starts 503ing "for no reason," suspect a redeploy wiped
the VM config BEFORE suspecting your code:
- `docker ps --format '{{.Ports}}'` should show `127.0.0.1:<proxy-port>->8765/tcp` (not
  just `8080->8080`).
- `grep -c API_SERVER_ENABLED /srv/patty/env/<business>.env` should be `1`.
If either is gone, the deploy reverted the hand-applied config — re-apply env+compose,
`docker compose -p <business> up -d --force-recreate`, and prioritize landing Fix B + the
Doppler values so it can't recur.
