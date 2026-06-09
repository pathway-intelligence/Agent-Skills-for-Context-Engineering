# BlueBubbles Hermes Gateway Notes

Use this when the user asks about Hermes iMessage integration, not just direct `imsg` CLI sending.

Authoritative flow:

```text
iMessage → Messages.app on always-on Mac → BlueBubbles Server → webhook → Hermes Gateway
Hermes → BlueBubbles REST API → Messages.app → iMessage
```

Required setup:

- Always-on Mac signed into Messages.app with the Apple ID that owns the iMessage account.
- BlueBubbles Server v1.0.0+ on that Mac.
- BlueBubbles Server URL and server password from BlueBubbles Server → Settings → API.
- Network route from Hermes to BlueBubbles server: LAN, Ngrok, Cloudflare, Dynamic DNS, etc.
- Hermes gateway configured via `hermes gateway setup` or env vars in `~/.hermes/.env`.

Common env vars:

```bash
BLUEBUBBLES_SERVER_URL=http://192.168.1.10:1234
BLUEBUBBLES_PASSWORD=<bluebubbles-server-password>
BLUEBUBBLES_ALLOWED_USERS=user@icloud.com,+15551234567
BLUEBUBBLES_ALLOW_ALL_USERS=false
BLUEBUBBLES_HOME_CHANNEL=+15551234567
```

Authorization:

- Recommended: DM pairing. User messages Hermes through iMessage, Hermes returns a pairing code, operator approves with `hermes pairing approve bluebubbles <CODE>`.
- `hermes pairing list` shows pending/approved users.
- Pre-authorize with `BLUEBUBBLES_ALLOWED_USERS` if the user already knows numbers/emails.
- Avoid `BLUEBUBBLES_ALLOW_ALL_USERS=true` unless explicitly requested.

Group chat safety:

```yaml
platforms:
  bluebubbles:
    enabled: true
    extra:
      require_mention: true
```

Feature notes:

- Text and media work through BlueBubbles REST/webhook support.
- Tapbacks, typing indicators, read receipts, and creating chats by address require the BlueBubbles Private API helper.
- Basic messaging still works without Private API helper.
- Hermes can address chats by phone/email; raw BlueBubbles GUIDs usually are not needed.
