# Native macOS screen-focus cycler — ZERO window manager (the AeroSpace-is-dead end state)

Every script in `macos-window-manager-layer.md` (focus-monitor-window.sh,
next-screen.sh) depends on the `aerospace` binary as its window-query + focus
primitive. That is fine UNTIL the user quits AeroSpace and tells you to stop using
it. Then ALL of them silently no-op — `aerospace ...` exits non-zero, the script
does nothing, and the user reports "not working, I closed that crap, do not use it."

This file is the pure-native fallback: cycle keyboard focus across physical
monitors with NO window manager at all — no AeroSpace, no yabai, no SIP disable,
no daemon beyond skhd routing the hotkey. Just AppKit (display geometry) +
System Events (window enumerate + raise).

## When to use this instead of the AeroSpace scripts

- The user explicitly rejects AeroSpace / a tiling WM ("get rid of it", "do not
  use it", "most minimal thing possible").
- You want zero install footprint — this needs nothing brew-installed for the
  focus logic itself (osascript ships with macOS; only skhd is needed to bind the
  hotkey, and even that could be replaced by a native shortcut tool).
- AeroSpace's workspace model keeps leaking (see Traps A/C in the WM reference)
  and the user just wants "swap between the screens, focus whatever's there."

## The contradiction to the WM reference (important)

`macos-window-manager-layer.md` Trap E says "Don't over-engineer a JXA/AppKit
window-raise approach — it's fragile." That advice holds ONLY while AeroSpace is
available as the clean `focus --window-id` primitive. Once AeroSpace is off the
table, the JXA/AppKit approach is the CORRECT and only-working answer — and the
fragility IS surmountable. The working combination that moved focus reliably:
`process.frontmost = true` (bring the app forward) FOLLOWED BY the window's
`AXRaise` action. Do both; frontmost alone doesn't raise the right window, AXRaise
alone doesn't focus the app. VERIFY it actually moved focus by reading the
frontmost app before/after — don't trust exit code 0, the script can run clean and
move nothing if the raise dance is wrong.

## `~/.herdr/bin/next-screen.js` — verified working, zero AeroSpace

```javascript
#!/usr/bin/env osascript -l JavaScript
// Focus a window on the NEXT physical display, round-robin. 100% native macOS
// (AppKit + System Events). NO AeroSpace/yabai/daemon.
ObjC.import('AppKit');
function run() {
  // 1) displays ordered left->right by x (AppKit gives TRUE geometry, unlike
  //    AeroSpace monitor-ids which may not match physical layout)
  const s = $.NSScreen.screens;
  const disps = [];
  for (let i = 0; i < s.count; i++) {
    const f = s.objectAtIndex(i).frame;
    disps.push({ x: f.origin.x, w: f.size.width });
  }
  disps.sort((a, b) => a.x - b.x);
  const nd = disps.length; if (nd < 2) return;
  function dispOf(cx) {
    for (let i = 0; i < nd; i++) if (cx >= disps[i].x && cx < disps[i].x + disps[i].w) return i;
    return cx < disps[0].x ? 0 : nd - 1;
  }
  const se = Application('System Events');
  const procs = se.applicationProcesses.whose({ visible: true })();
  const byDisp = {}; let frontDisp = 0;
  for (let pi = 0; pi < procs.length; pi++) {
    const p = procs[pi]; let wins;
    try { wins = p.windows(); } catch (e) { continue; }
    let isFront = false; try { isFront = p.frontmost(); } catch (e) {}
    for (let wi = 0; wi < wins.length; wi++) {
      const w = wins[wi]; let pos, sz;
      try { pos = w.position(); sz = w.size(); } catch (e) { continue; }
      if (!pos || !sz || sz[0] < 50 || sz[1] < 50) continue;   // skip tiny/util windows
      const di = dispOf(pos[0] + sz[0] / 2);
      (byDisp[di] = byDisp[di] || []).push({ proc: p, win: w });
      if (isFront && wi === 0) frontDisp = di;
    }
  }
  for (let step = 1; step <= nd; step++) {           // next NON-EMPTY display, wrapping
    const t = (frontDisp + step) % nd;
    if (byDisp[t] && byDisp[t].length) {
      const target = byDisp[t][0];
      try { target.proc.frontmost = true; } catch (e) {}                 // app to front
      try { target.win.actions['AXRaise'].perform(); } catch (e) {       // raise window
        try { target.win.perform('AXRaise'); } catch (e2) {}
      }
      return;
    }
  }
}
```

`~/.skhdrc` (both arrows → next, since it cycles):
```
ctrl + cmd - right : /usr/bin/osascript -l JavaScript /Users/<user>/.herdr/bin/next-screen.js
ctrl + cmd - left  : /usr/bin/osascript -l JavaScript /Users/<user>/.herdr/bin/next-screen.js
```

After rewiring skhd, DELETE the old AeroSpace-dependent scripts so nothing falls
back to them, and grep-assert zero references remain:
```
rm -f ~/.herdr/bin/next-screen.sh ~/.herdr/bin/focus-monitor-window.sh
grep -rl aerospace ~/.skhdrc ~/.herdr/bin/   # must return nothing
```

## Verify it (don't trust exit 0)

```
osascript -e 'tell application "System Events" to get name of first application process whose frontmost is true'  # before
osascript -l JavaScript ~/.herdr/bin/next-screen.js
# after — frontmost app name should change to an app on the next physical screen,
# and cycling N times should wrap around all displays (e.g. ghostty -> Code -> WhatsApp -> ghostty)
```

## Permissions

System Events automation + AXRaise need Accessibility for whatever runs the
osascript (skhd, or Terminal when you test by hand). Same Accessibility gotcha as
everywhere else: a stale grant after reinstall/path-change reads ON but doesn't
work — toggle OFF/ON and relaunch.

## PERFORMANCE: the JXA is too slow for a focus key — compile a Swift binary

The `next-screen.js` above WORKS but `osascript -l JavaScript` cold-starts a whole
JavaScriptCore + AppKit bridge AND walks every window of every visible process on
EACH press → **~1 second per keypress**. That lag is unacceptable for a key you
mash to move focus. The user WILL notice ("incredibly slow for some reason").

Fix: rewrite it as a compiled Swift binary — ~50ms (20x faster), and it ships with
the toolchain (`swiftc` is present if Xcode CLT is installed; check `which swiftc`).
Use CoreGraphics `CGWindowListCopyWindowInfo` for the window list (front-to-back,
with `kCGWindowNumber`/`kCGWindowBounds`/`kCGWindowOwnerPID`/`kCGWindowOwnerName`)
plus AppKit `NSScreen.screens` for display geometry, and the AX API to raise.
Key correctness points learned the hard way:

- Get the REAL frontmost app from `NSWorkspace.shared.frontmostApplication`, NOT
  the first entry of the CG window list — that list is polluted by utility/overlay
  windows (e.g. automation drivers like "Cua Driver", skhd, the WM itself). Keep an
  `ignore` set of those owner-names and filter them out, or "frontmost" resolves to
  a phantom window and the cycle computes the wrong starting screen.
- Raise the SPECIFIC window, not the app's `kAXFocusedWindowAttribute`. An app with
  windows on multiple displays reports ONE focused window; raising it lands you back
  where you were. Match the CG window to its AX window by top-left POSITION (±5px
  via `kAXPositionAttribute`), then `AXUIElementPerformAction(axw, kAXRaiseAction)`
  + set `kAXMainAttribute=true`, then `NSRunningApplication.activate`.
- Compile `swiftc -O -o next-screen next-screen.swift`; point skhd at the binary
  (`/Users/<user>/.herdr/bin/next-screen`) not the .js. Delete the slow .js.

## THE HARD WALL: one app spanning multiple displays breaks "which screen am I on"

Even with the fast native binary, pure screen-cycling has a genuine ceiling that
CGWindowList + AX CANNOT cleanly clear: when ONE app (classically VS Code) has
windows on TWO+ displays simultaneously, "which display is focused" is ambiguous —
both windows share the app's pid, the focused-window position can resolve to either,
and the round-robin gets STUCK bouncing between two of three screens (the third
never reached). Symptom: "it just does between two monitors not the third." This is
not a bug you can fully fix in native code — it's an inherent ambiguity. After
multiple rewrites (round-robin → directional-skip → AX-focused-window-position) it
still bounced. Honest options to offer the user, in order:

1. **yabai** — `yabai -m display --focus next` is ONE built-in command, instant,
   and handles multi-window-spanning-app correctly because it tracks displays not
   app-pids. The real fix. Cost: a one-line SIP partial-disable (display-focus
   actually works WITHOUT disabling SIP on recent yabai, but scripting-addition
   features need it). Do NOT install/SIP-tweak without explicit user OK.
2. Accept "works when each screen has distinct apps, sticks when an app spans
   screens" and document it. Fine for users whose apps don't span displays.
3. Cycle by individual WINDOW (cmd-tab-style, every window in screen order) rather
   than by screen — always advances, never sticks, but it's not strictly "next
   screen."

Don't burn many turns rewriting the native cycler hoping to beat the spanning-app
ambiguity — it's a wall. Surface the yabai option early once you see VS-Code-style
multi-display windows in the CG list (two entries, same pid, different displays).

## Crowded-monitor caveat carries over

Same as WM-reference Trap E: `byDisp[t][0]` picks the first window found on the
target display. If a screen has several windows and the user wants a specific one
(e.g. the terminal), filter `procs`/windows by app name before taking [0]. The
"sort by recency" problem is moot here — System Events has no MRU either — so
prefer-by-app-name or cycle-by-individual-window are the same two options.
