---
name: exe-dev-vm-deploys
description: Use when GitHub Actions is unavailable or bypassed and the user asks to manually deploy a Pathway service to an exe.dev VM over SSH, especially Patricia/Patrick/Hermes containers using tar-stream deploy scripts and VM-local health checks.
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [devops, deploy, ssh, exe-dev, docker-compose, pathway]
---

# exe-dev-vm-deploys

Use this for manual exe.dev VM deployments when CI/GitHub Actions is blocked, out of usage, or the user explicitly says to SSH and deploy it.

## Core workflow

1. Resolve the exact deploy target before touching the VM.
   - Identify PR/branch/commit.
   - Inspect the repo’s deploy workflow/script for the intended host, app root, env/token paths, compose project, health port, and any staging-specific env switches.
   - Prefer the repo’s existing deploy script over inventing commands. Manual deploy should mirror the workflow.
   - For Patty per-business VM creation, inspect `hermes-patty/deploy/exe-dev/create-business-vm.sh`, `bootstrap-vm.sh`, `deploy-business.sh`, and `businesses.yaml` before provisioning anything. Run the create script with `--dry-run` first so the normalized business key, VM host, Doppler config, tags, and deploy ref are explicit.

2. Fetch and check out the requested revision locally.
   - Use the PR head ref or branch.
   - Record the commit SHA before deployment.
   - Run lightweight validation that does not require unavailable CI: shell syntax checks for deploy scripts/workflow embedded shell, build/test commands when they are known and cheap.

3. Verify VM prerequisites over SSH.
   - SSH key exists and can connect.
   - Hostname matches expected target.
   - Required token/env file exists, but never print secrets.
   - Docker and docker compose are installed.
   - App root exists or can be created by the deploy script.

4. Deploy by streaming a tarball when the workflow normally streams the checkout.
   - Exclude `.git`, local env files, workspace/data directories, and generated secrets.
   - On the VM, extract into a temp checkout under the app root, atomically replace the deploy checkout, then run the repo’s VM-side deploy script with `*_SKIP_GIT=1` and `*_DEPLOY_COMMIT=<sha>`.
   - For staging variants, preserve the workflow’s staging env switches exactly, e.g. disabling optional integrations only when the workflow does so.

5. Verify from inside the VM, not just through the public hostname.
   - Public exe.dev URLs may be protected by exe.dev login and redirect `/health`; that is not a service failure.
   - Curl VM-local `/health` and `/ready` on the service’s bound localhost port.
   - Check `docker compose ps` for the service.
   - For dashboard/fleet-forwarding changes, verify the intended bind address explicitly with `docker compose ps` and `ss -ltnp`: loopback-only (`127.0.0.1:9119`) is tunnel-only; fleet forwarding needs a reachable bind such as `0.0.0.0:9119` behind fleet auth. Do not expose an `--insecure` Hermes dashboard naked to the public internet.
   - Binding the dashboard port is not enough for exe.dev Agent Fleet/root access. Also run `ssh exe.dev share port <vm-name> <dashboard-port>` so `https://<vm>.exe.xyz/` points at the dashboard port while staying private behind exe.dev auth. Verify root HTTPS redirects through exe.dev login and VM-local `/api/dashboard/plugins` responds.
   - Tail recent container logs for startup sanity.
   - If the deploy was tar-streamed without `.git`, verify deployed content by hashing a changed file and matching the local checkout; do not rely on `git rev-parse` inside the streamed checkout.

## Pitfalls

- Do not treat public HTTPS auth redirects from exe.dev as failed deploys. Confirm VM-local health first.
- Do not expose or retype Doppler tokens, API keys, Slack tokens, or GitHub secrets. Check presence/size only.
- Tool output may mask key-like shell literals as `***`. If a script line appears corrupted, verify with a local interpreter/byte-level check for the expected variable or characters rather than assuming the file is actually broken.
- Doppler CLI auth can work for `doppler secrets` while direct `Authorization: Bearer <token>` API calls fail with HTTP 401. If a repo script uses raw Doppler API calls and the local auth is CLI-only, either provide a real `DOPPLER_API_TOKEN` or patch/run an equivalent path via `doppler secrets get --plain --raw` and `doppler configs tokens create --plain --access read` without printing token values.
- exe.dev integrations are account-specific. If `new --integration=<name>` fails because the integration is missing, create the VM without that integration and use tar-stream/preloaded checkout deployment instead of VM-side private clone.
- Verify the real VM hostname with `ssh exe.dev 'ls'` after creation. exe.dev may sanitize names differently than your business slug/script output, especially apostrophes (`Patty's` may become `pattys`, not `patty-s`). Use the real hostname for tokens, share config, pathway-web env maps, and public probes.
- Verify `ssh exe.dev 'share show <vm>'` points to the service port you need. For Patty direct Hermes API routing, the share port must be `8000`; a wrong port can return exe.dev shell HTML or 503 while VM-local health is green.
- macOS tar may emit `LIBARCHIVE.xattr.com.apple.provenance` warnings on Linux extraction. These are usually harmless if extraction and deploy continue successfully.
- A streamed checkout intentionally has no `.git`; use the local commit SHA plus remote file hash/content verification. If the VM-side script assumes `.git`, add/use a `PATTY_SKIP_GIT=1` or equivalent preloaded-checkout mode and pass `PATTY_DEPLOY_COMMIT=<sha>`.

