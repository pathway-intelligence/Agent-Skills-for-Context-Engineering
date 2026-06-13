---
argument-hint: [first-name] [last-name] [email@workwithpathway.com] [client-domain.com]
description: Onboard a new client — create Workspace account, set up auto-forward to contact@, and create label in contact@ inbox
---

Onboard a new client:
- First name: "$1"
- Last name: "$2"
- Workspace email: "$3"
- Client domain: "$4"

## Step 1 — Check auth
Run `gws admin users list --params '{"domain": "workwithpathway.com", "maxResults": 1}'`.

- If it succeeds → skip to Step 2.
- If it fails → run `gws auth logout`, then ask the user to run:
  ```
  ! gws auth login --account luis@workwithpathway.com --scopes "https://www.googleapis.com/auth/drive,https://www.googleapis.com/auth/spreadsheets,https://www.googleapis.com/auth/gmail.modify,https://www.googleapis.com/auth/calendar,https://www.googleapis.com/auth/documents,https://www.googleapis.com/auth/presentations,https://www.googleapis.com/auth/tasks,https://www.googleapis.com/auth/admin.directory.user"
  ```
  Wait for confirmation before continuing.

## Step 2 — Create Workspace account
```bash
.venv/bin/python3 scripts/gws/create_user.py \
  --email "$3" \
  --first-name "$1" \
  --last-name "$2"
```

## Step 3 — Set up auto-forward and label
```bash
.venv/bin/python3 scripts/gws/setup_client_inbox.py \
  --email "$3" \
  --label "$1 $2" \
  --domain "$4"
```

## Step 4 — Report
Summarize what was completed:
- Account created: `$3` (password: `ChangeMe123!`, must change on first login)
- Auto-forward: `$3` → `contact@workwithpathway.com`
- Label `$1 $2` created in contact@ inbox
- Filter applied to emails from/to `$4` and forwarded mail from `$3`

If any step fails, report the exact error and stop.

## Known pitfalls
- GCP OAuth app must be set to **Internal** (Google Auth Platform → Audience) — one-time setup already done for `luis-g-workspace-cli`.
- Always use `--account luis@workwithpathway.com` on login — plain `gws auth login` registers no account and all API calls fail.
- `gws auth status` is unreliable — always verify auth with a real API call.
- Service account key for DWD: `~/.config/gws/patricia-sa.json`. If missing, set `GWS_SA_FILE` env var.
- If Step 3 fails with a mailbox provisioning error, wait a minute and re-run `setup_client_inbox.py` directly — Step 2 (account creation) does not need to be re-run.
