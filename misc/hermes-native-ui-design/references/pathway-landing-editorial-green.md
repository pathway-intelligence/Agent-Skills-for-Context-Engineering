# Pathway landing page: Nuno proportions + Hermes/Patty green atmosphere

Session-derived notes from redesigning the Pathway public landing page against a Nuno/Spinlink-style reference while keeping a Hermes-native/Patty operations feel.

## User taste corrections that matter

- Do not add gradients just because the page is dark. The external reference used solid editorial blocks and restrained image composition; gradients were called out as wrong.
- Do not smear big rounded SaaS cards everywhere. Use mostly square/sharp edges and, at most, small `4px` radii on CTA buttons.
- Do not make the type too shouty. Nuno-style typography is calmer: large but not poster-huge, looser line-height, less negative tracking.
- If adding Hermes atmosphere later, use Pathway green/deep teal and subtle noise/texture rather than reverting to pure black.

## Reference typography/proportions

Computed styles observed from the Nuno/Spinlink reference:

- Headings: `"Times New Roman MT Condensed", "Times New Roman", Georgia, serif`
- Body/nav: `Aileron, Inter, sans-serif`
- Heading weight: `400`
- Button radius: around `4px`
- Most block/card radii: `0px`

Good Pathway approximation:

```css
.landing-heading {
  font-family: "Times New Roman MT Condensed", "Times New Roman", Georgia, serif;
  font-weight: 400;
}

.landing-body {
  font-family: Aileron, Inter, var(--font-dm-sans), -apple-system, BlinkMacSystemFont, sans-serif;
}
```

Hero headline after tuning away from shouty:

```text
max-width: 920px
font-size: clamp(3.35rem, 7.6vw, 7.9rem)
line-height: .95
letter-spacing: -.016em
```

Section headings worked better around:

```text
font-size: clamp(2.65rem, 5.4vw, 5.8rem)
line-height: 1.02
letter-spacing: -.014em
```

## Color and atmosphere

When the user asked to incorporate the Pathway green and make it more Hermes-like, the successful direction was:

```css
:root {
  --landing-cream: #f5f0e8;
  --landing-beige: #e3e1d5;
  --landing-green: #315f46;
  --landing-green-dark: #06261f;
  --landing-green-deep: #031a16;
  --landing-sage: #8fb28f;
}
```

Use a `landing-dark` backdrop stack instead of flat black:

- deep green/teal base
- restrained sage glow
- very faint repeating row/grid texture inspired by prep boards / invoices
- SVG `feTurbulence` grain blended lightly
- opacity low enough that copy remains clean

Do not use the actual Hermes filler asset for public Pathway work unless explicitly approved.

## Patty landing agent placement

The public landing page should reserve a real interaction surface for Patty before the demo CTA:

- Add a dedicated `Ask Patty` section, not just a decorative mock chat.
- Use a 50/50-ish editorial split: left explanatory copy, right embedded chat panel.
- Position it after proof/signal sections and before final workflow/CTA, so visitors can explore questions before booking.
- Keep the chat panel visually compatible: sharp border, beige/cream surface, small radii, no bubble-heavy SaaS chrome.
- If an existing landing chat API/component exists, reuse it with an embedded mode rather than rebuilding a second chat stack.

Good prompt copy pattern:

```text
Ask Patty before the demo
Explore what Pathway would notice in your restaurant.
Ask about prime cost, labor, ordering, invoices, menu mix, or upload a sample CSV/PDF.
```

## Verification notes

- For UI-visible Pathway landing changes, run targeted lint and full build.
- Open the dev server in the requested browser if asked.
- Use a real screenshot for visual inspection when browser tooling works.
- If checking below-fold sections with screenshots, do not use an extremely tall viewport on sections sized with `100svh`; it changes the viewport unit and can make the hero consume the whole screenshot. Use normal viewport height and scroll to the section, or capture targeted viewport screenshots.