- macOS tar may emit `LIBARCHIVE.xattr.com.apple.provenance` warnings on Linux extraction. These are usually harmless if extraction and deploy continue successfully.
- A streamed checkout intentionally has no `.git`; use the local commit SHA plus remote file hash/content verification.

- If the per-business Patty VM is used by mobile direct-Hermes routing, do not repoint that VM's primary exe.dev share from API port `8000` to dashboard port `9119` just to make the dashboard visible. `PATTY_HERMES_DIRECT_URLS` may use the same hostname; repointing it makes mobile POST Hermes API routes to the dashboard and produces HTTP 405. Restore with `ssh exe.dev share port <vm> 8000` and use a separate dashboard exposure pattern. See `references/patty-vm-dashboard-api-share-conflict.md`.

## Verification checklist

Report only after real verification:

- target host
- deployed branch/PR and commit SHA
- deploy script completed with exit code 0
- Docker container rebuilt/restarted and is up
- VM-local `/health` and `/ready` are green
- generated runtime config reflects any manual env changes when applicable
- changed content hash or another deterministic content check matches the local revision

## Patty per-business tool-catalog moves

When moving an experimental Patty MCP tool catalog change between per-business VMs:

- Stage the rollout one business at a time. If the user says to restore one business first, do only that VM first; do not continue to the alternate business until explicitly told.
- Save the experimental diff before reverting/deploying the primary business: use a named `git stash push -u` plus a plain patch under `.local-patches/` so the change is recoverable even if the stash is missed.
- Verify the deployed runtime from inside the VM/container, not only source text. Run `docker exec <container> python -c 'from hermes_patty.config import service_config; from hermes_patty.patty_tools import create_patty_tools; tools=create_patty_tools(service_config()); print(len(tools), list(tools)[:20])'` and check expected tools are present/absent.
- For the normal/default Patty catalog, expected evidence includes many tools and named readers such as `get_sales_snapshot`; `run_sql_query` should be absent unless deliberately deployed.
- For the minimal single-SQL catalog, expected evidence is exactly `tool_count 1`, `run_sql_query True`, and old domain readers (`get_sales_snapshot`, `get_top_items`, `get_purchase_summary`, `search_skus`, labor/report SQL compatibility tools) absent.
- If `/ready` fails with API-key drift after a normal deploy, compare the env's API server key wiring without printing secrets. The wrapper readiness probe needs `HERMES_INTERNAL_API_KEY` aligned with `API_SERVER_KEY` when using the API server key path.

## Patty business Agent Fleet dashboard deploys

When enabling Agent Fleet dashboard access for a per-business Patty VM:

