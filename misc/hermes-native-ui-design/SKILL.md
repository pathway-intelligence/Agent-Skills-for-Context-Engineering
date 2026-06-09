---
name: hermes-native-ui-design
description: "Use when designing or building dark, operational, Hermes-inspired UIs: restrained dashboard layouts, cream-on-deep-teal palettes, quiet cards, status boards, and polished internal tools that feel premium without looking flashy. For Pathway marketing/landing pages, read references/pathway-editorial-landing-pages.md."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [ui-design, dashboard, dark-theme, internal-tools, design-system, frontend]
    related_skills: [hermes-dashboard-plugin-design, popular-web-designs, sketch, claude-design]
---

# Hermes-Native UI Design

## Overview

Use this skill to build interfaces in the same family as the Hermes dashboard: dark, restrained, operational, text-forward, and premium without becoming glossy SaaS sludge.

This is not just “dark mode.” The look is a control-room aesthetic:

- deep teal / near-black canvas
- warm cream foreground
- low-contrast card surfaces
- thin borders
- subtle inset highlights
- compact metric tiles
- mono labels and numbers
- tiny status lights
- sparse accent color
- Hermes-style atmospheric backdrop: barely-visible filler image, warm vignette, and fine SVG noise grain
- subtle editorial/display font texture paired with a precise mono for labels and numbers

The UI should feel like it belongs to a serious operator. Quiet confidence. No carnival.

## When to Use

Use this when the user asks for:

- A dashboard UI
- An internal tool
- An agent/control-room interface
- A status board
- A monitoring page
- A fleet/service/admin panel
- A dark premium UI “like Hermes”
- A compact operational screen that should look refined, not flashy
- HTML/CSS mockups, React components, plugin UI, or frontend pages in this vibe

Don't use this when the user wants:

- Bright consumer marketing pages
- Playful mobile apps
- E-commerce storefronts
- Apple-clean white SaaS
- Cyberpunk/neon gaming UI
- Heavy glassmorphism
- Bubbly gradients and oversized cards

## Core Design Principles

### 1. Operator-first, not presentation-first

Every visual choice should help the operator scan state quickly:

- What is online?
- What needs attention?
- What can I click?
- What changed recently?
- Where is the config/source of truth?

Do not bury the work behind decorative animation or huge empty hero sections.

Good:

```text
PATHWAY
Agent Fleet
A compact fleet view for Patrick, Patricia, Patty, and the rest.
[Refresh status] Auto-refreshes every 15s

2 online | 2 wired | 5 total
```

Bad:

```text
WELCOME TO THE FUTURE OF AGENT ORCHESTRATION
Revolutionizing operational intelligence through next-generation AI dashboards
```

Bloody nonsense. Keep it sharp.

### 2. Quiet premium beats loud impressive

The successful look comes from restraint:

- thin 1px borders
- small radii
- muted text hierarchy
- 2px accent bars
- subtle surface differences
- compact type scale

Avoid:

- giant shadows
- full-screen radial gradients
- neon glows
- glass cards everywhere
- huge 28px radii
- marketing copy
- animated sparkles

### 3. Accent color is seasoning, not soup

Each important item can have one accent treatment:

- a thin left border
- a small status dot
- an avatar border
- a metric color

Do not apply accent to every text, border, glow, icon, button, and background at once. That’s not design. That’s a kitchen fire.

## Palette

Base palette:

```css
:root {
  --ui-bg: #041c1c;
  --ui-bg-2: #062424;
  --ui-fg: #ffe6cb;
  --ui-muted: rgba(255, 230, 203, 0.72);
  --ui-tertiary: rgba(255, 230, 203, 0.52);
  --ui-border: rgba(255, 230, 203, 0.14);
  --ui-card: color-mix(in srgb, #ffe6cb 4%, #041c1c);
  --ui-card-soft: color-mix(in srgb, #ffe6cb 2.5%, transparent);

  --ui-success: #4ade80;
  --ui-warning: #ffbd38;
  --ui-danger: #fb2c36;
  --ui-info: #38bdf8;
}
```

