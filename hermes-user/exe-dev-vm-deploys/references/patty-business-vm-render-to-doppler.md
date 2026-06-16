# Patty business VM creation from existing Render service

Use this when creating a new per-business Patty exe.dev VM from an older Render-hosted `patty-hermes-*` service.

## Flow

1. Locate the scripts in the Patty repo:
   - `hermes-patty/deploy/exe-dev/create-business-vm.sh`
   - `hermes-patty/deploy/exe-dev/bootstrap-vm.sh`
   - `hermes-patty/deploy/exe-dev/deploy-business.sh`
   - `hermes-patty/deploy/exe-dev/businesses.yaml`
2. Confirm the target business exists in `businesses.yaml` before VM creation. The create script validates that `PATTY_BUSINESS_ID` from Doppler appears in the registry.
3. Derive the business key/config:
   - Business name is canonicalized by `create-business-vm.sh`.
   - Default VM host: `hermes-patty-<business-key>.exe.xyz`.
   - Default Doppler config: `patty / prd_prod_<business-key-with-dashes-as-underscores>`.
   - Shared config: `patty / prd_vm_shared`.
4. Render env is only a source for old service-specific values. Do not shovel every Render env var into Doppler.
   - Copy/transform only relevant per-business values: `AGENTMAIL_API_KEY`, `PATTY_BUSINESS_ID`, `TELEGRAM_ALLOWED_USERS`, `TELEGRAM_BOT_TOKEN`, and `PATTY_USER_ID` if present.
   - Do not carry over `DAYTONA_*`; `deploy-business.sh` rejects Daytona env because VM deployments use local terminal execution.
   - Do not rely on old `HERMES_API_SERVER_*`; VM direct-Hermes deploy uses unprefixed `API_SERVER_ENABLED/HOST/PORT` from `prd_vm_shared` and per-business `API_SERVER_KEY`.
5. Ensure per-business Doppler config contains all keys required by `deploy-business.sh`:
   - `AGENTMAIL_API_KEY`
   - `PATTY_BUSINESS_ID`
   - `SUPERMEMORY_API_KEY`
   - `TELEGRAM_ALLOWED_USERS`
   - `TELEGRAM_BOT_TOKEN`
   - `API_SERVER_KEY` when shared `API_SERVER_ENABLED=true`
6. Treat `SUPERMEMORY_API_KEY` as per-business. Existing Patty VM business configs can have different values; do not copy another restaurant's key unless the user explicitly confirms that is the intended key.
7. Generate a fresh `API_SERVER_KEY` per business unless an existing one is already intentionally configured.
8. Run a dry run before real creation:
   - `bash hermes-patty/deploy/exe-dev/create-business-vm.sh "<Business Name>" --dry-run --ref origin/main`
9. Create/deploy only after env validation passes:
   - `bash hermes-patty/deploy/exe-dev/create-business-vm.sh "<Business Name>" --ref origin/main`
10. Verify locally on the VM after deploy: bootstrap complete, Docker compose service up, `/health`, `/ready`, and recent logs.

## Secrecy pitfall

Doppler CLI can print secret values after `doppler secrets upload` or `doppler secrets set` unless output is suppressed. When scripting secret writes:

- Prefer stdin/temp-file upload with `stdout` redirected to `/dev/null`.
- Verify with `doppler secrets --only-names`, never by printing values.
- If a newly generated secret is accidentally printed before being wired anywhere, rotate it immediately.
- If source secrets from an existing service are printed, report it honestly; do not pretend it did not happen.
