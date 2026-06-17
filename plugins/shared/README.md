# Shared Plugin Assets

This directory contains shared assets used across Hermes dashboard plugins in the `patricia` repository.

## Avatars

The `avatars/` directory contains profile pictures for core team members, intended to be used as avatar images in dashboard UI components.

### Available Avatars

- `U0B4GS4ATHT.png`
- `U0B27MQB01E.png`
- `U0AK7HG83KK.png`
- `U09GR46RTBQ.png`

*(Note: Filenames correspond to Slack User IDs. Please update `users.json` with the correct `displayName` mapping.)*

### Usage

Reference these avatars in your plugin frontend code using the path:
```typescript
const avatarPath = `/plugins/shared/avatars/${slackUserId}.png`;
```

A mapping of Slack User IDs to display names and avatar URLs is maintained in `users.json`.