If working inside Hermes itself, prefer host tokens:

```css
--background-base
--midground
--midground-base
--color-card
--color-border
--color-foreground
--color-muted-foreground
--color-success
--color-warning
--color-destructive
--theme-radius
--theme-font-sans
--theme-font-mono
--theme-font-display
--theme-spacing-mul
```

If outside Hermes, define your own tokens with the same semantic shape.

## Atmospheric Backdrop

The missing Hermes feel often comes from the background stack, not from the cards. Recreate it with layered atmosphere. See `references/hermes-backdrop-texture.md` for the fuller session-derived recipe, actual Hermes dashboard layer notes, local asset path, public-use caveats, and standalone CSS. For Patty / restaurant-ops adaptations, see `references/patty-art-ideation.md` for art directions that use invoice, kitchen-ticket, chef-manager, and ops-signal motifs without copying Hermes directly.

When adapting the style for Patty / Pathway restaurant tooling, do not clone Hermes' filler asset. Use original restaurant-ops texture directions instead — invoice row bands, ticket/prep-board rhythms, vendor grids, location contours, or restrained agent-memory lattices. See `references/patty-restaurant-ops-backdrops.md` for the Patty-specific art directions and starter CSS.

For public Pathway landing pages that combine Nuno/Spinlink-style editorial proportions with Hermes/Patty atmosphere, see `references/pathway-landing-editorial-green.md`. It captures the accepted direction: sharp blocks, restrained condensed serif headings, Pathway green/deep-teal canvas, subtle procedural noise, and a real embedded "Ask Patty" interaction section before demo/signup CTAs.

If the Nuno/Spinlink comparison still feels less clean after adding Hermes/Pathway atmosphere, see `references/pathway-nuno-clean-landing.md`. It captures the follow-up cleanup lesson: remove dashboard chrome and visible texture first, simplify nav/hero/CTAs, keep green restrained, and handle temporary video/logo assets honestly.

When applying Hermes atmosphere to a Pathway public landing page after user feedback, treat "grain/procedural bg thingies" as a background treatment, not permission to add HUD chrome. Remove explicitly-called-out overlay cards, stat strips, and extra labels first; then add subtle layered atmosphere: restrained radial warmth, faint operational grid, and fine SVG noise/grain with low opacity. Keep the hero image/video as the disciplined visual object. If a reusable `.landing-subtle-noise > * { position: relative }` rule exists, do not let it accidentally turn an absolutely positioned nav into a grid item; either use an inner grid wrapper for hero content or override the nav position deliberately.

1. Base deep teal canvas.
2. A barely-visible image/noise-like filler layer, inverted and blended.
3. A warm radial vignette/glow.
4. A fine SVG fractal-noise grain layer using `color-dodge`.
5. Content panels slightly translucent so the background breathes through.

Standalone HTML pattern:

```html
<body>
  <div class="backdrop"><div class="filler"></div></div>
  <main class="shell">...</main>
</body>
```

```css
body {
  margin: 0;
  min-height: 100vh;
  background: var(--ui-bg);
  color: var(--ui-fg);
  overflow-x: hidden;
}

.backdrop,
.backdrop::before,
.backdrop::after {
  position: fixed;
  inset: 0;
  pointer-events: none;
}

.backdrop { z-index: 0; background: var(--ui-bg); }

.backdrop .filler {
  position: absolute;
  inset: -8vh -8vw;
  background-size: cover;
  background-position: top left;
  filter: invert(1) contrast(1.08) saturate(.74);
  mix-blend-mode: difference;
  opacity: .04; /* keep it barely there */
}

.backdrop::before {
  content: "";
  background:
    radial-gradient(ellipse at 0% 0%, transparent 52%, rgba(255, 189, 56, .38) 100%),
    radial-gradient(circle at 82% 12%, rgba(245, 158, 11, .09), transparent 25rem);
  mix-blend-mode: lighten;
  opacity: .24;
}

.backdrop::after {
  content: "";
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 512 512' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' fill='%23eaeaea' filter='url(%23n)' opacity='0.62'/%3E%3C/svg%3E");
  background-size: 512px 512px;
  mix-blend-mode: color-dodge;
  opacity: .28;
}

.shell { position: relative; z-index: 2; }

.panel,
.card {
  background: color-mix(in srgb, var(--ui-card) 88%, transparent);
  backdrop-filter: blur(1.5px);
}
```

