---
name: pathway-browse
description: |
  Use when the user wants to drive https://pathway-web-7no7.vercel.app
  (or localhost) via `browser-harness` — exploring a flow, scraping
  data, testing a feature, dogfooding. Supports two modes: local
  (drives the user's real Chrome, uses their existing login) and cloud
  (drives a browser-use cloud session attached to a saved profile).
  Picks the mode by asking the user.
---

# pathway-browse

Drive the pathway web app via `browser-harness`, either in the user's local Chrome or in a browser-use cloud session.

## Step 1: Confirm the goal

If the user didn't state a goal, **ask one question**:

> "What's the goal — what should I do once the session is open?"

Do not proceed without a goal.

## Step 2: Pick the mode

Ask **one question**:

> "Local or cloud?"

- **Local** — drives the user's real Chrome via CDP. Their existing pathway login is reused automatically. Best for local dev (`http://localhost:3000`) and most ad-hoc browsing.
- **Cloud** — drives a browser-use cloud session attached to a saved profile. Use for parallel sessions, headless CI, or when you want a shareable live URL.

Default to local if the user is ambiguous.

## Step 3a (local mode): Open the app

The user's Chrome must have remote debugging enabled. If `browser-harness` errors with `WebSocket connection closed`, tell the user:

> Open `chrome://inspect/#remote-debugging` in your Chrome and tick "Allow remote debugging for this browser instance". Sticky per profile.

Then:

```bash
browser-harness -c '
new_tab("https://pathway-web-7no7.vercel.app/")
wait_for_load()
print(page_info())
'
```

Verify the user appears logged in (e.g. their email shows in the app header). If you land on a marketing/login page, the user needs to log in once via their normal Chrome — you do not log in for them.

Local mode works against any URL, including `http://localhost:3000/`.

Skip to **Step 4**.

## Step 3b (cloud mode): Attach to the saved profile

Check the prerequisites:

```bash
echo "BROWSER_USE_API_KEY: ${BROWSER_USE_API_KEY:+set}${BROWSER_USE_API_KEY:-NOT SET}"
[ -s ~/.config/browser-use/profile-id ] && echo "profile-id: $(cat ~/.config/browser-use/profile-id)" || echo "profile-id: NOT SAVED"
```

If either is missing, **invoke the `setup-browser-use-cloud` skill via the `Skill` tool to run setup inline.** Do not just tell the user to run it themselves — chain to it directly. When the setup skill finishes, the API key and `~/.config/browser-use/profile-id` will be in place; re-check and continue.

If both are present:

```bash
PROFILE_ID=$(cat ~/.config/browser-use/profile-id)
browser-harness -c "start_remote_daemon('pathway', profileId='$PROFILE_ID')"
```

The daemon prints a live URL and auto-opens it in the user's browser. Surface it to the user so they can watch along.

Then navigate inside the cloud session:

```bash
BU_NAME=pathway browser-harness -c '
new_tab("https://pathway-web-7no7.vercel.app/")
wait_for_load()
print(page_info())
'
```

If the page isn't logged in, the saved profile cookies expired. Tell the user to re-run `setup-browser-use-cloud` to refresh the profile, then retry.

For every subsequent `browser-harness` call in cloud mode, prefix with `BU_NAME=pathway` so commands hit the cloud session, not the local Chrome.

## Step 4: Pursue the goal

Core operations (helpers are pre-imported in `browser-harness -c`):

- `goto_url(url)` — navigate to a route on the same tab
- `capture_screenshot(path="/tmp/...png")` — verify visual state after every meaningful action
- `click_at_xy(x, y)` — click at actual viewport coordinates
- `js("return ...")` — read/extract data from the DOM
- `page_info()` — current URL, viewport, full page height
- `type_text(text)`, `press_key("Enter")` — keyboard input

To find the right coordinates for a click, do not eyeball the screenshot. Use `js` to get the element's `getBoundingClientRect()` and click the center:

```bash
browser-harness -c '
r = js("""
const btn = Array.from(document.querySelectorAll("button"))
  .find(b => b.textContent.trim() === "TARGET TEXT");
const rect = btn.getBoundingClientRect();
return {x: Math.round(rect.x + rect.width/2), y: Math.round(rect.y + rect.height/2)};
""")
click_at_xy(r["x"], r["y"])
'
```

(In cloud mode, prefix the above with `BU_NAME=pathway`.)

After any meaningful action, screenshot and verify state changed as expected.

## Step 5: Leave the session open

- **Local**: don't close the tab.
- **Cloud**: don't call `stop_remote_daemon` unless the user explicitly says to. The daemon keeps the cloud session alive (and billing) but lets the user re-attach via the live URL.

---

## Common pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `WebSocket connection closed` from `browser-harness` (local) | Chrome's remote debugging isn't enabled | Tell user: enable via `chrome://inspect/#remote-debugging` |
| Lands on marketing/login page when expecting the app (local) | User isn't logged into pathway in their Chrome | Tell user to log in normally in their browser first |
| Cloud session lands logged out | Saved profile cookies expired | Re-run `setup-browser-use-cloud` to refresh |
| Click misses the target | Used screenshot pixel coords without scaling, or used stale coords after a layout shift | Get fresh coords via `js("...getBoundingClientRect()...")` right before the click |
| Stale tab / Chrome internal target | First call attached to a wrong tab | Add `ensure_real_tab()` at the start of the script |
| `SyntaxError: Identifier 'x' has already been declared` | JS globals persist across multiple `js(...)` calls inside one `browser-harness -c` block | Wrap declarations in an IIFE: `js("(() => { const x = ...; return ...; })()")` |
| Click on a Radix tab / dropdown trigger silently no-ops | `click_at_xy` doesn't always fire the synthetic React handler on `[role="tab"]` / `[role="menuitem"]` | Use `js("...el.click()...")` — `el.click()` dispatches a real `click` event that React picks up |
| Cloud commands hit the local Chrome instead | Forgot `BU_NAME=pathway` prefix | Prefix every `browser-harness` call after `start_remote_daemon` with `BU_NAME=<name>` |
