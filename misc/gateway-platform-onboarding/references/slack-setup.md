# Slack bot setup for Hermes gateway

Slack is the most token-fiddly platform to onboard. This is the exact recipe.

## Free account is fine

You do NOT need a paid Slack plan to build a bot or connect it to Hermes. The
app/bot layer (api.slack.com/apps, tokens, Socket Mode) is free regardless of
the workspace's plan. The only free-tier limit is 90-day message history —
which does NOT matter here because the engine stores its state (scores,
history) on disk, not in Slack.

### The "create workspace" billing funnel trap

Creating a NEW workspace at slack.com/create shoves you down a "pick a plan"
funnel that pushes Business+/Pro and hides the free option in the FINE PRINT.
Two ways past it:
- Look for the faint "Skip for now" / "Start with the free version" / a free
  option buried in small print. It IS there. Don't enter a card.
- BETTER: you don't need a new workspace at all. Building the app at
  api.slack.com/apps is SEPARATE from workspace billing. Attach the app to
  ANY workspace the user is already a member of. The "create workspace" door
  and the "create app" door are different — if the workspace door blocks on
  billing, use the app door against an existing workspace.

For private test-driving before a work rollout: a personal free workspace
where the user is owner gives full admin (no "app needs admin approval"
block that company workspaces often impose).

## TWO tokens, TWO different screens — this is the #1 confusion

Slack splits into two tokens. Their scopes live in DIFFERENT places. Users
(and agents) waste time hunting for a scope on the wrong screen.

### 1. APP-LEVEL TOKEN (xapp-) — for Socket Mode
- Where: **Basic Information** -> scroll to **App-Level Tokens** -> Generate.
- This screen has only a TINY scope list. If you see just these three:
  `connections:write`, `authorizations:read`, `app_configurations:write`
  — you are on the App-Level Token screen.
- Scope to add: **`connections:write`** (ONLY this one). It's for Socket Mode.
- Also enable Socket Mode: Settings -> Socket Mode -> toggle on.
- Copy the resulting `xapp-...` token.

### 2. BOT TOKEN (xoxb-) — for reading/posting/reacting
- Where: left sidebar -> **OAuth & Permissions** -> **Scopes** ->
  **Bot Token Scopes** -> Add an OAuth Scope. This box has HUNDREDS of
  options with a search field — completely different from the app-token box.
