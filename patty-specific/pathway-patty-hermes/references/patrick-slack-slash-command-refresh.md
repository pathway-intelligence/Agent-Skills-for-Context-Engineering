# Patrick Slack slash command refresh

Use this when Patrick's Slack app does not show native Hermes slash commands such as `/btw`, `/stop`, `/new`, `/model`, or `/help` in Slack autocomplete.

## Key facts

- Patrick uses Hermes native Slack Socket Mode. The Slack app manifest must declare Hermes commands from `COMMAND_REGISTRY` as `features.slash_commands`.
- Socket Mode delivers slash-command events over the WebSocket; the manifest `url` field can be placeholder-like and still works for Socket Mode once Slack has registered the command.
- Legacy `/hermes <subcommand>` still works for old manifests.
- Slack blocks native slash commands inside thread replies. Use Hermes' thread-safe `!` prefix there: `!queue`, `!stop`, `!model gpt-5.4`, etc.
- Only the first token is checked against known commands, so ordinary text like `!nice work` should pass through unchanged.

## VM probe and manifest generation

On the Patrick VM:

```bash
ssh hermes-patrick.exe.xyz
cd /srv/patrick/deploy-checkouts/patrick/hermes-patrick/deploy/exe-dev
cid=$(docker compose -p hermes-patrick ps -q hermes-patrick)
docker exec "$cid" sh -lc '/opt/hermes/.venv/bin/hermes --version'
docker exec "$cid" sh -lc '/opt/hermes/.venv/bin/hermes slack manifest --write --name Patrick'
docker exec "$cid" sh -lc 'python - <<"PY"
import json, os
p=os.environ.get("HERMES_HOME", "/var/data/hermes") + "/slack-manifest.json"
d=json.load(open(p))
cmds=d.get("features", {}).get("slash_commands", [])
print("path", p)
print("commands", len(cmds))
print("has /btw", any(c.get("command") == "/btw" for c in cmds))
print("has /stop", any(c.get("command") == "/stop" for c in cmds))
print("has /new", any(c.get("command") == "/new" for c in cmds))
PY'
```

If you need a local copy:

```bash
docker cp "$cid:/var/data/hermes/slack-manifest.json" /srv/patrick/slack-manifest.json
scp hermes-patrick.exe.xyz:/srv/patrick/slack-manifest.json ./patrick-slack-manifest.json
```

For slash-command-only JSON:

```bash
docker exec "$cid" sh -lc '/opt/hermes/.venv/bin/hermes slack manifest --slashes-only > /tmp/patrick-slash-commands.json'
docker cp "$cid:/tmp/patrick-slash-commands.json" /srv/patrick/patrick-slash-commands.json
scp hermes-patrick.exe.xyz:/srv/patrick/patrick-slash-commands.json ./patrick-slash-commands.json
```

## Slack-side update

A bot token or ordinary user token may not have Slack's app-manifest management scopes. If API manifest export/update returns `missing_scope`, do not treat that as Patrick being broken; hand the generated manifest to an app admin.

Manual update:

1. Open `https://api.slack.com/apps` and choose the Patrick app.
2. Features → App Manifest → Edit.
3. Paste the generated `slack-manifest.json`.
4. Save.
5. Reinstall if Slack prompts because scopes or slash commands changed.

## Verification

- Slack `/` autocomplete should list Hermes commands such as `/btw`, `/stop`, `/new`, `/model`, `/help`.
- Test a top-level channel or DM slash command.
- In a thread, test the alternate command prefix, e.g. `!stop` or `!queue ...`, because Slack itself will not deliver `/commands` from thread replies.

## Pitfalls

- Use the Hermes binary inside the container (`/opt/hermes/.venv/bin/hermes`) if plain `hermes` is not on PATH in the shell you are using.
- Do not store the generated manifest as proof that Slack has been updated. The Slack app must be saved/reinstalled in api.slack.com before autocomplete changes.
- Do not persist a negative rule like "Slack API manifest update cannot work". The durable rule is narrower: if current tokens return `missing_scope`, fall back to manual admin paste instead of blocking.
