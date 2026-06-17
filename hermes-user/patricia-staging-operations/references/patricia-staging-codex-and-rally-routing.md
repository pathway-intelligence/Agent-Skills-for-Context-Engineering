# Patricia staging Codex OAuth and Slack rally routing

Concrete session notes for operating `patricia-staging.exe.xyz`.

## Temporary OpenAI Codex OAuth switch

Use provider `openai-codex` with a bare model name:

```bash
HERMES_PROVIDER=openai-codex
HERMES_MODEL=gpt-5.5
```

Do **not** set `HERMES_MODEL=openai/gpt-5.5` in Patricia's generated config. Also watch for swapped values:

```bash
# Wrong — generates provider: gpt-5.5 and default: openai-codex
HERMES_MODEL=openai-codex
HERMES_PROVIDER=gpt-5.5
```

Failure signature:

```text
Unknown provider 'gpt-5.5'
```

Manual OAuth path from the VM:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@patricia-staging.exe.xyz
docker exec -it hermes-patricia-hermes-patricia-1 sh
/opt/hermes/.venv/bin/hermes auth add openai-codex --type oauth --no-browser
/opt/hermes/.venv/bin/hermes auth list
exit
```

Patch `/srv/patricia/env/patricia.env`, then recreate and verify:

```bash
cd /srv/patricia/deploy-checkouts/patricia/hermes-patricia/deploy/exe-dev
docker compose -p hermes-patricia up -d --force-recreate hermes-patricia
curl -fsS http://127.0.0.1:8080/health && echo
curl -fsS http://127.0.0.1:8080/ready && echo
docker exec hermes-patricia-hermes-patricia-1 sh -lc 'sed -n "/^model:/,/^[^ ]/p" /var/data/hermes/config.yaml'
docker exec hermes-patricia-hermes-patricia-1 sh -lc '/opt/hermes/.venv/bin/hermes auth status openai-codex'
```

Expected config:

```yaml
model:
  provider: openai-codex
  default: gpt-5.5
```

## Deploy gotcha

`deploy-patricia.sh` downloads Doppler env and rewrites `/srv/patricia/env/patricia.env` on each deploy. Temporary VM-local model overrides can disappear. Always re-check `HERMES_PROVIDER` / `HERMES_MODEL` after deploying and reapply if needed.

## Runtime customer-task skill gotcha

Patricia customer rally/standup behavior is governed by the installed runtime skill, not merely the repo copy:

```text
/var/data/hermes/skills/productivity/customer-task-management/SKILL.md
```

Desired rally behavior:

- parent rally/standup messages are new top-level Slack channel posts in `#pathway-internal` / `C0A2J7NLMQA`;
- parent sends use no `thread_ts` and ignore the triggering Slack thread;
- owner prompts/rollups are replies under the new parent;
- parent posts use real Slack `mrkdwn`: bold headers, divider, `🎯 Focus`, `📌 Open customer tickets`, priority sections, `🧭 Owner asks`;
- do not wrap the parent in a code block and do not flatten into prose.

If Patricia still posts in the triggering thread after the runtime skill says this, inspect the Slack posting implementation/tool invocation. It likely needs a channel-only send path with thread metadata stripped.

## SOUL.md warning note

Codex's larger context and auto-compaction threshold do not raise Hermes `context_file_max_chars`. A generated `SOUL.md` over 20K chars warns immediately at startup. For Patricia/Patrick-style services, avoid dumping full skill docs into `SOUL.md`; install skills as real Hermes skills and keep SOUL concise.
