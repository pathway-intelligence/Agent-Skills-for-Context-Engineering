# macOS window-manager layer (mouse-free monitor/window focus)

When a user wants a keyboard layer for macOS window management — especially a
keyboard-only person on a multi-monitor rig — clarify the REAL intent first, then
install the right tool, then map the keyboard layer to the tool's hotkeys.

## Clarify intent FIRST (this changes the whole tool choice)

- "Move the WINDOW between screens" → Rectangle is fine (free, ships sane default
  shortcuts, snap-halves + next/prev-display). Install: `brew install --cask rectangle`.
- "Switch my FOCUS to whatever's already on the other screen, no mouse" → Rectangle
  is the WRONG tool. You want a WM with `focus-monitor` / `focus display`. This is
  the common keyboard-warrior ask and it's weak natively on macOS.

macOS native (`Ctrl+F2`, `Cmd+\``) only cycles windows within one app/Space — it
does NOT cleanly jump focus across monitors. Don't rely on it.

## Recommended tool for focus-jumping: AeroSpace

AeroSpace beats yabai here because it needs NO SIP disabling and `focus-monitor`
works out of the box. Install: `brew install --cask nikitabobko/tap/aerospace`.

CRITICAL: configure it FLOATING-BY-DEFAULT so it does NOT retile/rearrange the
user's existing windows — they only asked for focus hotkeys, not a tiling WM.

`~/.aerospace.toml`:
```toml
start-at-login = true
enable-normalization-flatten-containers = false
enable-normalization-opposite-orientation-for-nested-containers = false

# Float everything by default — AeroSpace won't rearrange windows, just gives hotkeys.
[[on-window-detected]]
check-further-callbacks = false
run = 'layout floating'

[gaps]
inner.horizontal = 0
inner.vertical = 0
outer.left = 0
outer.right = 0
outer.top = 0
outer.bottom = 0

[mode.main.binding]
# DIRECTIONAL FOCUS that crosses monitor boundaries and ALWAYS lands on a real
# window. Use this, NOT bare `focus-monitor`, as the default for the core ask —
# see the two traps below for why. Ctrl+Cmd chords (NOT Alt+Shift) so a terminal
# can't eat them.
ctrl-cmd-left  = 'focus --boundaries all-monitors-outer-frame left'
ctrl-cmd-right = 'focus --boundaries all-monitors-outer-frame right'
ctrl-cmd-up    = 'focus --boundaries all-monitors-outer-frame up'
ctrl-cmd-down  = 'focus --boundaries all-monitors-outer-frame down'
# Hard monitor jump (focuses the screen even if empty) — for when the user
# specifically wants to point at a monitor rather than a window.
ctrl-cmd-j = 'focus-monitor left'
ctrl-cmd-k = 'focus-monitor right'
# Shove the focused window to another monitor (when they DO want to move it).
ctrl-cmd-shift-left  = 'move-node-to-monitor left'
ctrl-cmd-shift-right = 'move-node-to-monitor right'
```

## TWO traps that make focus-jumping "say it worked but do nothing" (both hit in practice)

### Trap A — `focus-monitor` focuses an EMPTY monitor and silently no-ops
`focus-monitor left/right` moves AeroSpace's focused-monitor indicator, but if the
target monitor has no window (common: the user has ALL windows piled on ONE screen
and the others are empty), there's nothing to put keyboard focus INTO. The menu-bar
UI updates and says it swapped, but the cursor/input never moves — feels broken.
Diagnose: `aerospace list-windows --monitor 1/2/3` shows empties. FIX: use
directional WINDOW focus with `focus --boundaries all-monitors-outer-frame <dir>`
instead — it jumps to the actual window in that direction, crossing monitors,
and NEVER targets an empty screen. Verify it lands on a real window:
`aerospace focus --boundaries all-monitors-outer-frame left; aerospace list-windows --focused`.

### Trap B — Alt+Shift+arrows get EATEN by the terminal (the `;10D` leak)
Do NOT bind the WM hotkeys to Alt+Shift+arrows for a terminal-heavy user. Terminals
(Rio, Ghostty, iTerm, herdr panes) grab Alt+Shift+arrow for word/block text
selection, so the keypress never reaches AeroSpace — it leaks into the terminal as a
raw ANSI escape like `;10D` (`ESC[1;10D`). Telltale: works when a NON-terminal app
(Finder/browser) is focused, dead inside the terminal. FIX: bind to Ctrl+Cmd+arrows
(or another chord no terminal claims). Prove the cause without the keyboard:
`osascript -e 'tell application "Finder" to activate'` then synthesize the chord and
watch focus move — if it moves with Finder focused but not in the terminal, it's the
terminal eating it, not AeroSpace.

