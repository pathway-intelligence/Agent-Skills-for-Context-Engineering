# Patrick Slack automation intake channel manual deploy

Use when GitHub Actions is unavailable and Patrick needs a Slack free-response automation-intake channel enabled on the exe.dev VM.

## Durable pattern

1. Merge or deploy the Patrick branch that supports free-response automation intake.
2. SSH to `hermes-patrick.exe.xyz` with the exe.dev key and verify prerequisites:
   - `/srv/patrick/env/patrick.env` exists and is non-empty.
   - Docker and Docker Compose are installed.
3. Update `/srv/patrick/env/patrick.env` without printing secrets:
   - preserve existing comma-separated `SLACK_ALLOWED_CHANNELS` values;
   - append the new channel ID if absent;
   - preserve existing comma-separated `SLACK_FREE_RESPONSE_CHANNELS` values;
   - append the new channel ID if absent;
   - force `SLACK_REQUIRE_MENTION=true` so other channels still require explicit mention;
   - write a timestamped backup before editing.
4. Deploy using the repo script, not hand-rolled compose commands:
   - `PATRICK_DEPLOY_COMMIT=$(git rev-parse HEAD) bash scripts/deploy-patrick-tar.sh`
5. Verify from the VM:
   - `curl -fsS http://127.0.0.1:8081/health`
   - `curl -fsS http://127.0.0.1:8081/ready`
   - `docker compose -p hermes-patrick ps`
   - container env has only the expected safe Slack channel variables:
     `SLACK_ALLOWED_CHANNELS`, `SLACK_FREE_RESPONSE_CHANNELS`, `SLACK_REQUIRE_MENTION`
   - generated `/var/data/hermes/config.yaml` includes the channel under both `allowed_channels` and `free_response_channels`.
   - changed file hashes match local when the checkout was tar-streamed without `.git`.

## Safe env edit helper

Run a Python snippet on the VM via stdin rather than using `sed`, so comma-separated lists are preserved and no secrets are printed. The core logic is:

```python
from pathlib import Path
from datetime import datetime, timezone
path = Path('/srv/patrick/env/patrick.env')
channel = '<SLACK_CHANNEL_ID>'
text = path.read_text()
backup = path.with_name(path.name + '.bak.' + datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S'))
backup.write_text(text)
lines = text.splitlines()
seen = set()
out = []

def add_channel(value: str) -> str:
    parts = [p.strip() for p in value.split(',') if p.strip()]
    if channel not in parts:
        parts.append(channel)
    return ','.join(parts)

for line in lines:
    if not line or line.lstrip().startswith('#') or '=' not in line:
        out.append(line)
        continue
    key, val = line.split('=', 1)
    if key in ('SLACK_ALLOWED_CHANNELS', 'SLACK_FREE_RESPONSE_CHANNELS'):
        if key not in seen:
            out.append(f'{key}={add_channel(val)}')
            seen.add(key)
        continue
    if key == 'SLACK_REQUIRE_MENTION':
        if key not in seen:
            out.append('SLACK_REQUIRE_MENTION=true')
            seen.add(key)
        continue
    out.append(line)

for key in ('SLACK_ALLOWED_CHANNELS', 'SLACK_FREE_RESPONSE_CHANNELS'):
    if key not in seen:
        out.append(f'{key}={channel}')
if 'SLACK_REQUIRE_MENTION' not in seen:
    out.append('SLACK_REQUIRE_MENTION=true')

path.write_text('\n'.join(out) + '\n')
path.chmod(0o600)
```

## Slack membership check

After deploy, verify whether the bot is in the target channel using Slack API from the VM while loading `SLACK_BOT_TOKEN` locally but never printing it. Use `conversations.info` and report only safe fields: `ok`, `error`, `channel_id`, `channel_name`, `is_member`, `is_channel`, `is_group`.

If `is_member=false`, the operator must invite Patrick in Slack:

```text
/invite @Patrick
```

Do not claim the channel is fully live until Patrick is a channel member.

Trying `conversations.join` can fail with `missing_scope`; treat that as a Slack app scope/setup limitation and ask the user to invite the bot manually rather than changing scopes during the deploy.

## Notes

- macOS tar `LIBARCHIVE.xattr.com.apple.provenance` warnings during deploy are usually harmless if extraction/deploy continues and health checks pass.
- Public exe.dev URLs may be behind auth; VM-local health is the deployment truth.
