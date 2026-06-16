# Patty business VM + pathway-web env wiring reference

Use this as a concrete runbook for creating a new Hermes Patty business VM and wiring pathway-web/mobile to it.

## VM creation gotchas

- `create-business-vm.sh <business>` may print a VM name derived from the local canonical business key, but exe.dev can further sanitize names. For businesses with apostrophes, verify the real VM hostname with `ssh exe.dev 'ls'` before wiring web envs.
  - Example: local script expected `hermes-patty-patty-s-burger-joint.exe.xyz`; exe.dev created `hermes-patty-pattys-burger-joint.exe.xyz`.
- Always verify the real host resolves and appears in `ssh exe.dev 'ls'` before adding it to `PATTY_HERMES_DIRECT_URLS`.
- Check share config after creation:
  - `ssh exe.dev 'share show <vm>'`
  - Hermes api_server should be published through exe.dev share port `8000` for these VMs.
  - If share port points elsewhere, fix it: `ssh exe.dev 'share port <vm> 8000'`.

## Missing exe.dev integration / private clone workaround

If VM creation succeeds but deploy fails cloning the private repo URL like:

```text
remote: integration not found or not attached to this VM
fatal: unable to access 'https://...int.exe.xyz/...git/': 403
```

Use a tar/preloaded checkout path instead of VM-side clone:

1. Stream a known ref to the VM:

```bash
git archive origin/main | ssh exedev@<vm>.exe.xyz \
  'rm -rf /srv/patty/deploy-checkouts/patty && mkdir -p /srv/patty/deploy-checkouts/patty && tar -x -C /srv/patty/deploy-checkouts/patty'
```

2. Upload a deploy script that supports `PATTY_SKIP_GIT=1` / `PATTY_DEPLOY_COMMIT=<sha>`, or patch the script to skip clone/fetch when preloaded.

3. Run:

```bash
PATTY_SKIP_GIT=1 \
PATTY_DEPLOY_COMMIT=$(git rev-parse origin/main) \
PATTY_CHECKOUT_DIR=/srv/patty/deploy-checkouts/patty \
bash /tmp/patty-deploy-business.sh <business-key> origin/main
```

## Doppler CLI vs Doppler API auth

Local `doppler secrets ...` can work while raw Doppler API calls in scripts fail with HTTP 401. If this happens, replace the direct API calls with CLI-backed equivalents:

```bash
doppler secrets get "$key" --plain --raw --project "$project" --config "$business_config"
doppler configs tokens create "$name" --plain --access read --project "$project" --config "$config"
```

Keep token outputs out of logs and shell argv where possible.

## Pathway-web/mobile env wiring after VM deploy

pathway-web routes mobile `/api/patty/mobile/chat` to direct Hermes VMs with three JSON maps keyed by `business_id`:

- `PATTY_HERMES_DIRECT_URLS`: business ID -> `https://<real-vm>.exe.xyz`
- `PATTY_HERMES_DIRECT_KEYS`: business ID -> VM `API_SERVER_KEY` from business Doppler config
- `EXEDEV_VM_TOKENS`: business ID -> exe.dev VM HTTPS proxy token

Generate the exe.dev token against the real VM name:

```bash
ssh exe.dev 'ssh-key generate-api-key --vm=<real-vm-name> --label=pathway-web-<business> --exp=never --json'
```

Test the public VM URL before wiring web:

```bash
curl -H "Authorization: Bearer $API_SERVER_KEY" \
  -H "X-Exedev-Authorization: Bearer $EXEDEV_VM_TOKEN" \
  https://<real-vm>.exe.xyz/health
```

Expected: JSON from Hermes api_server, not exe.dev shell HTML. If HTML appears, check share port and auth token scope.

## Vercel env update pitfalls

- `vercel env pull --environment production` returns empty strings for `sensitive` variables by design. Do not treat empty pull output as proof the value is empty.
- Use Preview envs as readable source when Preview variables are `encrypted`; merge new entries there, then patch Production sensitive envs through Vercel API.
- The Vercel CLI `env add` path can appear successful while writing empty strings for complex/sensitive JSON maps. Verify Preview after updates; for Production rely on API return + redeploy + runtime behavior because values are hidden.
- For API patching existing sensitive envs, do not include `key` in the PATCH body. Patch by env ID with `{ "value": "...", "target": ["production"], "type": "sensitive" }`.
- After env changes, redeploy pathway-web production. Existing serverless functions do not pick up new env values until redeployed.

## Verification checklist

- VM local health: `curl http://127.0.0.1:8080/health` and `/ready`.
- VM local api_server: `curl http://127.0.0.1:8000/health`.
- exe.dev share: `share show <vm>` reports port `8000`.
- Public VM through exe.dev with both headers returns Hermes JSON health.
- pathway-web Vercel deployment is redeployed and aliased to `www.workwithpathway.com`.
- Unauthenticated mobile route probe returns `401 Authentication required`, proving the route is live and auth-gated.
