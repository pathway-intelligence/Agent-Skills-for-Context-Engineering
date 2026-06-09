# Manual env deploy mode before Doppler

Use this when cloning a Patricia-style Hermes runtime to a new exe.dev VM but the user does not yet have Doppler access.

## Pattern

Patch the VM deploy script so env loading has two branches:

```bash
if [[ "${AGENT_SKIP_DOPPLER:-0}" == "1" ]]; then
  log "using existing manual env file: $env_file"
  [[ -s "$env_file" ]] || fail "missing manual env file: $env_file"
  env_source_file="$env_file"
else
  [[ -s "$token_file" ]] || fail "missing Doppler token file: $token_file; set AGENT_SKIP_DOPPLER=1 to use $env_file instead"
  log "downloading Doppler env"
  tmp_env="$(mktemp "$env_dir/agent.env.tmp.XXXXXX")"
  chmod 600 "$tmp_env"
  download_doppler_env "$token_file" "$tmp_env"
  env_source_file="$tmp_env"
fi
```

Then validate required keys against `$env_source_file`, not `$tmp_env`, so both Doppler and manual modes share the same safety checks.

Only move `$tmp_env` into `$env_file` when Doppler mode is active. Always `chmod 600 "$env_file"`.

## VM setup

```bash
mkdir -p /srv/<agent>/env /srv/<agent>/data/hermes /srv/<agent>/workspace
install -m 600 /dev/null /srv/<agent>/env/<agent>.env
nano /srv/<agent>/env/<agent>.env
```

Deploy manually:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@<actual-vm-host> \
  'AGENT_SKIP_DOPPLER=1 bash -s -- origin/main' \
  < hermes-<agent>/deploy/exe-dev/deploy-<agent>.sh
```

For GitHub Actions, temporarily set the remote deploy invocation to default skip-Doppler on:

```bash
AGENT_SKIP_DOPPLER="${AGENT_SKIP_DOPPLER:-1}" AGENT_SKIP_GIT=1 ... bash hermes-<agent>/deploy/exe-dev/deploy-<agent>.sh
```

When Doppler becomes available, flip the default back to `0` or remove the override, create `/srv/<agent>/doppler-tokens/prd.token`, and let the script download `/srv/<agent>/env/<agent>.env` again.

## Pitfalls

- Do not remove env validation in manual mode. Manual env files are easier to typo than Doppler-managed envs.
- Do not require a Doppler token before creating the manual env branch; that defeats the whole fallback.
- Do not assume the hostname is `<agent>.exe.xyz`; use the VM hostname the user gives you, e.g. `hermes-patrick.exe.xyz`.
- Keep identity-bearing env vars agent-specific (`PATRICK_TEAM_ID`, not `PATRICIA_TEAM_ID`).