If inside Hermes proper, use the host Backdrop instead of recreating it. If outside Hermes, this approximation gets the “grainy picture under glass” feel.

## Typography

Use three typographic modes:

1. Display/title: tight, confident, slightly editorial. A subtle serif like Iowan/Palatino/Georgia can approximate Hermes' textured display feel outside the actual dashboard font stack.
2. Body: readable, calm, and not too modern-SaaS.
3. Operational labels/numbers: precise monospace such as JetBrains Mono or SF Mono.

CSS starter:

```css
:root {
  --font-sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --font-mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  --font-display: var(--font-sans);
}

.kicker {
  font-family: var(--font-mono);
  font-size: .72rem;
  font-weight: 700;
  letter-spacing: .16em;
  text-transform: uppercase;
  color: var(--ui-tertiary);
}

h1 {
  font-family: var(--font-display);
  font-size: clamp(1.9rem, 4vw, 3.25rem);
  line-height: .95;
  letter-spacing: -.04em;
  color: var(--ui-fg);
}

p {
  color: var(--ui-muted);
  line-height: 1.45;
}

.metric-number,
.code,
.status,
.badge {
  font-family: var(--font-mono);
}
```

## Layout Recipes

### Public landing page: editorial control room

Use this when a public marketing/landing page needs Hermes-native gravity without looking like an internal admin panel. Blend the control-room palette with editorial luxury cues: oversized display type, sparse navigation, one strong atmospheric image, compact metric overlays, and alternating cream/dark sections.

Good structure:

```text
[dark hero]
PATHWAY        How it works  Signals  Workflow        [Login]

small status pill
Huge editorial headline with tight tracking
Short operator-focused subcopy                 ┌ image card ┐
[Primary CTA] [Secondary CTA]                  │ kitchen /  │
                                               │ ops image  │
                                               │ metric HUD │
                                               └────────────┘

thin signal strip: Patty | Sales | Labor | Purchases | Forecasts

[cream section]
How work changed: Yesterday quote vs Today Patty quote

[dark section]
01 Understand | 02 Analyze | 03 Execute

[cream section]
Horizontal/looping signal cards with concrete restaurant alerts

[dark section]
Approval → action workflow
```

Design rules:
- Keep the hero text enormous and editorial, not SaaS-generic.
- Use the image as one disciplined object/card; avoid a collage unless the request explicitly asks for it.
- Use warm cream on deep teal, with muted sage/gold accents. Accent is seasoning, not soup.
- Copy should be restaurant-operator concrete: margin leaks, labor creep, vendor disputes, prep changes, order guides. No “unlock next-generation insights” bollocks.
- Make the product feel like it does work, not like it sells charts: “You approve. Patty executes.”
- For motion, prefer one subtle marquee or light-ray/background texture; don’t stack scroll hijacks, sparkles, and parallax into a circus.

### Dashboard / control room

Use this for agent fleets, system health, analytics, ops panels:

```text
┌──────────────────────────────────────────────────────────────┐
│ KICKER                                                       │
│ Page Title                         ┌─────┐ ┌─────┐ ┌─────┐   │
│ One-line purpose                   │  2  │ │  5  │ │ 14  │   │
│ [Primary action] small hint         online wired total        │
└──────────────────────────────────────────────────────────────┘

┌───────────────┐ ┌───────────────┐ ┌───────────────┐
│ item card     │ │ item card     │ │ item card     │
│ status + tags │ │ status + tags │ │ status + tags │
│ detail row    │ │ detail row    │ │ detail row    │
│ action + url  │ │ action + url  │ │ action + url  │
└───────────────┘ └───────────────┘ └───────────────┘
```

CSS skeleton:

