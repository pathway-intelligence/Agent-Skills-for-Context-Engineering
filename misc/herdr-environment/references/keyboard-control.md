# Driving HERDR from a VIA/QMK keyboard

The user runs an RK75 (Royal Kludge) flashed to real QMK/VIA and configures it via
usevia.app (WebHID GUI — there is no text config to SSH-edit; the board must be
plugged in and talking to the app). Stock RK firmware is RK's own proprietary tool
and does NOT support one-shots / tap-dance / encoder layers — only a real QMK/VIA
flash does. Confirm which firmware the board runs before promising QMK features.

## Core idea — keyboard as a HERDR remote control

HERDR has NO fixed keyboard prefix (unlike tmux's Ctrl+B). It is driven entirely by
the `herdr` CLI binary over the unix socket. So the right design is NOT "map keys to
herdr keystrokes" — it's map keys to VIA MACROS that type a `herdr ...` command + Enter.
The keyboard becomes a remote control for the running instance.

LIMITATION to state up front: VIA macros type text into whatever is focused, so a
herdr-command macro only fires correctly when a SHELL pane is focused. It is "type
this command and hit Enter," not a global OS hotkey. For true global hotkeys you need
an OS-side layer (skhd / window manager), separate from the keyboard macro.

## Critical pitfall — HERDR ids are NOT durable

The herdr skill states ids compact when things close (`1:2` -> shifts after a close).
A macro that hardcodes a tab/pane id (e.g. `herdr tab focus 1:2`) ROTS the moment a
tab closes. Two honest options for knob/encoder tab-cycling — present both, don't
silently pick:
  A) Knob = dumb terminal scrollback (PageUp/PageDown). Bulletproof, no herdr dep.
  B) Knob = smart tab cycle via a small shell helper (`herdr-tab-next`/`-prev`) that
     reads the live tab list and focuses the next dynamically. Macro just types the
     helper name + Enter. Survives closes; user maintains a ~10-line shell function.

Same choice applies to hjkl pane-focus: static command-typers vs. directional
`herdr-focus-left/down/up/right` shell helpers.

## VIA keycode quick-reference (usevia.app)

Layer keys:    MO(n) hold-momentary, TG(n) toggle, OSL(n) one-shot layer
One-shot mods: OSM(MOD_LCTL), OSM(MOD_LSFT)  (tap-then-key; great for Ctrl-heavy herdr/shell)
Nested combos: LCTL(LALT(KC_LEFT)), LCTL(LALT(LGUI(KC_RGHT)))  — paste into the "Any"/Special field
Encoders:      configured under the Encoders tab, PER LAYER (rotate CW/CCW + press)
Reclaim CAPS LOCK as a layer key — it's wasted real estate; MO(layer) is ideal there.

## macOS window management (the "default is ass" fix)

Native macOS window management is weak; the useful moves need a helper app.
Recommended: Rectangle (free, open-source) — `brew install --cask rectangle`, then
launch and grant Accessibility in System Settings > Privacy & Security > Accessibility
(the agent CANNOT click that grant dialog — tell the user to flip it by hand).
yabai+skhd is the tiling power option but needs partial SIP disable + config; overkill
for a "spice it up" request.

Rectangle default shortcuts to map keyboard layer keys onto:
  Left/Right half   Ctrl+Option+Left / Right    -> LCTL(LALT(KC_LEFT)) / (KC_RGHT)
  Maximize          Ctrl+Option+Return          -> LCTL(LALT(KC_ENT))
  Next/Prev display Ctrl+Option+Cmd+Right/Left  -> LCTL(LALT(LGUI(KC_RGHT))) / (KC_LEFT)  <- triple-monitor money keys
  Center            Ctrl+Option+C               -> LCTL(LALT(KC_C))
Native Spaces / Mission Control (no app needed):
  Mission Control   Ctrl+Up                     -> LCTL(KC_UP)
  Prev/Next Space   Ctrl+Left / Right           -> LCTL(KC_LEFT) / (KC_RGHT)

## Suggested layer layout

L0 BASE:  CAPS -> MO(1) herdr layer; RAlt -> TG(2) mac-nav OR OSM(MOD_LCTL);
          knob = volume / mute.
L1 HERDR: right-hand command pad of macros (`herdr workspace list`, `tab list`,
          `pane split`, `pane read`, etc.); one-shot mods on home keys; knob per
          option A/B above.
L2 MACNAV: Rectangle combos (hjkl = display moves / half-snaps), Spaces nav,
          knob = cycle Spaces / Mission Control.
