---
name: via-qmk-keyboard-config
description: "Edit a VIA/QMK keyboard's keymap by rewriting its exported .layout.json directly (layers, macros, encoders) instead of clicking the GUI, then reload in usevia.app. Covers the index->physical-key discovery step, layer-switch keycodes (MO/TG/TO/OSM), encoder/knob mapping, and the pattern for binding a knob/key to shell helpers that drive a tool (e.g. herdr workspace cycling). Use when a user wants custom keybinds, layers, macros, or knob behaviour on a VIA-compatible board (Keychron Q-series, GMMK, RK-with-QMK, etc.)."
version: 1.0.0
platforms: [macos, linux, windows]
metadata:
  hermes:
    tags: [keyboard, via, qmk, keymap, macropad, encoder, herdr]
---

# VIA / QMK keyboard configuration

Use this when a user wants to design keybindings, layers, macros, or knob/encoder
behaviour on a **VIA-compatible QMK keyboard**. The fast, reliable path is to edit
the exported `*.layout.json` programmatically and reload it in usevia.app — far less
error-prone than clicking 90 keys in the GUI.

## 0. Confirm it's REAL VIA/QMK first (the #1 trap)

Many boards are advertised "VIA-based" but ship vendor firmware (e.g. stock Royal
Kludge runs "RK Software", NOT VIA). One-shots, tap-dance, layer logic, and encoder
remapping are QMK features. Before designing anything, confirm:

- The user configures via **usevia.app** (or the VIA desktop app) and the board
  actually appears there — that's real VIA/QMK (camp B).
- If they use the vendor's own tool → vendor firmware (camp A), no QMK features.
  They'd need a community QMK port flashed first. Stop and say so; don't promise
  one-shots/tap-dance on vendor firmware.

## 1. The .layout.json shape

A VIA export looks like:
```
{ "name": "...", "vendorProductId": <int>,
  "macros": [ "", "...", ... ],          // index = MACRO(n)
  "layers": [ [ ...keycodes... ], ... ], // one flat array per layer, length = key count
  "encoders": [ [ ["CW","CCW"], ... ] ]  // encoders[encIdx][layerIdx] = [clockwise, counter-cw]
}
```
- Every layer array has the SAME length (e.g. 90 for an RK75 / 75% board). Index
  position == physical key, identically across all layers.
- `macros` is a flat list; `MACRO(2)` in a layer references `macros[2]`.
- `encoders` is per-ENCODER, and each encoder has one `[CW, CCW]` pair PER LAYER.
  A board with one knob still exports the full per-layer list — keep that shape;
  do NOT "fix" it to one entry or you break the knob.

## 2. ALWAYS discover the index->physical-key map first

Never guess which array index is which key. Read Layer 0 (the base layer is plain
QWERTY) and print `index: keycode` for all slots. The base layer's known letters
(KC_Q, KC_A, KC_H...) tell you exactly which index is which physical key. Build a
name->index dict from that, THEN place new keycodes by name. Skipping this step is
how you put a binding on the wrong key.

## 3. Layer-switch keycodes — hold vs toggle vs panic

- `MO(n)` — momentary: layer active only while HELD.
- `TG(n)` — TOGGLE: tap once on, tap again off. Use when the user says "I don't
  want to hold anything." The toggle key itself should be the layer-switch on the
  BASE layer; leave that same physical slot `KC_TRNS` on the target layer so a
  re-tap (which is read on whatever layer is active) flips it back.
- `TO(n)` — switch TO layer n and stay (clears other layers). This is the
  **panic / "always get me back to base" key**: put `TO(0)` on Esc (or any agreed
  key) on EVERY non-base layer so the user can always slam back to default.
- `DF(n)` — set default layer (persists). `OSM(MOD_LCTL)` / `OSM(MOD_LSFT)` —
  one-shot mods: tap, then next key gets the modifier. Great for Ctrl-heavy CLI work.

## 4. Macros that type commands

VIA macro text syntax: plain text is typed verbatim; `{KC_ENT}` sends Enter;
`{KC_LCTL,KC_T}` chords; `{500}` is a 500ms delay. To make a key run a shell
command, the macro is just `the command{KC_ENT}`. CAVEAT: a macro types into
whatever has focus — it is NOT a global hotkey. A command-typing key/knob only
works when a shell/terminal pane is focused.

## 5. Knob/encoder driving a live tool (the herdr pattern)