After writing the config: `open -a AeroSpace`. The server socket errors
("Can't connect to AeroSpace server") until Accessibility is granted —
System Settings → Privacy & Security → Accessibility → AeroSpace ON. AeroSpace can
`list-monitors` via CLI WITHOUT Accessibility, but CANNOT grab global hotkeys
without it. `aerospace list-monitors` confirms it sees the displays once running.

## The keyboard layer — VIA keycodes that fire AeroSpace chords

Put these on a dedicated Mac-nav layer (toggle it via `TG(n)`). Each key sends the
chord AeroSpace listens for. Use Ctrl+Cmd (LCTL+LGUI) NOT Alt+Shift — terminals
eat Alt+Shift+arrows (Trap B above). Use the nested-mod VIA keycode form in the
"Any" field:

```
H -> LCTL(LGUI(KC_LEFT))          focus window LEFT  (directional, crosses monitors)
L -> LCTL(LGUI(KC_RGHT))          focus window RIGHT (directional, crosses monitors)
K -> LCTL(LGUI(KC_UP))            focus window UP
J -> LCTL(LGUI(KC_DOWN))          focus window DOWN
U -> LCTL(LGUI(KC_J))             hard monitor jump left  (focus-monitor)
I -> LCTL(LGUI(KC_K))             hard monitor jump right (focus-monitor)
G -> LCTL(LGUI(LSFT(KC_LEFT)))    move window -> left monitor
; -> LCTL(LGUI(LSFT(KC_RGHT)))    move window -> right monitor
[ -> LCTL(KC_LEFT)               prev Space     (native macOS)
] -> LCTL(KC_RGHT)               next Space     (native macOS)
O -> LCTL(KC_UP)                 Mission Control (native macOS)
Esc -> TO(0)                      panic back to base
```

Knob on this layer: rotate = `LCTL(LGUI(KC_LEFT))` / `LCTL(LGUI(KC_RGHT))` to
sweep window focus left/right across monitors — gorgeous for a multi-monitor
keyboard person, and it lands on real windows (not empty screens).

## #1 failure mode (see SKILL.md pitfalls too)

