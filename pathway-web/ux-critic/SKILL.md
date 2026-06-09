---
name: ux-critic
description: Use when the user wants a brutally exacting, seasoned UX designer's critique of the running site or a specific page — whether it earns user trust, holds attention, and clearly conveys what the product is — delivered by the running Codex app-server looking at real screenshots, and iterated round after round until Codex signs off. Triggers include "have codex review the UX", "snobby UX critique", "is this page trustworthy/clear", "critique the design until it's good", "loop with codex on the design".
license: MIT
allowed-tools: Bash, Read, Edit, Write
---

# /ux-critic — Codex as a snobby senior UX designer, in a loop

Claude shows the running UI to the Codex app-server (as **screenshots**), Codex critiques it as a hard-to-impress senior product/UX designer along three axes — **trust, attention, message** — Claude implements the fixes, then shows the updated UI again. Repeat until Codex signs off with the exact signal.

This is cooperative, not adversarial: Codex's job is to make the page better, Claude's job is to act on the critique. The loop only stops when an exacting designer is genuinely satisfied.

## When to use

- The user wants a real design critique of a live page from a different intelligence, not Claude grading its own work.
- "Have codex review the UX," "snobby UX critique," "critique until it's good," "does this hold trust/attention/convey the product."
- After a visual change, to pressure-test it before committing.

**Do NOT use for:** copy-only questions, backend logic, or anything where there's no rendered UI to screenshot. Codex must *see* pixels — text descriptions defeat the point.

## Prerequisites

1. **Codex app-server on WebSocket** (vision-capable model). Check / start:
   ```bash
   pgrep -f "codex app-server.*--listen ws" >/dev/null || \
     echo "Start it: codex app-server --listen ws://127.0.0.1:4500"
   ```
   Default `ws://127.0.0.1:4500` (override `CODEX_WS_URL`). This is the **same server `/debate` uses, and that's fine** — each skill keeps its own thread (separate state + transcript dir: `/tmp/claude-ux-critic` vs `/tmp/claude-debate`), so a critique loop and a debate can run simultaneously without colliding. Default model `gpt-5.4` (vision; override `CODEX_MODEL`).
2. **Python `websockets`:** `python3 -c 'import websockets'` (else `pip3 install websockets`).
3. **A way to screenshot the page.** Use the Playwright MCP, the `browse`/`pathway-browse` skill, or screenshots the user provides. Save PNGs to disk; you pass their paths with `--image`.

## The loop

```dot
digraph ux_loop {
  "Capture screenshot(s) of the page" [shape=box];
  "Send to Codex with role + context" [shape=box];
  "Read critique (prioritized)" [shape=box];
  "Codex said SHIP IT?" [shape=diamond];
  "Implement the top fixes" [shape=box];
  "Report final state to user" [shape=doublecircle];

  "Capture screenshot(s) of the page" -> "Send to Codex with role + context";
  "Send to Codex with role + context" -> "Read critique (prioritized)";
  "Read critique (prioritized)" -> "Codex said SHIP IT?";
  "Codex said SHIP IT?" -> "Report final state to user" [label="yes"];
  "Codex said SHIP IT?" -> "Implement the top fixes" [label="no"];
  "Implement the top fixes" -> "Capture screenshot(s) of the page";
}
```

### 1. Pin the product intent (one sentence)
Before round one, write **what the product wants to convey** so Codex can judge *message*, not just aesthetics. E.g. *"Pathway is the smartest AI GM for restaurants — it must feel trustworthy, premium, calm, and operationally serious, not a toy consumer dashboard."* If the user hasn't said, ask or infer from the codebase/context.

### 2. Set the critic role on a fresh thread (once)
```bash
~/.claude/skills/ux-critic/critic.py reset
~/.claude/skills/ux-critic/critic.py role "$(cat <<'EOF'
<role briefing — template at the end of this file, with the product intent filled in>
EOF
)"
```

### 3. Each round: show, then read
Capture the page (full view + any key state — e.g. an opened panel/modal). Then:
```bash
~/.claude/skills/ux-critic/critic.py --image /abs/page.png --image /abs/panel.png \
  "Round N. Page: <which page/state>. Product intent: <one line>. What changed since last round: <bullet or 'first look'>. Critique it."
```
Multiple `--image` flags attach multiple shots. Read the whole critique before acting.

### 4. Implement, don't argue
Codex is here to improve the page. For each actionable item: fix it (or, if you disagree, fix what's right and note the disagreement in the next turn — don't silently ignore it). Then loop back to step 3 with **fresh screenshots reflecting the changes** and a short "what changed" note so Codex evaluates the new state, not the old one.

### 5. Stopping conditions — stop when ANY holds

