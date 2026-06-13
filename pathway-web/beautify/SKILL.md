---
name: beautify
description: Use when the user wants to make an existing Pathway page beautiful — restyle it to the warm Pathway house style (cream canvas, charcoal ink, sage accent, pill geometry, DM Sans / Yellix, airy spacing) WITHOUT changing its layout, structure, data, or logic. Triggers include "beautify this page", "make this page look good", "apply the new design to X", "restyle X to match the design system", "make X match the mock". Restyle in place only.
license: MIT
allowed-tools: Bash, Read, Edit, Write, Grep, Glob
---

# /beautify — apply the Pathway house style to an existing page

Make an existing page beautiful by restyling it to the Pathway warm house style. This skill is **derived from `frontend-design`** — it inherits that skill's craft and its anti-AI-slop rigor — but it deliberately **rejects `frontend-design`'s per-page novelty**. Pathway wants ONE cohesive house style. Every page must look like the same product, matching `Design.md` and the reference mock.

## The one rule: restyle in place

**You change appearance, never structure.** Preserve the page's layout, component composition, data fetching, state, props, logic, and functionality exactly. You only touch:

- **Palette** — swap to the warm tokens (cream/charcoal/sage).
- **Typography** — DM Sans body + section headings, Yellix for the `<h1>` and big stat numbers.
- **Geometry** — pill interactive elements, `rounded-2xl` cards.
- **Spacing & air** — generous padding, varied rhythm, breathing room.
- **Surface treatment** — borders over shadows, tinted containers, mint hovers.
- **Motion** — the one orchestrated page-load reveal + micro-interactions (see Motion recipe).

If a beautiful result seems to *require* restructuring (re-ordering sections, merging components, adding floating bars, changing the data shape) — **stop and ask the user first.** Do not restructure unilaterally.

Light mode only. Pathway has dropped dark mode — do not add or preserve `.dark` variants.

## Sources of truth (read these first, every time)