PREFER THE TOOL'S NATIVE KEYMAP IF IT HAS ONE. Before building shell helpers,
check whether the target app already has built-in keybindings the keyboard can
just fire. **herdr does** — it has a real tmux-style `ctrl+b` prefix keymap baked
into the binary (NOT CLI-only). The cleanest design is a one-tap VIA macro that
sends `{KC_LCTL,KC_B}{KC_H}` — i.e. the prefix chord then the action key. herdr's
TUI grabs that prefix directly, so it works in ANY focused pane with NO shell
helpers, NO skhd, NO sourcing, and NO focus fragility. This is strictly better
than typing helper commands for any tool with a native keymap. Confirm the prefix
and bindings from the binary, don't guess (see `references/herdr-knob-control.md`
for how to extract them and the full default keymap). Map keyboard keys to the
herdr letters they trigger (h/j/k/l pane focus, c new tab, n/p tabs, v/- splits,
x close, z zoom, w picker, etc.) so the layer is mnemonic.

ONLY fall back to shell helpers when the tool has NO native keymap for the action
you want. A macro can't read live state (it just types fixed text), so dynamic
cycling that the native keymap doesn't expose needs small **shell helper
functions** that read live state over the tool's API and act, then bind the knob
to type the helper NAME + Enter. See `references/herdr-knob-control.md` for the
full helper implementation (workspace/agent/pane cycling + rc wiring). The helper
survives non-durable IDs by re-reading them every call.

Structural caveat to flag to the user (applies to the typing-helper fallback,
NOT to the native-prefix approach): typing into the focused pane is fragile —
it collides with vim, mid-running commands, or a busy agent pane. Some users will
reject it outright once they feel it ("the wheel is typing it, not scrolling").
The clean fix is a GLOBAL hotkey via a macOS hotkey daemon (skhd): knob sends an
unused chord -> skhd catches it globally -> runs the helper regardless of focus.
The full working skhd config + the keymap change to send the chord (and the
Accessibility-permission gotcha) are in `references/herdr-knob-control.md` —
ready to copy, not re-derive. Offer this proactively when the user hits the
fragility; for some users it's the only acceptable end state.

## 6. Workflow

1. Confirm real VIA/QMK (step 0).
2. `cp board.layout.json board.layout.json.bak` — always back up before rewriting.
3. Read Layer 0, build the index->key map (step 2).
4. Rewrite layers/macros/encoders in Python; `json.dump(..., indent=2)`.
5. Validate: reload the file, assert layer count, equal lengths, encoder pair
   shapes, and spot-check a few bindings landed on the right indices.
6. Tell the user to reload the JSON in usevia.app (board plugged in) to flash it.

## Pitfalls

- Real VIA/QMK vs vendor firmware — check FIRST (step 0).
- Guessing indices instead of deriving them from Layer 0 — wrong-key bindings.
- "Fixing" the per-layer encoder list down to one entry — breaks the knob.
- Forgetting the user must reload the JSON in usevia.app; editing the file alone
  flashes nothing.
- VIA has TWO different JSON loaders and they are NOT interchangeable. The KEYMAP
  file you edit (`{name, vendorProductId, macros, layers, encoders}`) loads under
  the **Save + Load** tab → Load. The Design tab / "Load Draft Definition" wants a
  KEYBOARD DEFINITION file (`{name, vendorId, productId, matrix, layouts}`) — a
  totally different shape. If the user feeds the keymap into the Design loader they
  get errors like: `must have required property 'layouts' / 'matrix' / 'productId'
  / 'vendorId'` and `must NOT have additional properties`. That exact error set =
  wrong loader, right file. Tell them: Save+Load tab, not Design. (The board's
  definition only matters if VIA can't see the board on its own; the keymap never
  needs those fields.)
- THE FLASH SILENTLY FAILS with `Could not import layout: incorrect number of
  macros`. VIA requires the `macros` array to be EXACTLY the length the board's
  firmware declares (e.g. RK75 = 16), not "at most" that. If you append macros
  past the limit (easy to do when iteratively adding bindings), every import
  bounces and the board keeps its OLD map — so all your "new bindings don't work"
  complaints trace back to a flash that never landed. FIX: cap the macros array at
  the board's slot count (the ORIGINAL exported file tells you the number — count
  its `macros` entries). Prioritise the most-used actions, drop the rest, and for
  simple prefix+key actions remember many can be plain keycodes/OSM (which don't
  consume macro slots) rather than macros. After trimming, RENUMBER every
  `MACRO(n)` reference in the layers to match the new indices. Validate the count
  == board slots before telling the user to flash.
- skhd vs AeroSpace (or two hotkey daemons) EVENT-TAP CONFLICT. If both run and
  both want global hotkeys, they fight for the keyboard event tap and neither
  cleanly grabs the combo — it falls through to the focused app. Telltale symptom:
  a WM chord like Alt+Shift+Left LEAKS INTO THE TERMINAL as a raw ANSI escape such
  as `;10D` (that's `ESC[1;10D`; the `;10` modifier code = Alt+Shift, `D` = Left
  arrow) instead of jumping focus. Diagnose: `pgrep -x skhd` and `pgrep -x
  AeroSpace` both alive + a leaked escape = conflict. Isolate by stopping one
  (`skhd --stop-service; pkill -9 skhd`) and restarting the other clean, then test.
  Keep them on DISJOINT combos (skhd on obscure Hyper chords, AeroSpace on
  Alt+Shift+arrows) and verify the survivor actually has valid Accessibility — a
  reinstall/path-change INVALIDATES a stale grant even though the toggle still
  shows ON (fix: toggle it OFF then ON, then relaunch the app).
