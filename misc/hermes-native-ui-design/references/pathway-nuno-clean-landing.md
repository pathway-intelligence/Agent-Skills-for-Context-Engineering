# Pathway / Nuno-style clean landing page notes

Session-derived notes from adapting Pathway's landing page toward the Nuno / Spinlink hospitality reference while preserving some Pathway/Hermes character.

## What made Nuno feel cleaner

The reference felt cleaner because it used fewer visual systems at once:

- Unboxed header: simple logo left, text links right. No bordered/nav-card container.
- True 50/50 hero: restrained text block left, one clean image/video object right.
- Moderate condensed serif heading scale: closer to ~60px desktop, not huge poster type.
- Body copy with generous line height and narrow measure.
- CTA as text/link/icon row, not filled SaaS buttons everywhere.
- Almost no visible texture/noise. Mostly flat solid background blocks.
- No hero HUD, metric overlay, status pill, ticker strip, or card stack above the fold.
- Green/brand color as atmosphere or accent, not as a loud layered texture system.

## Common over-seasoning failure

A Hermes-native pass can easily drift into a dashboard/control-room aesthetic:

- boxed nav with translucent border
- status badges like "Patty is watching"
- hero image framed as a card
- metrics/HUD overlay on the image
- animated signal marquee
- dense bordered grids immediately after the hero
- visible procedural noise/grid layers
- oversized headline and all-caps micro-labels

When the user says the reference is cleaner, do not add another texture or polish layer. Delete competing UI systems first.

## Cleanup recipe

1. Flatten the dark/green canvas.
   - Use one solid Pathway green/deep teal background.
   - If noise is requested, keep it barely visible and only on dark hero/workflow sections.
   - Avoid radial gradients and visible grid/repeating-line textures when matching Nuno.

2. Simplify the nav.
   - No nav card/border/backdrop.
   - Use the real logo or wordmark left; simple text links right.
   - Avoid icon boxes/subtitles unless the reference has them.

3. Simplify the hero.
   - `lg:grid-cols-2` / balanced text-image split.
   - H1 max around 3.75–4rem for Nuno-like proportions.
   - One paragraph, one or two inline text CTAs.
   - No status pill, metrics, overlay panel, or fake product HUD above the fold.

4. Use text CTAs.
   - `Ask Patty about Pathway →`
   - `Book intro →`
   - Keep filled buttons for later conversion sections only if needed.

5. Reduce sections.
   - Prefer: Hero, concise How it works, embedded Ask Patty, short Workflow, simple final CTA.
   - Remove ticker strips and animated marquees unless the user explicitly wants product-dashboard energy.

6. Embed Patty calmly.
   - Give the agent a real section, but keep the surrounding chrome restrained.
   - The chat panel can be beige/cream and sharp-edged, not bubbly or dashboard-heavy.

## Asset lessons

- If the user asks to see the hero image as video and no real video asset exists, create a temporary real MP4 only if you clearly label it as generated from the current still. Wire the page to a real `<video autoplay muted loop playsInline poster="...">` so later real footage is a file replacement.
- If the user asks for an exact logo asset (`pathway.svg`) and it is not present, do not invent a fake logo and call it actual. Prefer using an existing real logo asset as the source of truth. If only PNG exists, an SVG wrapper around the real PNG/mask is acceptable as a temporary compatibility shim, but tell the user it is derived from the existing logo asset and can be replaced with the official SVG.

## Verification notes

- For UI-visible changes, run targeted lint and full build.
- Restart same-worktree Next dev after build if `.next` cache rot appears.
- Use a real browser/screenshot to judge cleanliness; curl only proves route health.
- When comparing against a reference, inspect computed typography styles when possible before guessing fonts.
