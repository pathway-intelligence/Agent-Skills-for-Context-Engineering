# Patty restaurant-ops backdrop directions

Use when adapting Hermes-style atmospheric backgrounds for Patty / Pathway restaurant tooling.

## Session-derived reference

A live Hermes dashboard bundle showed the backdrop is a layer stack, not a single wallpaper:

- deep teal base canvas
- faint bundled filler image (`filler-bg0-*.webp`) rendered huge, inverted, opacity about `0.033`, `mix-blend-mode: difference`
- warm corner radial vignette, `mix-blend-mode: lighten`, opacity about `.22`
- foreground inversion layer using `mix-blend-mode: difference`
- inline SVG `feTurbulence` fractal noise (`baseFrequency="0.85"`, `numOctaves="4"`) blended with `color-dodge`, opacity around `.55`

Do not copy the Hermes filler asset into public/client Patty work unless usage is explicitly approved. Recreate the feeling with Patty-specific procedural layers or original texture assets.

## Patty-specific art directions

Patty should feel like a restaurant operations command room, not a Hermes clone with a different logo.

Strong directions:

1. Invoice Ghost
   - faint receipt rows
   - scanned-paper grain
   - vendor totals and line-item bands reduced to abstract texture
   - good for invoice/purchase review and finance surfaces

2. Kitchen Command
   - prep-board rows
   - station blocks
   - amber heat-map glow
   - subtle ticket/order-strip rhythm
   - good for daily ops, prep, labor, and manager views

3. Ops Topography
   - abstract contour lines
   - muted location signal dots
   - route/vendor flow hints
   - good for multi-location or executive dashboards

4. Patty Brain
   - restrained memory lattice / agent graph
   - small pulses and thin connecting lines
   - avoid neon cyberpunk nonsense
   - good for agent activity, automations, and approvals

## Starter CSS pattern

```css
.patty-backdrop {
  position: fixed;
  inset: 0;
  pointer-events: none;
  background: #031f1b;
  overflow: hidden;
}

.patty-backdrop::before {
  content: "";
  position: absolute;
  inset: -10%;
  background:
    radial-gradient(ellipse at 8% 0%, transparent 58%, rgba(255, 190, 92, .34) 100%),
    radial-gradient(circle at 80% 15%, rgba(74, 222, 128, .08), transparent 28rem),
    linear-gradient(115deg, transparent 0 42%, rgba(255, 230, 203, .035) 42% 43%, transparent 43% 100%);
  mix-blend-mode: lighten;
  opacity: .45;
}

.patty-backdrop::after {
  content: "";
  position: absolute;
  inset: 0;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 512 512' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' fill='%23eaeaea' filter='url(%23n)' opacity='0.58'/%3E%3C/svg%3E");
  background-size: 512px 512px;
  mix-blend-mode: color-dodge;
  opacity: .24;
}

.patty-filler {
  position: absolute;
  inset: -8vh -8vw;
  background:
    repeating-linear-gradient(0deg, rgba(255,230,203,.07) 0 1px, transparent 1px 34px),
    repeating-linear-gradient(90deg, rgba(255,230,203,.035) 0 1px, transparent 1px 48px);
  filter: invert(1) contrast(1.08) saturate(.75);
  mix-blend-mode: difference;
  opacity: .035;
}
```

```html
<div class="patty-backdrop">
  <div class="patty-filler"></div>
</div>
```

## Design cautions

- The background should be subliminal. If the operator can read fake invoice text, it is too loud.
- Use original/procedural Patty textures rather than Hermes assets for public or client-facing work.
- Make content panels slightly translucent so the atmosphere breathes through.
- Keep restaurant signals concrete: invoices, vendors, prep, labor, locations, approvals.
- Avoid neon, sci-fi grids, and overanimated sparkle garbage. This is operations, not a nightclub.