```css
.shell {
  min-height: 100vh;
  padding: 1.5rem;
  color: var(--ui-fg);
  background: var(--ui-bg);
}

.header-panel {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 1rem;
  margin-bottom: 1rem;
  padding: 1rem;
  border: 1px solid var(--ui-border);
  border-radius: .5rem;
  background: var(--ui-card);
  box-shadow: inset 0 1px 0 rgba(255, 230, 203, .08);
}

.scoreboard {
  display: grid;
  grid-template-columns: repeat(3, 6.8rem);
  gap: .65rem;
}

.score {
  min-height: 6.2rem;
  padding: .85rem;
  border: 1px solid var(--ui-border);
  border-radius: .5rem;
  background: rgba(255, 230, 203, .03);
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(19rem, 1fr));
  gap: .85rem;
}
```

### Dense admin table

For lists where scanning matters more than card personality:

```css
.table-wrap {
  border: 1px solid var(--ui-border);
  border-radius: .5rem;
  overflow: hidden;
  background: var(--ui-card);
}

table {
  width: 100%;
  border-collapse: collapse;
}

th {
  padding: .65rem .75rem;
  color: var(--ui-tertiary);
  font-family: var(--font-mono);
  font-size: .68rem;
  letter-spacing: .1em;
  text-transform: uppercase;
  text-align: left;
  background: rgba(255, 230, 203, .035);
}

td {
  padding: .72rem .75rem;
  border-top: 1px solid rgba(255, 230, 203, .08);
  color: var(--ui-muted);
}

tr:hover td {
  background: rgba(255, 230, 203, .035);
}
```

### Detail panel / inspector

```css
.inspector {
  border: 1px solid var(--ui-border);
  border-radius: .5rem;
  background: var(--ui-card);
}

.inspector-section {
  padding: 1rem;
  border-top: 1px solid rgba(255, 230, 203, .08);
}

.inspector-section:first-child {
  border-top: 0;
}
```

## Components

### Card

```css
.card {
  position: relative;
  padding: 1rem;
  border: 1px solid var(--ui-border);
  border-radius: .5rem;
  background: var(--ui-card);
  box-shadow: inset 0 1px 0 rgba(255, 230, 203, .08);
}

.card[data-accent]::before {
  content: "";
  position: absolute;
  left: -1px;
  top: .85rem;
  bottom: .85rem;
  width: 2px;
  background: var(--accent, var(--ui-fg));
  opacity: .75;
}
```

### Status pill

```css
.status {
  display: inline-flex;
  align-items: center;
  gap: .42rem;
  padding: .35rem .5rem;
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  color: var(--ui-muted);
  background: rgba(255, 230, 203, .03);
  font-family: var(--font-mono);
  font-size: .72rem;
  white-space: nowrap;
}

.dot {
  width: .5rem;
  height: .5rem;
  border-radius: 999px;
  background: var(--ui-tertiary);
}

.status.online .dot { background: var(--ui-success); }
.status.warning .dot { background: var(--ui-warning); }
.status.offline .dot { background: var(--ui-danger); }
```

### Badge / tag

```css
.badge {
  display: inline-flex;
  align-items: center;
  padding: .28rem .45rem;
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  color: var(--ui-muted);
  background: rgba(255, 230, 203, .04);
  font-family: var(--font-mono);
  font-size: .68rem;
  font-weight: 650;
}
```

### Button

```css
.button {
  border: 1px solid var(--ui-border);
  border-radius: .5rem;
  padding: .52rem .72rem;
  color: var(--ui-fg);
  background: rgba(255, 230, 203, .05);
  cursor: pointer;
  font-size: .82rem;
  font-weight: 700;
}

.button:hover:not(:disabled) {
  background: rgba(255, 230, 203, .09);
  border-color: rgba(255, 230, 203, .28);
}

.button.primary {
  color: var(--ui-bg);
  background: var(--ui-fg);
  border-color: var(--ui-fg);
}

.button:disabled {
  opacity: .52;
  cursor: not-allowed;
}
```

### Probe / metadata row

