---
name: imessage
description: Send and receive iMessages/SMS via the imsg CLI on macOS.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [iMessage, SMS, messaging, macOS, Apple]
prerequisites:
  commands: [imsg]
---

# iMessage

Use `imsg` to read and send iMessage/SMS via macOS Messages.app.

## Prerequisites

- **macOS** with Messages.app signed in
- Install: `brew install steipete/tap/imsg`
- Grant Full Disk Access for terminal (System Settings → Privacy → Full Disk Access)
- Grant Automation permission for Messages.app when prompted

## When to Use

- User asks to send an iMessage or text message
- Reading iMessage conversation history
- Checking recent Messages.app chats
- Sending to phone numbers or Apple IDs
- User asks how Hermes/iMessage messaging integration works or what IDs/credentials are needed

## When NOT to Use

- Telegram/Discord/Slack/WhatsApp messages → use the appropriate gateway channel
- Group chat management (adding/removing members) → not supported
- Bulk/mass messaging → always confirm with user first

## Quick Reference

### List Chats

```bash
imsg chats --limit 10 --json
```

### View History

```bash
# By chat ID
imsg history --chat-id 1 --limit 20 --json

# With attachments info
imsg history --chat-id 1 --limit 20 --attachments --json
```

### Send Messages

```bash
# Text only
imsg send --to "+14155551212" --text "Hello!"

# With attachment
imsg send --to "+14155551212" --text "Check this out" --file /path/to/image.jpg

# Force iMessage or SMS
imsg send --to "+14155551212" --text "Hi" --service imessage
imsg send --to "+14155551212" --text "Hi" --service sms
```

### Watch for New Messages

```bash
imsg watch --chat-id 1 --attachments
```

## Service Options

- `--service imessage` — Force iMessage (requires recipient has iMessage)
- `--service sms` — Force SMS (green bubble)
- `--service auto` — Let Messages.app decide (default)

## Hermes Gateway via BlueBubbles

When the user asks about Hermes "messages integration" and clarifies iMessages, explain BlueBubbles, not Slack/Discord-style bots. Hermes does not log into Apple directly. The flow is:

```text
iMessage → Messages.app on always-on Mac → BlueBubbles Server → webhook → Hermes Gateway
Hermes → BlueBubbles REST API → Messages.app → iMessage
```

Needed setup/IDs:

- Always-on Mac signed into Messages.app with the relevant Apple ID
- BlueBubbles Server v1.0.0+ installed on that Mac
- BlueBubbles Server URL, e.g. `http://192.168.1.10:1234`
- BlueBubbles server password
- Network path between Hermes and BlueBubbles (local LAN, Ngrok, Cloudflare, Dynamic DNS, etc.)
- Authorized users by pairing code, phone number, or iCloud email

Configure with:

```bash
hermes gateway setup
# choose BlueBubbles (iMessage)
```

Or env vars in `~/.hermes/.env`:

```bash
BLUEBUBBLES_SERVER_URL=http://192.168.1.10:1234
BLUEBUBBLES_PASSWORD=your-server-password
BLUEBUBBLES_ALLOWED_USERS=user@icloud.com,+15551234567  # optional
BLUEBUBBLES_ALLOW_ALL_USERS=false                       # safer default
```

Authorization options:

```bash
hermes pairing list
hermes pairing approve bluebubbles <CODE>
```

For group chats, recommend mention gating so Hermes does not respond to every message:

```yaml
platforms:
  bluebubbles:
    enabled: true
    extra:
      require_mention: true
```

Useful BlueBubbles gateway facts (see `references/bluebubbles-hermes-gateway.md` for concise setup notes):

- Basic text/media work via BlueBubbles REST/webhooks.
- Tapbacks, typing indicators, read receipts, and creating chats by address require the BlueBubbles Private API helper.
- `BLUEBUBBLES_HOME_CHANNEL` can be a phone/email for cron delivery.
- `BLUEBUBBLES_WEBHOOK_HOST`, `BLUEBUBBLES_WEBHOOK_PORT`, and `BLUEBUBBLES_WEBHOOK_PATH` customize the listener; defaults are `127.0.0.1`, `8645`, and `/bluebubbles-webhook`.
- Hermes can address chats by phone or email; avoid raw GUIDs unless debugging.

## Rules

1. **Always confirm recipient and message content** before sending
2. **Never send to unknown numbers** without explicit user approval
3. **Verify file paths** exist before attaching
4. **Don't spam** — rate-limit yourself

## Example Workflow

User: "Text mom that I'll be late"

```bash
# 1. Find mom's chat
imsg chats --limit 20 --json | jq '.[] | select(.displayName | contains("Mom"))'

# 2. Confirm with user: "Found Mom at +1555123456. Send 'I'll be late' via iMessage?"

# 3. Send after confirmation
imsg send --to "+1555123456" --text "I'll be late"
```