- First verify whether the user needs the exe.dev root URL for the mobile/direct-Hermes API or for the dashboard. `ssh exe.dev share port <vm> 8000` points the private HTTPS root at Hermes `api_server`; `share port <vm> 9119` points it at the dashboard. There is only one root share port, so switching it to `9119` can break direct mobile routing unless pathway-web is using another URL/token path. Call out that tradeoff before flipping it.
- Add/start a `hermes-dashboard` sidecar in the Patty business compose file, using the same `/var/data/hermes` and `/workspace` volumes as `hermes-patty`.
- Publish dashboard port `9119` on a fleet-reachable bind such as `0.0.0.0:9119`, but keep it behind exe.dev/Fleet private auth. Hermes dashboard often runs with `--insecure`; never mark this proxy public.
- Update `deploy-business.sh` to `up -d ... hermes-patty hermes-dashboard` so future deploys do not drop the dashboard sidecar.
- Add/start a `hermes-dashboard` sidecar in the Patty business compose file, using the same `/var/data/hermes` and `/workspace` volumes as `hermes-patty`.
- Publish dashboard port `9119` on a fleet-reachable bind such as `0.0.0.0:9119`, but keep it behind exe.dev/Fleet private auth. Hermes dashboard often runs with `--insecure`; never mark this proxy public.
- Update `deploy-business.sh` to `up -d ... hermes-patty hermes-dashboard` so future deploys do not drop the dashboard sidecar. If the current deploy script still targets only `hermes-patty`, a manual dashboard fix will be temporary and the next deploy will knock it out again.
- If using a tar-stream/pre-synced checkout, use `PATTY_SKIP_GIT=1` and `PATTY_DEPLOY_COMMIT=<sha>`; streamed checkouts do not have `.git`.
- Point Agent Fleet/root HTTPS at the dashboard with `ssh exe.dev share port <vm-name> 9119`.
- If the VM is not visible to the team in Fleet, use `ssh exe.dev share access allow <vm-name>` and `ssh exe.dev share add <vm-name> team` as appropriate.
- Verify `ssh exe.dev share show <vm-name>` reports `Port: 9119` and `Mode: Private`, and unauthenticated `curl -I https://<vm>.exe.xyz/` returns a 307 to `/__exe.dev/login`.
- If `/ready` reports `gateway_status: http_401`, check that Patty config honors unprefixed `API_SERVER_KEY`, `API_SERVER_HOST`, and `API_SERVER_PORT` as fallbacks for the wrapper readiness probe. `HERMES_INTERNAL_API_KEY` must derive from `API_SERVER_KEY` when only the business API key is present; otherwise the health wrapper probes `/v1/capabilities` with the wrong bearer and readiness stays 503 while `/health` is otherwise alive. See `references/patty-agent-fleet-dashboard.md` and `references/patty-single-sql-tool-burger-joint-smoke.md` for exact patches and verification commands.
- For Patty business smoke deploys, verify every expected compose service after deploy, not only `hermes-patty`. A tar-stream deploy using `deploy-business.sh` with `docker compose up -d --remove-orphans hermes-patty` can stop sidecars such as `hermes-dashboard` or `public-router` if they are not part of the compose target. Check `docker compose ps` before and after; patch the compose/deploy script to include intended sidecars before calling the deploy fully healthy.
- When moving read-tool/catalog experiments between per-business Patty VMs, do not make the catalog change global. Keep Burger-style smoke/prod VMs on the normal default catalog, stash or patch the experiment, then apply/deploy only the intended business (for example E+ROSE). Verify the live catalog from inside the container with `create_patty_tools(service_config())`; `/health` and `/ready` alone do not prove the tool catalog. See `references/patty-per-business-tool-catalog-and-dashboard-recovery.md`.
- When asked whether Patty successfully used its MCP tools, distinguish tool availability from successful use. Inspect recent container logs for successful `mcp_patty_*` calls; if logs only show SQL timeouts, wrong-table errors, missing temp files, or blocked execution, report that the tools were available but the interaction did not cleanly succeed.

## Patty business Agent Fleet dashboard deploys

When enabling Agent Fleet dashboard access for a per-business Patty VM:

- First verify whether the user needs the exe.dev root URL for the mobile/direct-Hermes API or for the dashboard. `ssh exe.dev share port <vm> 8000` points the private HTTPS root at Hermes `api_server`; `share port <vm> 9119` points it at the dashboard. There is only one root share port, so switching it to `9119` can break direct mobile routing unless pathway-web is using another URL/token path. Call out that tradeoff before flipping it.
- Add/start a `hermes-dashboard` sidecar in the Patty business compose file, using the same `/var/data/hermes` and `/workspace` volumes as `hermes-patty`.
- Publish dashboard port `9119` on a fleet-reachable bind such as `0.0.0.0:9119`, but keep it behind exe.dev/Fleet private auth. Hermes dashboard often runs with `--insecure`; never mark this proxy public.
- Update `deploy-business.sh` to `up -d ... hermes-patty hermes-dashboard` so future deploys do not drop the dashboard sidecar.
- Run `ssh exe.dev share port <vm-name> 9119`; binding the port alone does not make the Agent Fleet/root URL point to the dashboard.
- For team visibility, run `ssh exe.dev share access allow <vm-name>` and `ssh exe.dev share add <vm-name> team`; verify `Mode: Private`, not public.
- Update the local Pathway Agents dashboard plugin data separately. The local `127.0.0.1:9119/pathway-agents` fleet page reads local `agents.json`, not remote VM metadata. Prefer `dashboard_url=https://<vm>.exe.xyz/dashboard` and `health_url=https://<vm>.exe.xyz/api/dashboard/plugins`.
- Verify VM-local dashboard with `/api/dashboard/plugins`, and verify unauthenticated external `/dashboard` redirects to `/__exe.dev/login`.