```css
.meta-row {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: .55rem;
  align-items: center;
  padding: .65rem;
  border: 1px solid rgba(255, 230, 203, .08);
  border-radius: .5rem;
  background: rgba(255, 230, 203, .025);
}

.meta-label {
  color: var(--ui-tertiary);
  font-family: var(--font-mono);
  font-size: .65rem;
  font-weight: 800;
  letter-spacing: .1em;
  text-transform: uppercase;
}

.meta-value {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--ui-muted);
}
```

## Copywriting Rules

This style falls apart if the copy is bloated.

Use:

- short labels
- operational words
- concrete counts
- file paths where useful
- terse hints

Avoid:

- “Unlock the power of...”
- “Revolutionary...”
- “Seamless experience...”
- “Next-generation...”
- three-line card descriptions

Good footer:

```text
Agent list: ~/.hermes/plugins/pathway-agents/agents.json
```

Bad footer:

```text
Configure your advanced agent orchestration experience by updating the comprehensive dashboard configuration schema.
```

Get a grip.

## Visual Decision Checklist

Before shipping a screen, ask:

1. Can I identify the primary state in under 2 seconds?
2. Are accents used only where they carry meaning?
3. Does this still work if all gradients are removed?
4. Is every large visual element earning its space?
5. Are labels short enough to scan?
6. Is the type hierarchy obvious but not theatrical?
7. Would this look at home inside Hermes?
8. Did I verify it in a real browser, not just imagine it?

## Implementation Starter: Single HTML Mockup

Use this when the user wants a quick visual artifact:

```html
<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<style>
:root {
  --ui-bg: #041c1c;
  --ui-fg: #ffe6cb;
  --ui-muted: rgba(255,230,203,.72);
  --ui-tertiary: rgba(255,230,203,.52);
  --ui-border: rgba(255,230,203,.14);
  --ui-card: color-mix(in srgb, #ffe6cb 4%, #041c1c);
  --ui-success: #4ade80;
  --ui-warning: #ffbd38;
  --ui-danger: #fb2c36;
  --font-sans: system-ui, -apple-system, "Segoe UI", sans-serif;
  --font-mono: ui-monospace, "SF Mono", Menlo, monospace;
}
* { box-sizing: border-box; }
body { margin: 0; min-height: 100vh; background: var(--ui-bg); color: var(--ui-fg); font-family: var(--font-sans); }
.shell { padding: 1.5rem; }
.panel, .card { border: 1px solid var(--ui-border); border-radius: .5rem; background: var(--ui-card); box-shadow: inset 0 1px 0 rgba(255,230,203,.08); }
.panel { display: grid; grid-template-columns: 1fr auto; gap: 1rem; padding: 1rem; margin-bottom: 1rem; }
.kicker { color: var(--ui-tertiary); font: 700 .72rem/1 var(--font-mono); letter-spacing: .16em; text-transform: uppercase; }
h1 { margin: .2rem 0; font-size: clamp(2rem, 5vw, 3.25rem); line-height: .95; letter-spacing: -.04em; }
p { color: var(--ui-muted); margin: 0; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(19rem, 1fr)); gap: .85rem; }
.card { position: relative; padding: 1rem; }
.card::before { content: ""; position: absolute; left: -1px; top: .85rem; bottom: .85rem; width: 2px; background: var(--accent, var(--ui-fg)); opacity: .75; }
.status { display: inline-flex; align-items: center; gap: .42rem; padding: .35rem .5rem; border: 1px solid var(--ui-border); border-radius: 999px; font: .72rem var(--font-mono); color: var(--ui-muted); }
.dot { width: .5rem; height: .5rem; border-radius: 999px; background: var(--ui-success); }
.button { border: 1px solid var(--ui-border); border-radius: .5rem; padding: .52rem .72rem; background: rgba(255,230,203,.05); color: var(--ui-fg); font-weight: 700; }
.button.primary { background: var(--ui-fg); color: var(--ui-bg); border-color: var(--ui-fg); }
</style>
</head>
<body>
  <main class="shell">
    <section class="panel">
      <div>
        <div class="kicker">Operations</div>
        <h1>Control Room</h1>
        <p>Compact system status with direct actions and live probes.</p>
      </div>
      <button class="button primary">Refresh</button>
    </section>
    <section class="grid">
      <article class="card" style="--accent:#4ade80">
        <div class="kicker">Service</div>
        <h2>Patrick</h2>
        <p>Pathway coding orchestrator</p>
        <p class="status"><span class="dot"></span> Online</p>
      </article>
    </section>
  </main>
</body>
</html>
```