"The Mac keys do jackshit and my I key types a k" = AeroSpace (or yabai/skhd)
NOT RUNNING. The keyboard sends the Option chord correctly; with no daemon to grab
it, macOS turns the unhandled Option combo into a dead-key glyph / remapped char.
`pgrep -x AeroSpace` → if absent, `open -a AeroSpace` and grant Accessibility.
Also set `start-at-login = true` (and verify it's in Login Items) so it survives
reboots — a freshly-installed AeroSpace that never got launched is the usual cause.

Rectangle and AeroSpace coexist fine — keep Rectangle for quick half-snaps if the
user wants both move-window AND focus-jump capability. (But if the user only wants
focus-jumping, Rectangle is dead weight AND a second event-tap that can fight
AeroSpace — quit it and disable launch-at-login: `osascript -e 'quit app "Rectangle"'`,
remove from Login Items, `defaults write com.knollsoft.Rectangle launchOnLogin -bool false`.)

## Trap C — AeroSpace STILL leaks "change workspace" at the monitor edges (the real end state)

Even `focus --boundaries all-monitors-outer-frame <dir>` (the Trap-A fix) leaks
workspace-switching when you hit the EDGE monitor, because AeroSpace is fundamentally
a virtual-WORKSPACE manager (one workspace per monitor) and directional focus walks
that workspace tree. `--boundaries-action stop` only stops the directional
window-focus step, not the underlying workspace switch. Telltale: "when I reach the
end monitors it does like a change workspace." For a user who explicitly does NOT
want workspaces — they just want "focus the live window on the physical monitor in
that direction" — STOP fighting AeroSpace's grain. It's the wrong primitive.

THE CLEAN END STATE: a standalone script that uses AeroSpace ONLY as a window-query
+ focus tool (`list-windows --monitor N`, `focus --window-id`), never its workspace
navigation. The keyboard chord → skhd → script. This can NEVER leak workspace
movement because it never calls a workspace command.

`~/.herdr/bin/focus-monitor-window.sh` (chmod +x):
```bash
#!/usr/bin/env bash
# Focus the active window on the physical monitor in a direction. No workspace
# concept. Hard stop at edges. Usage: focus-monitor-window.sh <left|right>
AS=/opt/homebrew/bin/aerospace
dir="$1"; [ "$dir" = "left" ] || [ "$dir" = "right" ] || exit 0
# AeroSpace numbers monitors left-to-right by physical position on most setups.
mons=($($AS list-monitors --format '%{monitor-id}' 2>/dev/null | sort -n))
n=${#mons[@]}; [ "$n" -lt 2 ] && exit 0
cur=$($AS list-monitors --focused --format '%{monitor-id}' 2>/dev/null | head -1)
idx=-1; for i in "${!mons[@]}"; do [ "${mons[$i]}" = "$cur" ] && idx=$i && break; done
[ "$idx" -lt 0 ] && exit 0
step=1; [ "$dir" = "left" ] && step=-1
t=$(( idx + step ))
while [ "$t" -ge 0 ] && [ "$t" -lt "$n" ]; do          # skip EMPTY monitors, keep going
  win=$($AS list-windows --monitor "${mons[$t]}" --format '%{window-id}' 2>/dev/null | head -1)
  if [ -n "$win" ]; then $AS focus --window-id "$win" 2>/dev/null; exit 0; fi
  t=$(( t + step ))
done
exit 0   # reached the edge with nothing to focus -> DO NOTHING. No workspace change. ever.
```
(Optional: order by true physical X via a Quartz/`CGDisplayBounds` python helper if
monitor-id order doesn't match the desk layout; the id-sort fallback works on most
setups. Verify physical L→R order with the user if left/right feels swapped.)

`~/.skhdrc` — route the keyboard chord to the script, and REMOVE AeroSpace's own
ctrl-cmd directional focus binds from `~/.aerospace.toml` so they stop leaking:
```
ctrl + cmd - left  : /Users/<user>/.herdr/bin/focus-monitor-window.sh left
ctrl + cmd - right : /Users/<user>/.herdr/bin/focus-monitor-window.sh right
```
The keyboard's Layer 2 H/L already send `LCTL(LGUI(KC_LEFT/RGHT))` (Ctrl+Cmd+arrows),
which now route through skhd to the script — so the physical keys and a hand-pressed
chord do the SAME thing. Verify the fix: fire the script repeatedly into the edge and
assert `aerospace list-workspaces --focused` is UNCHANGED.

## Trap D — the directional script ALSO bounces (stale focus reads) → use round-robin

Even the Trap-C directional script can fail: AeroSpace's `list-monitors --focused`
and `list-windows --focused` return STALE values for a beat right after a focus
change. So a "read where I am → step one in a direction → focus there" script races
that lagging read and produces off-by-one bouncing — e.g. starting on monitor 1,
pressing right yields 1→(stays)1→2→3 instead of 1→2→3, and one monitor ends up
unreachable. Reading the focused WINDOW's monitor instead of the focused monitor
does NOT fix it (same lag). Rapid repeated calls expose it worst.

THE FIX that sidesteps the race entirely: don't do directional at all — do
ROUND-ROBIN "next screen." It still reads the current monitor, but it walks FORWARD
(wrapping) to the next NON-EMPTY monitor and focuses it, so a stale read just means
"advance from a slightly-off starting point" — it always lands somewhere real and
never bounces in place. For a user whose whole ask is "just swap between screens"
(no left/right semantics needed), this is both simpler AND more robust. ASK what
they actually need: many users want the simplest possible thing, not directional
sophistication — bind ONE key (or both arrows) to "cycle to next screen."

`~/.herdr/bin/next-screen.sh` (chmod +x) — the robust, verified end state:
```bash
#!/usr/bin/env bash
# Focus the window on the NEXT physical monitor, round-robin, wrapping. No
# direction, no edge logic, no off-by-one. Skips empty monitors.
AS=/opt/homebrew/bin/aerospace
mons=($($AS list-monitors --format '%{monitor-id}' 2>/dev/null | sort -n))
n=${#mons[@]}; [ "$n" -lt 2 ] && exit 0
cur=$($AS list-windows --focused --format '%{monitor-id}' 2>/dev/null | head -1)
idx=0; for i in "${!mons[@]}"; do [ "${mons[$i]}" = "$cur" ] && idx=$i && break; done
for step in $(seq 1 "$n"); do                 # walk forward, wrapping
  t=$(( (idx + step) % n ))
  win=$($AS list-windows --monitor "${mons[$t]}" --format '%{window-id}' 2>/dev/null | head -1)
  if [ -n "$win" ]; then $AS focus --window-id "$win" 2>/dev/null; exit 0; fi
done
exit 0
```
`~/.skhdrc` (both arrows → next, since it just cycles):
```
ctrl + cmd - right : /Users/<user>/.herdr/bin/next-screen.sh
ctrl + cmd - left  : /Users/<user>/.herdr/bin/next-screen.sh
```
Verify: focus monitor 1, fire the script N times, assert it visits 1→2→3→1→2→…
cleanly (it survives the 0.4s-apart rapid-fire test that exposes the directional
script's bounce).

GUIDANCE LADDER for the macOS focus ask (escalate only as needed — don't open with
the heaviest): bare `focus-monitor` (Trap A) → directional `focus --boundaries`
(Trap C) → standalone directional script (Trap D) → round-robin `next-screen.sh`.
The round-robin is the most robust; if the user's need is just "swap screens,"
JUMP STRAIGHT TO IT rather than walking the whole ladder and burning their time.

## Trap E — crowded monitor: round-robin reaches the SCREEN but lands on the WRONG window

`head -1` on `list-windows --monitor N` always grabs the FIRST window AeroSpace
lists for that monitor — and AeroSpace's `list-windows` has NO recency / MRU /
focus-history sort (confirmed: no `--sort`, no `--mru`, no `focus --mru`). So when a
monitor has several windows (e.g. 5 windows piled on one screen), the cycle reaches
that monitor but reliably focuses the same first window (often a duplicate-heavy app
like 3× VS Code) and SKIPS the one the user actually wants (e.g. their terminal
buried in the list). Telltale: "it sucks at getting to the Ghostty/terminal monitor"
even though that monitor isn't empty. Single-window monitors are always reached
correctly; only crowded ones mis-pick. Options, simplest first:
- If the user mostly runs ONE window per screen, `head -1` is fine — ship it.
- To prefer a specific app on a crowded screen, filter the window list by app-name
  before `head -1` (e.g. prefer the terminal): `list-windows --monitor N --format
  '%{window-id} %{app-name}' | grep -i ghostty | head -1`, falling back to plain
  head -1 if no match.
- To hit EVERY window, cycle by individual window across all monitors (in monitor
  order) instead of by monitor — every window including the buried one gets a turn.
Ask which behavior they want; don't assume. Don't over-engineer a JXA/AppKit
window-raise approach — it's fragile (the System Events AXRaise/activate dance is
unreliable); keeping AeroSpace as the dumb `focus --window-id` primitive is simpler
and works.

## Diagnostic: "vertical monitor" / physical layout vs AeroSpace's monitor model

When a user describes a monitor by physical trait ("the vertical one", "the one with
only Ghostty") it may NOT match AeroSpace's monitor-id or window assignment. Get
ground truth from CoreGraphics, not AeroSpace: `system_profiler SPDisplaysDataType`
shows each display's `Resolution` and `Rotation: 90` (a rotated/vertical panel reads
e.g. 2160x3840 native, "UI Looks like 1080x1920"). This reveals WHICH physical screen
is vertical (it's often NOT the one the user assumes). Cross-check against
`aerospace list-windows --all --format '%{window-id} | mon %{monitor-id} | %{app-name}'`
— if AeroSpace says all windows are on one monitor but the user insists they're
spread out, the user's mental map and AeroSpace's model have diverged (windows moved,
or they mean a different screen). Pin the real physical L→R order with the user before
tuning left/right semantics.

## Debugging discipline for multi-layer setups (board + AeroSpace + skhd)

Three configs can disagree (the board's flash, ~/.aerospace.toml, ~/.skhdrc), which
makes bugs feel cursed. Two moves cut through it:
1. RULE OUT THE KEYBOARD: test the chord on the LAPTOP/built-in keyboard. If the bug
   reproduces there (built-in sends plain native chords, zero QMK config), the problem
   is 100% WM/daemon-side — stop editing the .layout.json.
2. PIN ONE TEST PATH: don't let the user mix physical-layer keys (possibly stale flash)
   with raw hand-pressed chords — they send different combos down different paths and
   produce inconsistent results that look like flakiness.