See `references/patty-business-agent-fleet-dashboard.md` for the exact compose shape, share commands, Agent Fleet card convention, and verification pattern.

## Patrick Slack automation-intake channel deploys

When enabling a Slack free-response automation-intake channel for Patrick:

- Edit `/srv/patrick/env/patrick.env` on the VM with a backup and without printing secrets.
- Append the channel ID to both `SLACK_ALLOWED_CHANNELS` and `SLACK_FREE_RESPONSE_CHANNELS`; do not clobber existing comma-separated channel lists.
- Keep `SLACK_REQUIRE_MENTION=true` so every other Slack channel still requires @Patrick.
- Deploy with `scripts/deploy-patrick-tar.sh` and then verify `/var/data/hermes/config.yaml` contains the channel under both `allowed_channels` and `free_response_channels`.
- Verify Slack bot membership separately with `conversations.info`; if `is_member=false`, tell the user to run `/invite @Patrick` in the channel. Do not call the channel fully live until the bot is a member. If `conversations.join` returns `missing_scope`, do not expand scopes mid-deploy; manual invite is the safe path.

See `references/patrick-slack-intake-channel-manual-deploy.md` for the exact safe env-edit and verification pattern.

## References

- `references/patricia-staging-manual-deploy.md` — concrete Patricia staging pattern from a GitHub Actions outage deployment.
- `references/patty-business-vm-and-pathway-web-env.md` — concrete Patty business VM creation + pathway-web/mobile env wiring runbook, including exe.dev name sanitization, share-port, Vercel JSON env, and Doppler CLI/API pitfalls.
- `references/patty-business-vm-render-to-doppler.md` — Patty per-business exe.dev VM creation from a legacy Render service, including Render-to-Doppler env mapping and secret-output pitfalls.
- `references/patrick-slack-intake-channel-manual-deploy.md` — Patrick Slack free-response automation-intake channel env update, tar deploy, config verification, and bot membership check.
- `references/patty-business-agent-fleet-dashboard.md` — Patty business VM Hermes dashboard exposure through Agent Fleet: compose service, tar-stream deploy support, exe.dev private share commands, local `pathway-agents` card updates, and verification.
- `references/patrick-agent-fleet-dashboard.md` — Patrick Hermes dashboard exposure through exe.dev Agent Fleet: Docker bind, `ssh exe.dev share port`, auth-wall verification, and safety pitfalls.
- `references/patty-agent-fleet-dashboard.md` — Patty per-business Hermes dashboard exposure through exe.dev Agent Fleet: dashboard sidecar service, tar-stream deploy, API_SERVER readiness key pitfall, team share/access, and private auth verification.
- `references/patty-vm-dashboard-api-share-conflict.md` — critical pitfall: repointing a mobile-routed Patty VM's primary exe.dev share from API port 8000 to dashboard port 9119 makes mobile direct-Hermes requests hit the dashboard and return HTTP 405.
- `references/patty-tool-catalog-and-dashboard-repair.md` — Patty per-business normal-vs-single-SQL tool catalog verification, E+ROSE-style minimal catalog switch, and dashboard/share-port repair notes.
- `references/patty-business-tool-catalog-and-dashboard-triage.md` — Patty per-business dashboard/tool-catalog triage: distinguish dashboard/API/health ports, prove named MCP tool success vs raw SQL/execute_code failures, and keep single-SQL catalog experiments per business.
- `references/patty-minimal-tool-deploy.md` — Patty per-business smoke pattern for reducing the MCP catalog to a single `run_sql_query`, verifying scoped SQL, catching API key readiness drift, and avoiding sidecar removal during tar-stream deploys.
- `references/patty-business-normal-vs-minimal-tools.md` — Patty per-business pattern for reverting one business (for example Burger Joint) to normal/default named read tools while stashing a minimal/single-SQL catalog experiment for another business (for example E+ROSE); includes runtime container catalog verification.