## Common Pitfalls

0. **Trying to make a Nuno-style external reference cleaner by adding more Hermes chrome.** If the user says the reference is cleaner, delete first: boxed navs, status pills, HUD overlays, metric cards, visible grid/noise layers, ticker strips, and filled SaaS buttons. Nuno-style cleanliness comes from a simple logo/text nav, a true 50/50 text-image hero, moderate condensed serif type, text-link CTAs, flat blocks, and one disciplined image/video object. Use Pathway green as a restrained flat atmosphere/accent, not a loud procedural wallpaper. When adding Hermes-style atmosphere to Pathway/Nuno-style landing pages, keep it as barely-there background craft: fine SVG grain, low-opacity procedural grid/radial warmth, and no extra foreground HUD unless the user asks for operational chrome. If page feedback targets `.landing-body` overlay cards or the Sales/Labor/Purchases strip, remove those pieces instead of defending them as "product texture." If page feedback says a chat textarea does not clearly invite typing, add a small blinking caret/fake cursor inside the empty input wrapper; placeholder text alone may not be enough. See `references/pathway-nuno-clean-landing.md` and `references/pathway-landing-hermes-atmosphere.md`.

1. **Calling it Hermes-inspired but using black/white/blue SaaS defaults.** The warmth matters. Use cream on deep teal.

2. **Overbuilding the hero.** This style does not need giant marketing heroes. Keep headers compact.

3. **Using too many colors.** Use success/warning/danger plus one or two item accents. That's enough.

4. **Making everything rounded and soft.** Hermes feels precise. Radius around `.5rem` is usually enough for Hermes-native internal tools — but when matching an external editorial reference, inspect the reference first. If the reference uses square blocks and 0–4px radii, do NOT smear Hermes dashboard rounding over it like a donkey piping frosting onto steak.

5. **Adding Hermes atmosphere when the user asked to match a sharper reference.** Gradients, glows, light rays, grain, glass, and status-board chrome are not mandatory. If the external site uses solid black/cream/beige blocks, thin borders, and editorial type, preserve that. Use Hermes as restraint, not as a visual overlay. When the user says the reference still looks cleaner, simplify before adding: unbox nav, remove hero HUD/stat overlays, reduce headline scale, turn buttons into text links, remove tickers/marquees, cut section/card count, and keep any brand-green/noise layer barely visible. See `references/external-reference-landing-pages.md`.

6. **Guessing typography from a screenshot.** For reference-site redesigns, inspect computed styles with browser dev tooling before choosing fonts. A concrete Spinlink/Nuno pass showed headings using `"Times New Roman MT Condensed", "Times New Roman", Georgia, serif` and body/nav using `Aileron, Inter, sans-serif`; a generic Hermes display font looked wrong.

7. **Making cards too tall.** Internal tools need density. If one card takes half the viewport, it had better be worth it.

8. **Using all-caps everywhere.** Reserve uppercase for mono kickers and labels. Body copy stays normal.

9. **Skipping real browser verification.** Always open the artifact. Screenshots catch spacing, contrast, and “this feels wrong” issues instantly.

## Verification Checklist

- [ ] Page has deep teal / near-black canvas and warm cream foreground.
- [ ] Cards use thin borders and subtle surfaces.
- [ ] Accent color is restrained and meaningful.
- [ ] Buttons are compact and clear.
- [ ] Metrics use monospace numbers/labels.
- [ ] Status uses small dots/pills.
- [ ] Copy is short and operational.
- [ ] Layout remains usable at mobile/narrow widths.
- [ ] UI was opened in a browser and visually inspected.
- [ ] If this is inside Hermes, it uses Hermes host CSS variables rather than duplicate hardcoded tokens.