1. **`Design.md`** at the repo root — the full system: tokens, typography rules, component treatments, forbidden list.
2. **`reference/purchases-summary.html`** (in this skill's directory) — the canonical visual embodiment. Render it and LOOK at it; don't work from memory:

```bash
REF="<repo-root>/.claude/skills/beautify/reference"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$CHROME" --headless --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=1440,1620 --virtual-time-budget=4000 \
  --screenshot="$REF/_check.png" "file://$REF/purchases-summary.html"
# then Read _check.png. --virtual-time-budget lets the entrance animation finish.
```

## Token cheat-sheet

Don't re-derive these mid-task. **Use the raw hex below for now** — `globals.css` still maps the semantic tokens (`bg-background`, `text-muted-foreground`, …) to the OLD cold values, has no `--sage`/mint token, and maps `font-display` to Newsreader (not Yellix — use `[font-family:var(--font-yellix)]` or an inline style). Switch to semantic tokens only after the adoption PR retunes `:root`.

| Token | Hex | Use |
|---|---|---|
| canvas | `#F5F3F0` | page background |
| surface | `#FBFAF8` | cards |
| surface-tint | `#EEF3EF` | featured containers, total rows, entity badges |
| ink | `#2D2A26` | body text |
| ink-max | `#1F1D1A` | headings, key values |
| muted | `#8A8175` | labels, secondary |
| muted-soft | `#A8A093` | tertiary, column heads |
| green-deep | `#1B4332` | primary buttons, active nav, emphasis |
| sage | `#4A7C59` | chart lines, icons, links |
| celadon | `#B8CFBC` | share bars, count badges, avatars |
| mint | `#E6F3E6` | hovers, good-delta pills, soft fills |
| border | `#E7E3DD` | card/table frames |
| border-soft | `#EFEBE4` | inner row dividers |
| amber bg/ink | `#FBF1DE` / `#9A6B16` | needs-attention deltas & banners |

Radii: pills (`rounded-full`) for everything interactive · `20px` cards · `14px` inner. Shadows: none at rest; `0 2px 8px rgba(45,42,38,0.05)` hover lift; `0 12px 34px rgba(45,42,38,0.10)` floating only.

## Reference pattern index

The mock demonstrates every house pattern. When restyling a component, find its counterpart and copy the treatment:

| Pattern | Where in the mock |
|---|---|
| Pill top-nav + sidebar (active = solid deep-green pill, celadon count badges) | `.topnav`, `.side-item` |
| Page header (Yellix h1 + muted subtitle + ghost pill button) | `.page-head` |
| Filter chips (sage icon · muted label · bold value · chevron) | `.chip` |
| Segmented control for view switches | `.segmented` |
| Stat card (muted label, Yellix tabular number, delta pill + muted note, hover lift) | `.stat`, `.delta-pill` |
| Delta semantics (good = mint/green-deep, attention = amber, neutral = muted note) | `.delta-good`, `.delta-warn` |
| Patty insight card (tinted container, celadon avatar, sage kicker, "Ask Patty →") | `.patty-card` |
| Airy table (entity badges, tabular nums, celadon share bars, mint row hover, chevron slide, tinted total row) | `.table-card` |
| Featured/chart container (tinted, not plain card) | `.trend-card` |
| Smooth sage area chart (gradient fill, dashed warm gridlines, point dots, deep-green "now" pill) | `.chart-svg` |
| Orchestrated page-load reveal | `.rise` + `.d1–.d8` |

## Motion recipe

One well-orchestrated page load beats scattered micro-animations:

- Each major block gets a single fade-up: `opacity 0→1`, `translateY(10px)→0`, `0.55s cubic-bezier(0.22,1,0.36,1)`, staggered ~70–100ms top-to-bottom.
- Micro-interactions: `.15s ease` hovers; stat-card lift `translateY(-3px)` + soft shadow; row-hover chevron slides `translateX(3px)` to sage; link arrows nudge on hover.
- Transform/opacity only. No bounce, no layout-property animation. Always honor `prefers-reduced-motion: reduce`.

## Process

Create a TodoWrite item per step.

1. **Read the sources of truth** — `Design.md` and the rendered reference mock.
2. **Read the target page top to bottom** — the `page.jsx` wrapper AND the component(s) it renders. Understand the structure you must preserve.
3. **Audit for cold overrides** before styling. Fast scan:
   ```bash
   grep -nE 'text-gray-|bg-gray-|bg-white|max-w-7xl|font-serif|bg-gradient|shadow-(sm|md|lg)' <target files>
   ```
   Strip pure-white backgrounds, untinted grays, Geist/serif classes, width constraints, resting shadows, decorative gradients.
4. **Apply the house style component by component**, copying treatments from the pattern index. Use the raw-hex utilities from the cheat-sheet (page-scoped, no blast radius). Once the adoption PR retunes `:root`, migrate to the semantic tokens (`bg-background`, `text-foreground`, `text-muted-foreground`, `border-border`, `bg-primary`, `bg-secondary`, `bg-accent`) so styling becomes token-driven.
5. **Add the page-load reveal** per the Motion recipe (one stagger, top to bottom).
6. **Preserve all functionality.** No logic, fetch, state, or handler changes. If you removed a class, make sure you didn't remove behavior.
7. **Verify visually — evidence, not vibes.** `cd my-app && npm run dev`, screenshot the page, Read the screenshot next to the reference render. Compare: palette warmth, pill geometry, type (Yellix only on h1 + stat numbers), air, hover states. Fix mismatches. Then `npm run lint`.
8. **Report** what changed (appearance only) with the before/after screenshots.

## Anti-slop guardrails (inherited from frontend-design)

Even within one house style, hold the quality bar:
- No pure black/white, no untinted grays, no neon, no decorative gradients, no glassmorphism, no gradient text on metrics.
- No identical-card monotony — use varied rhythm and the tinted-container pattern for emphasis.
- No "big icon with rounded corners above every heading."
- No sparklines as decoration — charts earn their place or don't exist.
- Hierarchy is real — not every button is primary; ghost and text styles exist.
- Empty states teach, never say "No data".
- **Yellix discipline**: display face, 400 weight only — it dies at heading/body sizes. `<h1>` and big stat numbers ONLY. Section headings are DM Sans 700.

The test: the page should look like it belongs in the reference mock — same product, same care — not like a generic admin template and not like a different page got its own art direction.

## When NOT to restructure (ask instead)

If you find yourself wanting to: reorder or merge sections, change what data is shown, add/remove a component (including adding a Patty's Take card where none exists), introduce a floating action bar, or alter the information architecture — that is out of scope for `beautify`. Surface the idea to the user as a question and wait. `beautify` makes the existing page beautiful; it does not redesign the page.
