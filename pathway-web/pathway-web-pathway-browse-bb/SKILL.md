---
name: pathway-browse-bb
description: |
  Use when the user wants to drive https://pathway-web-7no7.vercel.app
  (or localhost) via the Browserbase CLI (`bb browse`) — exploring a
  flow, scraping data, testing a feature, dogfooding. Supports two
  modes: local (auto-connects to the user's running Chrome, reuses
  their pathway login) and remote (Browserbase cloud session bound to
  a saved Browserbase Context so the login persists). Picks the mode
  by asking the user.
---

# pathway-browse-bb

Drive the pathway web app via `bb browse`, either in the user's local Chrome or in a Browserbase remote session.

This is the `bb`-flavored sibling of `pathway-browse`. Same workflow shape, different CLI underneath.

## Step 1: Confirm the goal

If the user didn't state a goal, **ask one question**:

> "What's the goal — what should I do once the session is open?"

Do not proceed without a goal.

## Step 2: Pick the mode

Ask **one question**:

> "Local or remote?"

- **Local** — `bb browse env local --auto-connect` attaches to the user's running Chrome. Their existing pathway login is reused automatically. Best for local dev (`http://localhost:3000`) and most ad-hoc browsing.
- **Remote** — Browserbase cloud session attached to a saved Browserbase Context (pathway login persists across sessions). Use for parallel sessions, headless CI, or when you want a shareable live URL.

Default to local if the user is ambiguous.

## Step 3a (local mode): Open the app

The user's Chrome must have remote debugging enabled. If `bb browse env local --auto-connect` lands on a fresh isolated browser (not their real Chrome), tell the user:

> Open `chrome://inspect/#remote-debugging` in your Chrome and tick "Allow remote debugging for this browser instance". Sticky per profile.

Then:

```bash
bb browse env local --auto-connect
bb browse open https://pathway-web-7no7.vercel.app/
bb browse wait load
bb browse get title
bb browse get url
```

Verify the user appears logged in (e.g. their email shows in the app header — use `bb browse get text "header"` or a screenshot). If you land on a marketing/login page, the user needs to log in once via their normal Chrome — you do not log in for them.

Local mode works against any URL, including `http://localhost:3000/`.

Skip to **Step 4**.

## Step 3b (remote mode): Bind to a saved Browserbase Context

Prereq: `BROWSERBASE_API_KEY` must be set in the environment. If not:

```bash
echo "BROWSERBASE_API_KEY: ${BROWSERBASE_API_KEY:+set}${BROWSERBASE_API_KEY:-NOT SET}"
```

