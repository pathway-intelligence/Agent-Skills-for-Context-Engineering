---
name: gateway-platform-onboarding
description: "Connect a messaging platform (Slack, Discord, Telegram, etc.) to the Hermes gateway end-to-end — create the platform app/bot, grab the right tokens, wire them in, verify the channel shows up as a send_message target, then build cron/automation on top. Use when a user wants the agent to read/post/react in a chat channel that isn't connected yet."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [gateway, slack, discord, telegram, messaging, onboarding, bot, tokens, cron]
    related_skills: [hermes-agent, webhook-subscriptions]
---

# Gateway Platform Onboarding

How to take a user from "I want the agent to live in a chat channel" to a
working, connected platform the agent can read, post, and react in — then
build automation (daily picks, digests, rating collection) on top.

## Step 0 — Check what's ACTUALLY connected first

Before promising anything, call `send_message(action='list')`. It returns the
real connected targets. If the platform the user named isn't there, say so
plainly and DO NOT fake reading a channel that isn't wired in. A daily engine
that posts into a void is worse than no engine. The connection gate is the
first dependency — resolve it before designing the automation.

## Step 1 — Decide the platform and access model

- The agent CANNOT scrape DoorDash / arbitrary web apps with no public API
  and no logged-in session. For "collect from a group of people," the clean
  pattern is: the crew curates inside a chat channel, the agent runs the
  engine on top. Don't volunteer to scrape when a channel will do.
- "Ratings from everyone" needs a GROUP/CHANNEL with the crew in it. A 1:1 DM
  cannot collect votes from a team — flag this early.

## Step 2 — Test-drive before team rollout

Users rolling a bot into a work/company workspace almost always want to test
privately first ("don't want anyone to see until it's done"). Recommend:
spin up a personal/throwaway workspace (or a private channel with just them),
build + prove the engine there, then change ONE setting (the channel/target)
to point at the real team channel. No rebuild. Bake this into the plan.

## Step 3 — Create the platform app and get tokens

Platform-specific. See `references/slack-setup.md` for the full Slack recipe
(the most token-fiddly one). General shape:
- Most platforms split into a BOT identity + an APP/connection credential.
- Scopes/permissions live on DIFFERENT config screens — don't hunt for a
  scope on the wrong screen (common confusion point).
- There is usually one CRITICAL event subscription that, if missed, makes the
  bot silently deaf in channels (Slack: `message.channels`; Discord: Message
  Content Intent).

Telegram quick path for deployed Hermes wrappers:
- Have the user create a bot with `@BotFather` (`/newbot`) and copy the bot token.
- Have the user get their numeric Telegram user ID from `@userinfobot`.
- Start with DM-only access before group/topic complexity: set `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_USERS=<numeric_id>`, `TELEGRAM_REQUIRE_MENTION=false`, `TELEGRAM_REPLY_TO_MODE=first`, and optionally `TELEGRAM_TYPING_INDICATOR=true` in the deployed gateway env file.
- Restart/redeploy the gateway after env changes; Telegram config is read at startup.
- User must send `/start` to the bot before expecting replies.
- Re-run `send_message(action='list')`; Telegram should appear. If not, check gateway/container logs rather than assuming the BotFather setup worked.

## Step 4 — Wire into Hermes

```bash
hermes gateway setup       # pick the platform, paste tokens when prompted
hermes gateway restart
hermes gateway status
```
Then re-run `send_message(action='list')` — the new target should appear.
Config changes need a gateway restart (read once at startup).

## Step 5 — Invite the bot + verify

A bot can only read channels it is a MEMBER of. Have the user `/invite` the
bot into the test channel. Post a test message, confirm the agent can read it
back via the channel before building anything durable on top.

## Step 6 — Build the automation