- Bot scopes to add:
  - `channels:history`  (read messages in public channels)
  - `channels:read`     (see channel info)
  - `chat:write`        (post messages)
  - `files:write`       (upload generated images/files; required for Hermes media delivery)
  - `reactions:read`    (read emoji ratings)
  - `reactions:write`   (optional — add rating emojis for people to click)
  - `users:read`        (see who's voting)
- **If generated images work but Slack fails to send them**, check gateway logs for `files.getUploadURLExternal` / `files_upload_v2` with `missing_scope` and `needed: files:write`. The image generation path can be completely fine while Slack rejects the upload. Fix is: add `files:write` under **OAuth & Permissions -> Bot Token Scopes**, then Reinstall to Workspace and restart/redeploy the gateway with the updated token if Slack rotates it. If the user says the app-level token screen has no `files:write`, that is expected — `files:write` is NOT an app-level scope; app-level only needs `connections:write` for the `xapp-` token.
- **If comparing two Hermes Slack bots**, diff the live `config.yaml` Slack sections separately from the OAuth scopes attached to each `xoxb-` token. Matching Hermes Slack config does not imply matching Slack app permissions; the gateway log's `provided` scope list is authoritative for upload failures.
- **If the test/target channel is PRIVATE** (it usually is when test-driving
  before a work rollout), the `channels:*` scopes are NOT enough — they only
  cover PUBLIC channels. Add these two as well or the bot is blind to the
  private channel:
  - `groups:read`       (see/list private channels)
  - `groups:history`    (read messages in private channels)
  Symptom if missing: gateway log shows
  `missing_scope ... needed: 'groups:read'` from `users.conversations` and the
  channel directory builds with the private channel absent.
- Then **Install to Workspace** (top of OAuth & Permissions) -> copy `xoxb-...`.
- After adding ANY new scope later, you must **Reinstall to Workspace** —
  Slack re-prompts to grant the new permissions; the old install won't have them.

### Install errors and the xoxb- timing gotcha\n\n- **\"Please add at least one feature or permission scope below to install\n  your app\"** = the Bot Token Scopes box is still EMPTY. Slack refuses to\n  install an app that can't do anything. Add the bot scopes FIRST, then the\n  Install button goes live. (Common cause: the user is staring at the\n  App-Level Token scope box, not the Bot Token Scopes box.)\n- **The `xoxb-` token does not exist until AFTER Install to Workspace.** Users\n  keep looking for it too early. There is no bot token until the app is\n  installed. Order: add bot scopes -> Install to Workspace -> Allow -> NOW the\n  `xoxb-` Bot User OAuth Token appears at the top of OAuth & Permissions.\n- Client Secret, Signing Secret, and Verification Token are NOT needed for the\n  Hermes Slack adapter in Socket Mode — only `xoxb-` + `xapp-`. If the user\n  offers those instead, redirect them to the two tokens that matter.

## CRITICAL: Event Subscriptions

- **Event Subscriptions** -> toggle ON -> **Subscribe to bot events** ->
  add **`message.channels`**.
- WITHOUT THIS the bot is SILENTLY DEAF in public channels — it ignores
  everything. This is the single most common "my Slack bot does nothing in
  channels, only works in DMs" cause. Never skip it.

## Order of operations (clean path)

1. api.slack.com/apps -> Create New App -> From scratch -> attach to the
   TEST workspace (not the work one, while test-driving).
2. Basic Information -> App-Level Token -> `connections:write` -> copy xapp-.
3. Settings -> Socket Mode -> ON.
4. Event Subscriptions -> ON -> add `message.channels`.
5. OAuth & Permissions -> add the 6 bot scopes (+ `groups:read` &\n   `groups:history` if the channel will be PRIVATE) -> Install to Workspace ->\n   copy xoxb-.\n6. Make the test channel, `/invite @YourBot` into it (bot can't read a\n   channel it isn't a member of). If you add scopes after installing,\n   Reinstall to Workspace.

## Wire into Hermes

```bash
hermes gateway setup     # pick Slack, paste xoxb- (bot) and xapp- (app)
hermes gateway restart
hermes gateway status
```
Then `send_message(action='list')` should show a Slack target.\n\n## Verify via the gateway LOG, not just send_message(action='list')\n\n`send_message(action='list')` can be CACHE-STALE right after a connect — it may\nstill show only the old targets even though Slack is connected. The\nauthoritative check is the gateway log:\n\n```bash\npgrep -fl \"hermes_cli.main gateway\"            # is the brain process alive?\ngrep -iE \"slack\" ~/.hermes/logs/gateway.log | tail -8\n```\nLook for: `[Slack] Authenticated as @yourbot in workspace ...` and\n`[Slack] Socket Mode connected` and `✓ slack connected`. If you see those, the\nbot IS wired even if the target list hasn't refreshed.\n\nMask tokens when echoing the .env for a sanity check:\n```bash\nENVP=$(hermes config env-path); grep -iE '^SLACK' \"$ENVP\" | sed -E 's/=(.{6}).*/=\\1********/'\n```\n\n## \"Is the bot even running?\" — two different senses of running\n\nUsers get confused because the bot sits in Slack's **Apps** list and looks\ninert. Clear it up:\n- The **@bot app** in the Apps list is just an IDENTITY — it does nothing on\n  its own. It's a uniform on a hook.\n- The **Hermes gateway** on the machine is the BRAIN that connects to that\n  identity and makes it act. If the log shows `✓ slack connected`, the brain\n  is driving the bot right now.\n- A bot starts OUTSIDE all channels (in the lobby). It can't see or post in a\n  channel until `/invite @bot` adds it. That's why it's \"in the Apps thing\"\n  and not in any channel yet — expected, not broken.\n\n### `chat.postMessage` failed in the log = bot not in the channel\n\nIf the log shows a `SlackApiError` on `chat.postMessage`, the usual cause is\nthe bot tried to post into a channel it isn't a member of. Fix: `/invite @bot`\ninto that channel. Confirm the exact channel name with the user (the\n`SLACK_HOME_CHANNEL` in .env shows the default target) and that the bot was\nactually invited before firing a test message.