- A command/helper-typing key that "does nothing" is almost always the SHELL, not
  the keymap: the helper wasn't sourced in that shell (so the typed name is
  "command not found"), or no shell pane was focused. Verify the keymap typed the
  right text before suspecting the JSON — the keyboard half usually worked.
- WINDOW-MANAGER keys (Alt+Shift+arrows, Alt+J/K, etc. that drive AeroSpace/yabai)
  "doing jackshit" and instead TYPING JUNK LETTERS — classic symptom "my I key does
  a k" — is almost always the WM daemon NOT RUNNING. The keyboard sends the Option
  combo correctly, but with no AeroSpace/yabai/skhd process to grab it, macOS
  receives a raw Option chord and emits a dead-key glyph (Option+K = ˚, Option+J =
  ∆, etc.) or a remapped char. Diagnose: `pgrep -x AeroSpace` (or yabai/skhd) and
  `aerospace list-monitors` (errors with "Can't connect to AeroSpace server" if
  dead). Fix: `open -a AeroSpace`, confirm it's running AND has Accessibility
  permission (it can list monitors via CLI without Accessibility but CANNOT grab
  global hotkeys without it). Do NOT blame the keymap — the keyboard half is fine.
- A "panic" key (`TO(0)` Esc) or any NEW binding "not working" when the user hasn't
  RE-FLASHED since you rewrote the layout = the board is running a STALE flash. The
  on-disk .layout.json has the new bindings; the board does not until usevia.app
  Save+Load → flash. Before debugging any "binding X doesn't work," confirm the
  board was actually flashed with the current file. This is the single most common
  cause of "the thing you just added doesn't work."