If unset, ask the user to export it themselves (key is at https://browserbase.com/settings). Do not paste keys into the conversation.

Check whether a pathway context is already saved:

```bash
CTX_FILE=~/.config/pathway-browse-bb/context-id
[ -s "$CTX_FILE" ] && echo "context-id: $(cat "$CTX_FILE")" || echo "context-id: NOT SAVED"
```

### Parsing bb JSON output (one important gotcha)

`bb` returns JSON, but some responses (notably `bb contexts create`) include strings with raw newlines that violate strict JSON and break `jq`. Use Python's lenient parser instead:

```bash
bb_field() { python3 -c 'import sys, json; print(json.loads(sys.stdin.read(), strict=False)["'"$1"'"])'; }
```

Use `bb_field id`, `bb_field debuggerFullscreenUrl`, etc., piping the bb output into it.

### First-time setup (only if context-id is NOT SAVED)

Create the context, start a one-time seed session with `--persist`, and have the user log into pathway through the live URL. When the session is released, Browserbase commits the cookies to the context.

```bash
mkdir -p ~/.config/pathway-browse-bb
bb_field() { python3 -c 'import sys, json; print(json.loads(sys.stdin.read(), strict=False)["'"$1"'"])'; }

CTX_ID=$(bb contexts create | bb_field id)
echo "$CTX_ID" > ~/.config/pathway-browse-bb/context-id
echo "Created context: $CTX_ID"

# Seed session — long timeout so the user has time to log in
SEED_ID=$(bb sessions create --context-id "$CTX_ID" --persist --keep-alive --timeout 1800 | bb_field id)
bb sessions debug "$SEED_ID" | bb_field debuggerFullscreenUrl
```

Surface the fullscreen debugger URL to the user. Ask them to:

1. Open the URL
2. Navigate to https://pathway-web-7no7.vercel.app/ and log in
3. Confirm in chat when done

**Wait for the user to confirm before ending the session.** When they confirm, release it so cookies persist into the context:

```bash
bb sessions update "$SEED_ID" --status REQUEST_RELEASE
```

### Use the saved context (every time)

```bash
bb_field() { python3 -c 'import sys, json; print(json.loads(sys.stdin.read(), strict=False)["'"$1"'"])'; }

CTX_ID=$(cat ~/.config/pathway-browse-bb/context-id)
SESSION_ID=$(bb sessions create --context-id "$CTX_ID" --persist | bb_field id)

# Attach bb browse — IMPORTANT: do NOT chain `env remote`; it always spawns a fresh session,
# ignoring --connect. Stop the daemon first, then connect on the first real command.
bb browse stop
bb browse --connect "$SESSION_ID" open https://pathway-web-7no7.vercel.app/
bb browse wait load
```

Surface the live URL so the user can watch along:

```bash
bb sessions debug "$SESSION_ID" | bb_field debuggerFullscreenUrl
```

If the page lands logged out, the saved context cookies have expired or never seeded. Delete `~/.config/pathway-browse-bb/context-id` and re-run the first-time setup.

For every subsequent `bb browse` call after the attach, the daemon stays bound to that session — no prefix needed. If you suspect the daemon drifted (e.g. you called `bb browse env ...` somewhere), stop and re-attach: `bb browse stop && bb browse --connect "$SESSION_ID" <command>`.

## Step 4: Pursue the goal

Core `bb browse` operations:

- `bb browse open <url>` — navigate
- `bb browse screenshot /tmp/out.png` — capture (verify visual state after every meaningful action)
- `bb browse click_xy <x> <y>` — click at viewport coordinates
- `bb browse snapshot` then `bb browse click @<ref>` — semantic accessibility-tree click (often more reliable than coords for buttons/links)
- `bb browse eval "<expression>"` — run JS in the page (use this for DOM reads / dynamic coord lookup)
- `bb browse get url|title|text|html|markdown|value [selector]` — structured page reads
- `bb browse type "<text>"` and `bb browse key Enter` — keyboard input
- `bb browse fill <selector> <value>` — fill input + press Enter

Prefer `--json` for any output you intend to parse:

```bash
bb browse --json get url
bb browse --json snapshot
```

To find the right coordinates for a click, do not eyeball the screenshot. Either:

(a) **Preferred**: use `bb browse snapshot` to get refs, then `bb browse click @<ref>`. The accessibility tree is more robust to layout shifts.

(b) Use `bb browse eval` to read `getBoundingClientRect()` and click the center. Note: `bb browse eval` returns `{ "result": <value> }`, not `{ "value": ... }`. The whole JS expression result becomes `.result`, so return an object and read its fields off `.result`:

```bash
COORDS=$(bb browse --json eval '
(() => {
  const btn = Array.from(document.querySelectorAll("button"))
    .find(b => b.textContent.trim() === "TARGET TEXT");
  const r = btn.getBoundingClientRect();
  return { x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2) };
})()
')
X=$(echo "$COORDS" | python3 -c 'import sys,json; print(json.loads(sys.stdin.read(),strict=False)["result"]["x"])')
Y=$(echo "$COORDS" | python3 -c 'import sys,json; print(json.loads(sys.stdin.read(),strict=False)["result"]["y"])')
bb browse click_xy "$X" "$Y"
```

After any meaningful action, screenshot and verify state changed as expected.

## Step 5: Leave the session open

- **Local**: don't close the user's tabs. `bb browse stop` only stops the daemon, not the user's Chrome — safe to leave alone.
- **Remote**: do **not** end the Browserbase session unless the user explicitly says to. The session keeps the page state addressable via the live URL. It will auto-expire on the session timeout (default 15 min unless `--timeout` was raised).

To explicitly end a remote session:

```bash
bb sessions update "$SESSION_ID" --status REQUEST_RELEASE
```

---

## Common pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `bb browse env local --auto-connect` falls back to isolated browser | Chrome's remote debugging isn't enabled | Tell user: enable via `chrome://inspect/#remote-debugging` |
| Lands on marketing/login page when expecting the app (local) | User isn't logged into pathway in their Chrome | Tell user to log in normally in their browser first |
| Remote session lands logged out | Saved Browserbase Context cookies expired | Delete `~/.config/pathway-browse-bb/context-id` and re-run first-time setup |
| `Missing Browserbase API key` | `BROWSERBASE_API_KEY` not exported | Ask user to export it; key at https://browserbase.com/settings |
| Click on a Radix tab / dropdown trigger silently no-ops | `click_xy` doesn't always fire the synthetic React handler on `[role="tab"]` / `[role="menuitem"]` | Use `bb browse eval "document.querySelector(...).click()"` — `el.click()` dispatches a real event React picks up |
| Click misses the target | Used screenshot pixel coords without scaling, or used stale coords after a layout shift | Use `bb browse snapshot` + `click @ref` instead, or recompute coords via `bb browse eval` right before the click |
| `bb browse` daemon drifted to a fresh session in remote mode | Daemon was restarted or another `env remote` call rebuilt the session | Re-run `bb browse --connect "$SESSION_ID" env remote` to rebind |
| Context didn't capture cookies after seed login | Seed session was killed instead of released, or `--persist` was omitted | Always create the seed session with `--persist` and end it via `REQUEST_RELEASE`, not `STOP` |
