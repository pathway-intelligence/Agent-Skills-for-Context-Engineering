# Patrick Slack manifest refresh

Use this when Patrick/Hermes Slack slash commands are missing from Slack autocomplete, or when updating Patrick after Hermes adds new commands.

## Root cause

Hermes can generate Slack native slash commands from `COMMAND_REGISTRY`, but Slack only exposes commands that are present in the installed Slack app manifest. Patrick's running gateway can handle the commands while Slack autocomplete still shows nothing if the app manifest is stale.

## Do not replace the manifest blindly

Patrick's Slack app may already have useful non-Hermes settings/scopes such as:

- `chat:write.public`
- `mpim:history`, `mpim:read`, `message.mpim`
- `reactions:write`
- user scopes such as `files:read`, `users:read`
- `settings.is_mcp_enabled`
- custom display/background metadata

Preserve the existing app manifest and merge the Hermes-generated pieces into it. Do not paste a raw generated manifest over the top unless you have compared it and accepted the loss.

## Generated pieces to merge

On the Patrick VM/container, generate the current Hermes manifest:

```bash
hermes slack manifest --write --name Patrick
hermes slack manifest --slashes-only > /tmp/patrick-slash-commands.json
```

Merge into the existing Slack app manifest:

1. `features.slash_commands`: copy the full generated slash command array.
2. `oauth_config.scopes.bot`: add at least `commands`.
3. If using Slack Assistant features, add `assistant:write` and `features.assistant_view` together.
4. If using Slack Assistant thread surfaces, add bot events:
   - `assistant_thread_started`
   - `assistant_thread_context_changed`
5. Preserve all existing bot/user scopes and current `settings` values.

Example `assistant_view` block:

```json
"assistant_view": {
  "assistant_description": "Patrick is Pathway's Hermes-powered team chief of staff agent.",
  "suggested_prompts": [
    {"title": "Triage this", "message": "Triage the latest issue and propose next steps."},
    {"title": "Review work", "message": "Review the current implementation and identify blockers."},
    {"title": "Plan execution", "message": "Break this request into implementation and review tasks."}
  ]
}
```

## Slack UI path

If a direct app-manifest URL 404s, use the generic path:

1. Open `https://api.slack.com/apps`.
2. Choose the Patrick app.
3. Features → App Manifest → Edit.
4. Paste the merged manifest.
5. Save and reinstall if Slack prompts because scopes or slash commands changed.

## Usage notes

- Native slash commands work in channels/DMs after Slack accepts the manifest.
- Slack does not deliver native slash commands inside thread replies. Use Hermes' thread-safe `!` prefix there: `!skill ascii-art`, `!queue ...`, `!stop`, `!model ...`.
- Legacy `/hermes <subcommand>` can still work when an older manifest only has `/hermes`.
- For skill testing on Slack, use a visible/fun skill like `ascii-art` or `ux-critic` instead of a dry documentation skill.