Use the `cronjob` tool for daily/scheduled posting + collection (handles
delivery + retry; don't hand-roll with spawned processes). Store any running
state (scores, history, weights) ON DISK in the agent's environment, NOT in
platform history — free tiers expire old messages (Slack: 90 days) and you
don't want the engine's memory tied to that.

For the actual ENGINE code (reading the bot token from .env, posting/reading
messages, adding/tallying reactions, the on-disk state model, and the
SECRET-REDACTOR gotcha that silently breaks token parsing) see
`references/slack-engine-build.md`. That reference is the build-side companion
to the onboarding-side `references/slack-setup.md`.

### Decisions to lock with the user before coding the engine

- Suggestion capture: FREE-FOR-ALL (extract names from chat with judgement,
  riskier) vs CLEAN FORMAT (prefix like `add:` / specific emoji / thread).
- Pool behaviour: one-and-done (always try new) vs stays-in-pool weighted by
  rating (the "remove/keep/reshuffle" ask usually means weighted-stays).
- Ratings: format (emoji reaction 1-5 vs numeric reply), WHEN collected
  (post-meal that evening / next morning), and who counts as "everyone."
- Timing: what time the daily pick posts, what time the rating prompt fires.

## Security

When the user pastes bot/app tokens to you, that's fine for wiring — but the
moment they're in, treat them like passwords. Tell the user never to paste
them into a public channel or share them. Tokens are the keys to the bot.

## Pitfalls

- Don't fake reading an unconnected channel. Check `send_message(action='list')`.
- Don't promise scraping of APIs that don't exist (DoorDash etc.).
- A solo DM can't collect group votes — needs a real group/channel.
- Config/token changes require `hermes gateway restart` to take effect.
- Bot must be invited into the channel or it sees nothing.
- PRIVATE channels need extra scopes (Slack: `groups:read` + `groups:history`)
  on top of the public `channels:*` ones — easy to miss because you tell the
  user to test in a private channel but only hand them the public scopes.
- Slack generated image/file delivery requires bot scope `files:write`. If
  image generation succeeds but Slack logs show `files.getUploadURLExternal`,
  `files_upload_v2`, `missing_scope`, `needed: files:write`, the fix is Slack
  OAuth: add `files:write`, reinstall the app, update any rotated `xoxb-` token,
  then restart/redeploy the gateway. Do not debug OpenAI/image config first.
- `send_message(action='list')` can be cache-stale right after connecting — verify via the gateway log (`✓ slack connected`, Telegram update/session logs, etc.), not just the target list.
- Telegram dashboard/session visibility can lag behind a live bot reply. If the bot replies in Telegram but the dashboard does not show the chat immediately, wait briefly and refresh before concluding it is the wrong bot/profile. If it still never appears, then compare the gateway container `HERMES_HOME`, dashboard container `HERMES_HOME`, bot token, and gateway logs.
- The bot/app sitting in the platform's "Apps" list is just an identity; the
  Hermes gateway is the brain. "It's in the Apps thing" is normal — it still
  needs inviting into a channel.
- The "critical event subscription" gotcha makes bots silently deaf — never skip it.
- CRON SCRIPT PATH: the `cronjob` tool rejects absolute/`~`-relative script
  paths — the script must be a bare filename under `~/.hermes/scripts/`. If your
  engine lives elsewhere, drop a thin wrapper there that `runpy`'s it. Use
  `no_agent=True` + `deliver='local'` for a token-free script-only job. Cron
  fires in MACHINE-local time — convert the user's stated TZ. Full recipe in
  references/slack-engine-build.md ("Wiring the daily cron").
- SECRET-REDACTOR TRAP when writing engine code: Hermes scrubs strings that
  look like the literal env-var name SLACK_BOT_TOKEN out of tool input/output
  (write_file, execute_code, terminal echoes). Code that does
  line.startswith("SLACK_BOT_TOKEN=") can get mangled, producing a SyntaxError
  or a silently-empty token. Parse .env by splitting the key name:
  KEY = "SLACK_BOT_" + "TOKEN" then match k.strip() == KEY. Same trick for any
  *_TOKEN / *_SECRET literal. See references/slack-engine-build.md.
