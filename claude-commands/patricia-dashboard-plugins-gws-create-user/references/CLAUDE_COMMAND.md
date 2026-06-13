---
argument-hint: [first-name] [last-name] [email@workwithpathway.com]
description: Create a new Google Workspace user account
---

Create a new Workspace user with:
- First name: "$1"
- Last name: "$2"
- Email: "$3"

## Step 1 — Check auth
Run `gws admin users list --params '{"domain": "workwithpathway.com", "maxResults": 1}'`.

- If it succeeds → skip to Step 2.
- If it fails → run `gws auth logout`, then ask the user to run:
  ```
  ! gws auth login --account luis@workwithpathway.com --scopes "https://www.googleapis.com/auth/drive,https://www.googleapis.com/auth/spreadsheets,https://www.googleapis.com/auth/gmail.modify,https://www.googleapis.com/auth/calendar,https://www.googleapis.com/auth/documents,https://www.googleapis.com/auth/presentations,https://www.googleapis.com/auth/tasks,https://www.googleapis.com/auth/admin.directory.user"
  ```
  Wait for confirmation before continuing.

## Step 2 — Create the user
```bash
.venv/bin/python3 scripts/gws/create_user.py \
  --email "$3" \
  --first-name "$1" \
  --last-name "$2"
```

If this fails, report the exact error and stop.

## Known pitfalls
- GCP OAuth app must be set to **Internal** (Google Auth Platform → Audience) — one-time setup already done for `luis-g-workspace-cli`.
- Always use `--account luis@workwithpathway.com` on login — plain `gws auth login` registers no account and all API calls fail.
- `gws auth status` is unreliable — always verify auth with a real API call.
