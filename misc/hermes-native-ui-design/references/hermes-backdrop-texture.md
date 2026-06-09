# Hermes-style backdrop and texture recipe

Session-derived notes from building a static Taco Console mock in the Hermes-native UI style.

## What made the page feel closer to Hermes

The first pass had the right palette and cards but felt flat. The missing layer was the Hermes dashboard backdrop stack and font texture:

- a deep teal base canvas
- a barely visible filler-image/photo-texture layer
- inversion/difference blending on that image
- a warm radial vignette/glow
- a fine SVG fractal-noise grain layer with `color-dodge`
- slightly translucent card/panel surfaces over the backdrop
- editorial/display typography paired with precise mono labels

## Actual Hermes dashboard reference

Hermes dashboard implements this in `web/src/components/Backdrop.tsx`:

- base layer: `backgroundColor: var(--background-base)`
- filler image: bundled `@nous-research/ui/assets/filler-bg0.webp`, inverted, opacity around `0.033`, `mix-blend-mode: difference`
- warm glow: radial gradient, `mix-blend-mode: lighten`, opacity around `0.22`
- foreground inversion layer for light themes
- noise grain: SVG `feTurbulence`, `mix-blend-mode: color-dodge`, opacity `calc(0.55 * var(--noise-opacity-mul, 1))`

For local mockups, the actual asset path observed was:

```text
~/.hermes/hermes-agent/web/node_modules/@nous-research/ui/dist/assets/filler-bg0.webp
```

Use the real asset only for local/internal Hermes-adjacent experiments where licensing/usage is acceptable. For public/non-Hermes work, recreate the feel with procedural SVG noise and gradients instead of copying the asset.

## Standalone approximation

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
  color: var(--ui-fg);
  background: var(--ui-bg);
  overflow-x: hidden;
}

.backdrop,
.backdrop::before,
.backdrop::after {
  position: fixed;
  inset: 0;
  pointer-events: none;
}

.backdrop {
  z-index: 0;
  background: var(--ui-bg);
}

.backdrop .filler {
  position: absolute;
  inset: -8vh -8vw;
  background-image: var(--filler-image, none);
  background-size: cover;
  background-position: top left;
  filter: invert(1) contrast(1.08) saturate(.74);
  mix-blend-mode: difference;
  opacity: .04;
}

.backdrop::before {
  content: "";
  background:
    radial-gradient(ellipse at 0% 0%, transparent 52%, rgba(255, 189, 56, .38) 100%),
    radial-gradient(circle at 82% 12%, rgba(245, 158, 11, .09), transparent 25rem),
    radial-gradient(circle at 18% 78%, rgba(56, 189, 248, .045), transparent 30rem);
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

.shell {
  position: relative;
  z-index: 2;
}

.panel,
.card {
  background: color-mix(in srgb, var(--ui-card) 88%, transparent);
  backdrop-filter: blur(1.5px);
}
```

## Font approximation outside Hermes

Hermes uses design-system fonts/classes such as `font-mondwest` and a precise mono stack. Outside the dashboard, an acceptable approximation is:

```css
:root {
  --font-sans: "Iowan Old Style", "Palatino Linotype", Georgia, ui-serif, serif;
  --font-display: "Iowan Old Style", Georgia, ui-serif, serif;
  --font-mono: "JetBrains Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace;
}
```

Use the serif/display stack for large titles and calmer body text only when the user wants the Hermes textured/editorial feel. Keep operational labels, metrics, badges, and status readouts in monospace.

## Pitfalls

- Too much noise opacity makes the UI dirty, not premium. Keep it subtle.
- A visible filler image can look stolen or random. The image should be almost subliminal.
- If panels are fully opaque, the backdrop work is wasted. Use slight translucency.
- Do not use the actual Hermes filler image for public/client work unless licensing/usage is confirmed.
