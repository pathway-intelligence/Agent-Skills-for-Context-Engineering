# Pathway landing: Hermes atmosphere without foreground clutter

Session lesson from the Spinlink/Nuno-inspired Pathway landing page pass.

## What worked

For a clean editorial Pathway landing page, Hermes influence belongs mostly in the background stack, not in extra product chrome:

- deep Pathway green / teal base
- very subtle warm radial atmosphere
- fine SVG fractal grain
- faint procedural grid/line texture
- disciplined split hero: text left, video/image right
- text-link CTAs rather than filled SaaS buttons

Example CSS pattern:

```css
.landing-dark {
  background:
    radial-gradient(circle at 82% 12%, rgba(245, 158, 11, 0.08), transparent 24rem),
    radial-gradient(ellipse at 0% 0%, rgba(255, 230, 203, 0.06), transparent 34rem),
    var(--landing-green-dark);
}

.landing-subtle-noise {
  position: relative;
  overflow: hidden;
}

.landing-subtle-noise::before,
.landing-subtle-noise::after {
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.landing-subtle-noise::before {
  background:
    linear-gradient(rgba(245, 240, 232, 0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(245, 240, 232, 0.03) 1px, transparent 1px),
    radial-gradient(ellipse at 8% 4%, transparent 44%, rgba(255, 189, 56, 0.18) 100%);
  background-size: 84px 84px, 84px 84px, 100% 100%;
  mix-blend-mode: lighten;
  opacity: 0.32;
}

.landing-subtle-noise::after {
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 512 512' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.86' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' fill='%23eaeaea' filter='url(%23n)' opacity='0.56'/%3E%3C/svg%3E");
  background-size: 512px 512px;
  mix-blend-mode: color-dodge;
  opacity: 0.2;
}
```

## What to remove when the user says it is too busy

The user's page feedback explicitly targeted these as clutter:

- hero overlay/evidence card (`.landing-dark > .grid > .relative > .landing-body`)
- Sales / Labor / Purchases strip under the CTAs

Delete those. Do not preserve them as "operational texture" when matching a cleaner Nuno-style reference. The atmosphere should carry the premium detail.

## Layout trap

A shared rule like this can break hero positioning:

```css
.landing-subtle-noise > * {
  position: relative;
  z-index: 1;
}
```

If a hero nav or overlay needs absolute positioning as a direct child of `.landing-subtle-noise`, this rule can override Tailwind's `absolute` and shove the grid/video down or make the right column disappear below the fold.

Safe fixes:

- make the actual two-column grid an inner wrapper, leaving only background pseudos on the section
- use `!absolute` only for the nav/overlay that must remain absolute
- verify with browser geometry or a real screenshot at the target viewport

## Verification pattern

For these landing-page polish passes:

1. targeted lint for `src/app/page.js`
2. HTTP smoke against the visible dev server
3. browser screenshot at the user's reported viewport
4. visual check that removed feedback elements are truly gone and grain is subtle
5. full build if code/CSS changed enough to warrant it

If `next build` corrupts a live same-worktree dev cache and `/` returns 500 with missing `.next/*manifest*`, stop the visible dev pane, remove `.next`, restart the server, and re-smoke. Capture the restart pattern, not the transient failure as a durable tool limitation.