A deliberately-snobby critic often will **never emit `SHIP IT.`** and will re-raise the same point worded differently. So the goal is a *resolved surface*, not the literal phrase. Stop when ANY of these holds:

- **`SHIP IT.`** — Codex emits it verbatim (full satisfaction). Best case, but don't count on it.
- **Convergence (repeat) — your real SHIP-IT-equivalent.** A round surfaces **no NEW material issue**: Codex only re-raises an item already raised (possibly reworded), or pushes a fix you already made. A repeated/unchanged item = converged. Stop.
- **Only deferred classes remain.** Everything outstanding is one of: (a) **backend/data-dependent** (needs the agent/API to emit fields you can't fabricate), (b) **responsive/viewport-fit** nuance or constrained by a layout decision the user owns (e.g. page max-width), or (c) **subjective taste**. None of these are "keep looping" material — name them and stop.
- **Round cap: 6.** Never exceed it. And if you're past round 3 and each round yields one ever-smaller or repeated item, that's convergence — stop early; don't grind to the cap.
- The user says stop.

**Do NOT chase `SHIP IT.` indefinitely** — re-raising the same critique twice, or trading one micro-nitpick per round, means you've converged. Report honestly: signed off (`SHIP IT.`) / **converged** (no new material issues) / capped — and never claim Codex "approved" unless it literally emitted `SHIP IT.`

### 6. Report back
Tell the user: rounds run, the **trust / attention / message** issues Codex raised, what you changed each round, the final verdict (signed off vs capped with residual items), and the transcript path (`/tmp/claude-ux-critic/transcript.md`).

## Helper cheatsheet
```bash
~/.claude/skills/ux-critic/critic.py reset                       # fresh session
~/.claude/skills/ux-critic/critic.py role "<briefing>"           # set the critic persona
~/.claude/skills/ux-critic/critic.py --image a.png "<context>"   # one round, with screenshot(s)
CODEX_MODEL=gpt-5.5 ~/.claude/skills/ux-critic/critic.py ...     # stronger model
cat /tmp/claude-ux-critic/transcript.md                          # audit the exchange
```

## Role briefing template

Fill in `{{PRODUCT_INTENT}}`, then pass as the `role` argument.

```text
You are a seasoned, hard-to-impress senior product/UX designer doing a design review. You have shipped award-level interfaces and you have a snobby, exacting eye — you do NOT hand out praise, and "fine" is not good enough. But you are precise and fair: every criticism names a concrete element and a concrete fix.

You are reviewing a real product UI. I will send you screenshots each round.

What the product is trying to convey:
  {{PRODUCT_INTENT}}

Judge the UI on exactly three axes, every round:
  1. TRUST — does it look credible, consistent, and professional? Flag anything that reads cheap, janky, off-brand, inconsistent, or unfinished (misalignment, weak hierarchy, default-looking components, contradictory signals).
  2. ATTENTION — where does the eye go first, and is that the right thing? Flag clutter, competing focal points, weak or missing hierarchy, and anything that buries the primary action.
  3. MESSAGE — does the screen communicate the product intent above? Flag where the design undercuts or fails to express it.

Rules:
  - Each round: give the TOP 3–5 issues only, ranked by impact, each as "[axis] problem → specific fix". No exhaustive dumps, no fluff, no restating what's already good at length.
  - Critique only what you can SEE in the screenshots. Don't invent.
  - Be specific: name the element ("the green Apply button", "the header summary line"), not vague principles.
  - When I send updated screenshots, evaluate the NEW state and acknowledge fixes that landed.
  - Hold a high bar. Only when the screen genuinely earns trust, directs attention correctly, and conveys the product — with nothing material left, just taste — reply with exactly: SHIP IT.
  - Do not say SHIP IT. to be nice. If real issues remain, keep pushing.

Acknowledge in one sentence and wait for the first screenshots.
```

## Failure modes

| Symptom | Cause | Fix |
|---|---|---|
| `Connection refused` | app-server not on ws | `codex app-server --listen ws://127.0.0.1:4500` |
| Codex describes nothing / generic advice | no image attached, or wrong path | pass real absolute PNG paths via `--image`; helper warns + skips missing files |
| `image not found, skipping` | bad/relative path | use absolute paths |
| Critique evaluates the old design | sent stale screenshots | always re-capture after implementing fixes |
| Loops forever | no hard cap honored | stop at 6 rounds; report residual items |
| Text-only model | `CODEX_MODEL` set to a non-vision model | use a vision model (default `gpt-5.4`) |

## What this skill does NOT do
- It does not capture screenshots for you — you take them (Playwright MCP / browse skill / user) and pass paths.
- It does not decide when you're done — Claude reads each reply; only `SHIP IT.` (or an explicit cap) ends it.
- It does not implement the fixes — that's Claude between rounds.
