---
name: setup-browser-use-cloud
description: |
  Use when the user wants to set up browser-use cloud for the first time
  on a machine: install/persist the BROWSER_USE_API_KEY globally, verify
  the account, and seed a named cloud profile by logging in once via a
  live URL so future remote sessions start already logged in. Run once
  per machine; other skills (e.g. pathway-browse cloud mode) reuse the
  saved profile UUID afterwards.
---

# setup-browser-use-cloud

One-time bootstrap for browser-use cloud. After this, `browser-harness -c 'start_remote_daemon(..., profileId=...)'` lands in a session that's already logged into whatever URL you seeded the profile with.

## Step 1: Confirm what to seed

Ask the user **one question**:

> "Which URL do you want the cloud profile logged into?"

The cloud profile will hold cookies for whatever domain they log into via the live session. (Common case: a deployed staging app like `https://pathway-web-7no7.vercel.app/`.)

## Step 2: BROWSER_USE_API_KEY globally

Check current shell:

```bash
echo "BROWSER_USE_API_KEY: ${BROWSER_USE_API_KEY:+set}${BROWSER_USE_API_KEY:-NOT SET}"
```

If unset, get the key from https://cloud.browser-use.com/settings → API Keys, then ask the user to run:

```bash
echo 'export BROWSER_USE_API_KEY="<paste-key>"' >> ~/.zshenv
source ~/.zshenv
```

Verify: `browser-harness --doctor` should show `[ok ] BROWSER_USE_API_KEY set`.

## Step 3: macOS Python cert fix (only if SSL errors appear)

If `list_cloud_profiles` errors with `SSL: CERTIFICATE_VERIFY_FAILED`, the Python.framework install on macOS is missing CA certs. Run:

```bash
"/Applications/Python 3.12/Install Certificates.command"
```

(Adjust the version path if Python is different.)

## Step 4: Pick or create the cloud profile

```bash
browser-harness -c "
profiles = list_cloud_profiles()
for p in profiles:
    print(p['name'], '|', len(p['cookieDomains']), 'domains', '|', p['id'])
"
```

Show the list to the user. Ask: **reuse an existing profile, or create a new one?**

To create a new one: dashboard at https://cloud.browser-use.com/settings?tab=profiles → New Profile → name it → re-run the list above to grab the new UUID. Don't sync from local Chrome (`sync_local_profile`) — that dumps every cookie in every domain, not just the target site.

## Step 5: Login-once flow

```bash
PROFILE_ID="<uuid from step 4>"
TARGET_URL="<from step 1>"

browser-harness -c "start_remote_daemon('login-once', profileId='$PROFILE_ID')"
```

The daemon prints a `https://live.browser-use.com?wss=...` URL and auto-opens it in the user's default browser. Then navigate the cloud session:

```bash
BU_NAME=login-once browser-harness -c "
new_tab('$TARGET_URL')
wait_for_load()
print(page_info())
"
```

Tell the user:

> Cloud browser is on $TARGET_URL — open the live URL and log in. Say "login done" when you're inside the app.

After confirmation, stop the daemon — this is the step that persists cookies back to the profile:

```bash
BU_NAME=login-once browser-harness -c "stop_remote_daemon('login-once')"
```

## Step 6: Verify

```bash
browser-harness -c "
for p in list_cloud_profiles():
    if p['id'] == '$PROFILE_ID':
        print(p['name'], '|', p['cookieDomains'])
"
```

The target domain (e.g. `pathway-web-7no7.vercel.app`) must appear in `cookieDomains`. Then sanity-check with a fresh session:

```bash
browser-harness -c "start_remote_daemon('verify', profileId='$PROFILE_ID')"
BU_NAME=verify browser-harness -c "
new_tab('$TARGET_URL')
wait_for_load()
capture_screenshot(path='/tmp/cloud-verify.png')
"
```

Open the screenshot or live URL — confirm logged-in state (e.g. user's email in the app header). Leave the session running; the user can `stop_remote_daemon('verify')` when done.

## Step 7: Save the profile UUID locally

So future skills can find it without re-asking:

```bash
mkdir -p ~/.config/browser-use
printf '%s' "$PROFILE_ID" > ~/.config/browser-use/profile-id
```

---

## Where things live after setup

- **API key** → `~/.zshrc` (or your shell's rc) as `export BROWSER_USE_API_KEY=...`
- **Profile UUID** → `~/.config/browser-use/profile-id` (single line)
- **Cloud profile content** → Browser Use cloud, manageable at https://cloud.browser-use.com/settings?tab=profiles

## Common pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `SSL: CERTIFICATE_VERIFY_FAILED` from any cloud call | Python.framework on macOS has no CA bundle | Run `"/Applications/Python <ver>/Install Certificates.command"` |
| Doctor shows `BROWSER_USE_API_KEY` not set after `export` | Env var only set in another shell | Source the shell rc or restart the terminal |
| Cookies don't persist after login | Session timed out instead of clean shutdown | Always call `stop_remote_daemon(...)` — don't rely on the timeout |
| Cloud profile picked up extra domains | User browsed other sites during the cloud session | Don't navigate anywhere except the target URL during login-once; if polluted, delete profile in dashboard and redo |
| Live URL loads but proxy blocks the destination | Default `proxyCountryCode="us"` blocks some sites | `start_remote_daemon('name', profileId=..., proxyCountryCode=None)` |

## When to re-run this skill

- Cookies expired and the cloud profile is logged out (re-do Step 5)
- Want to seed a different URL into a different cloud profile (Step 4–6)
- New machine (start from Step 2)