- Setting up the macOS WINDOW-MANAGER layer (mouse-free focus jumping across
  monitors) is its own sub-pattern — install AeroSpace floating-by-default,
  bind focus-monitor, map keyboard keys to those chords. Full recipe + the
  "focus the window on the other screen" vs "move the window there" distinction
  in `references/macos-window-manager-layer.md`. BUT if the user REJECTS AeroSpace
  / a tiling WM ("get rid of it", "do not use it", "most minimal thing possible"),
  every script in that reference breaks — they ALL shell out to the `aerospace`\n  binary. The zero-WM end state is a pure-native AppKit + System Events cycler\n  (no AeroSpace, no yabai, no SIP, no install): `references/native-screen-focus-no-wm.md`\n  has the working `next-screen.js` (frontmost=true + AXRaise to actually move\n  focus) + skhd wiring + the cleanup to delete the old aerospace scripts. TWO\n  follow-on lessons now in that reference: (1) the JXA is ~1s/press = too slow for\n  a focus key; rewrite as a compiled Swift binary (`swiftc -O`, ~50ms, 20x faster,\n  uses CGWindowList + NSScreen + AX; filter out utility-window owner-names so\n  \"frontmost\" doesn't resolve to a phantom like an automation driver; raise the\n  SPECIFIC window by AX position match, not the app's kAXFocusedWindow). (2) THE\n  HARD WALL — one app (VS Code) with windows on MULTIPLE displays makes \"which\n  screen am I on\" genuinely ambiguous; the round-robin sticks bouncing between two\n  of three screens and native CGWindowList+AX can't fully fix it. Symptom: \"it only\n  goes between two monitors, not the third.\" Surface yabai (`yabai -m display\n  --focus next`, one command, tracks displays not pids) as the real fix EARLY once\n  you see two same-pid CG windows on different displays — don't burn turns trying\n  to beat the ambiguity in native code.
- AeroSpace "says it swapped but focus didn't actually move" (menu-bar UI updates,
  cursor/input stays put) = `focus-monitor` targeted an EMPTY monitor. If the user
  has all windows piled on one screen, focus-monitor points the indicator at a bare
  screen with no window to focus into. FIRST fix attempt: bind directional WINDOW
  focus `focus --boundaries all-monitors-outer-frame <dir>` — lands on a real window
  in that direction. BUT this STILL leaks "change workspace" at the monitor edges,
  because AeroSpace is fundamentally a virtual-WORKSPACE manager (one workspace per
  monitor) and directional focus traverses that workspace tree; `--boundaries-action
  stop` only stops directional window-focus, not the underlying workspace switch.
  Telltale: user says "when I reach the end monitors it does like a change
  workspace." For a user who explicitly does NOT want workspaces (just "focus the
  live window on the physical monitor in that direction"), AeroSpace is the WRONG
  TOOL — stop fighting its grain. THE CLEAN END STATE: a standalone script that uses
  AeroSpace ONLY as a window-query + focus primitive (`list-windows --monitor N`,
  `focus --window-id <id>`), never its workspace navigation. Order monitors by id
  (left-to-right), step toward the target monitor SKIPPING empty ones, focus the
  first window found, and HARD-EXIT at the edge (no wraparound, no fallback command
  that could trigger workspace movement). Bind the keyboard chord -> skhd -> script.
  Full working script + skhd wiring in `references/macos-window-manager-layer.md`.
  Verify the fix by asserting `list-workspaces --focused` is UNCHANGED after firing
  the script repeatedly into the edge. BUT the directional script ALSO bounces:
  AeroSpace's `--focused` reads are STALE for a beat after a focus change, so
  "read-where-I-am then step one direction" races the lag and produces off-by-one
  (e.g. 1->1->2->3, a monitor unreachable). The genuinely-robust end state is a
  ROUND-ROBIN "next screen" cycler (walk forward, wrapping, to the next non-empty
  monitor) — it can't bounce in place and always lands somewhere real. For the
  common "I just want to swap between screens" ask, SKIP the directional ladder and
  go straight to round-robin. Full `next-screen.sh` + skhd wiring + the escalation
  ladder (focus-monitor -> directional -> directional-script -> round-robin) are in
  `references/macos-window-manager-layer.md` (Trap D). Last gotcha: round-robin reaches
  every SCREEN but `head -1` mis-picks the window on a CROWDED monitor (AeroSpace's
  `list-windows` has no MRU/recency sort), so a buried target app (e.g. the terminal
  among 5 windows) gets skipped — telltale "it sucks at getting to the <terminal>
  monitor." Fix = grep the window list by app-name before head -1, or cycle by
  individual window not by monitor (Trap E). Also: a user's "vertical monitor" / "the
  one with only X" rarely matches AeroSpace's monitor-id — confirm physical layout via
  `system_profiler SPDisplaysDataType` (Rotation: 90 = the vertical panel) before
  trusting either the user's or AeroSpace's mental map.
- When a WM hotkey "still does the BS" even after a config fix, RULE OUT the keyboard
  entirely by testing on the LAPTOP/built-in keyboard. If the bug reproduces on the
  built-in keyboard (which sends plain native chords, none of your QMK config), the
  problem is 100% on the WM/daemon side — stop touching the .layout.json. This single
  test collapses the "is it the board or the config" ambiguity that otherwise makes
  multi-layer setups (board flash + AeroSpace config + skhd config, all able to
  disagree) feel cursed. Also watch for the user mixing PHYSICAL-LAYER keys (RK75
  Layer 2, possibly stale) with RAW hand-pressed chords during testing — they hit
  different code paths sending different combos, producing inconsistent results.
  Pin them to ONE test path.
- For a TERMINAL-HEAVY user, do NOT bind WM hotkeys to Alt+Shift+arrows — terminals
  grab them for text selection and the keypress leaks as `;10D`. Use Ctrl+Cmd+arrows.
  (This is the SAME `;10D` symptom as the daemon-conflict pitfall above, but a
  DIFFERENT cause: there the daemons fought; here the terminal itself claims the
  chord. Distinguish them: if works-in-Finder-but-not-terminal, it's the terminal
  claiming the chord, not a daemon fight.)
- On macOS bash, interactive LOGIN shells read `.bash_profile`, not `.bashrc`.
  Source helper rc lines from `.bash_profile` (or have it source `.bashrc`) or a
  fresh terminal won't load them.
- "My keyboard suddenly died" on a WIRELESS board (RK75 and similar 2.4G/BT
  boards) is almost never a brick — it's the wireless link sleeping/dropping or a
  flat battery. Check what the OS sees: `ioreg -p IOUSB -l | grep -i "USB Product
  Name"` — an RK75 on its dongle shows as "2.4G Receiver", and if no active HID
  keyboard is present the link just dropped. Triage in order: (1) plug in the
  USB-C cable (forces wired mode + charges), (2) check the mode switch (2.4G / BT /
  wired) wasn't knocked, (3) charge if battery dead, (4) re-pair the 2.4G dongle.
  Reassure the user: editing the .layout.json on disk flashes NOTHING and cannot
  drop a wireless link or drain a battery — coincidental timing. A bad flash also
  can't physically kill a board; QK_BOOT + re-flash recovers it. (Real risk:
  flashing OVER a flaky wireless link CAN corrupt — only flash when the board is
  reliably connected, ideally wired.)
