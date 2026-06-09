# External reference landing pages — matching the reference before adding Hermes seasoning

Session-derived note from a Pathway landing-page redesign using `spinlink.io`/Nuno as the visual reference.

## What mattered

The first pass over-applied Hermes-native defaults: atmospheric gradients, glows, large rounded cards/pills, and dashboard-like chrome. The user corrected that those were not part of either the external reference or the desired Hermes vibe for this landing page.

For external-reference marketing pages, treat the reference as the source of truth first, then apply Hermes only as subtle restraint.

## Reference inspection pattern

Use browser tooling to inspect computed styles instead of guessing from screenshots:

```js
(() => {
  const qs = ['h1', 'h2', 'h3', 'p', 'nav', 'button', 'a'];
  return qs.map((q) => {
    const e = document.querySelector(q);
    if (!e) return null;
    const s = getComputedStyle(e);
    return {
      q,
      text: e.textContent.trim().slice(0, 80),
      font: s.fontFamily,
      size: s.fontSize,
      weight: s.fontWeight,
      lineHeight: s.lineHeight,
      letterSpacing: s.letterSpacing,
      background: s.backgroundColor,
      color: s.color,
      borderRadius: s.borderRadius,
    };
  });
})()
```

For Spinlink/Nuno specifically, computed styles showed:

- Headings: `"Times New Roman MT Condensed", "Times New Roman", Georgia, serif`
- Body/nav: `Aileron, Inter, sans-serif`
- Button radius: about `4px`
- Most headings/nav/text: `border-radius: 0px`
- Visual language: solid black/cream/beige blocks, thin borders, editorial typography, minimal chrome

## Durable design rule

If the reference is editorial/blocky:

- Avoid atmospheric radial gradients unless visible in the reference.
- Avoid glow layers and decorative light rays unless visible in the reference.
- Avoid pill-shaped nav/cards/buttons; use 0px radius or tiny 4px button radius.
- Avoid dashboard/status-board chrome unless the user explicitly wants Hermes dashboard, not merely Hermes taste.
- Use the reference's font stack or closest available approximation before substituting the Hermes display style.
- Prefer solid color sections and thin borders over translucent cards.

## Nuno-style cleanup pattern

If the user says the Nuno/Spinlink reference still looks cleaner, assume the current design is over-composed before adding more polish. The winning move is usually deletion:

1. Unbox the nav: simple wordmark left, text links right, no bordered/translucent nav container, no icon tile, no subtitle stack.
2. Make the hero a true 50/50 editorial split: text left, one large image right. Avoid product-HUD overlays, stat tiles, glow cards, metric grids, or caption panels on the image.
3. Reduce headline scale to reference proportions: roughly `clamp(3rem, 4.6vw, 3.75rem)` / ~60px desktop, weight 400, line-height about 1.02-1.08, minimal negative tracking.
4. Convert boxed CTAs into text-link rows with arrows where the reference uses link-like prompts; do not default to filled SaaS buttons.
5. Remove ticker strips, animated marquees, status badges, and surface lists unless they are absolutely necessary for the page story.
6. Cut section count and card density. Prefer a few editorial sections with whitespace and one thin rule over a long sequence of bordered dashboards.
7. If the user asks for Pathway green or Hermes-like noise while still referencing Nuno, use green as a flat atmosphere and noise as a barely-there layer (`soft-light`, opacity around `.06-.10`) only on dark sections. Do not put visible grid/noise/gradient wallpaper behind every block.

A quick self-review question: if removing every border, badge, overlay, and animation makes the page closer to the reference, remove them first. Nuno cleanliness comes from restraint, not another layer of garnish.

## Hero video preview pattern

If the user asks to see the hero image as a video:

1. Search for real local video assets first (`.mp4`, `.webm`, `.mov`, `.m4v`) and use those if present. Do not pretend an image is existing footage.
2. If no real footage exists and the user wants to preview the treatment now, generate a clearly temporary lightweight MP4 from the current poster/still with subtle Ken Burns motion. State that it is a placeholder, not real footage.
3. Wire the hero with a real `<video>` element, not CSS pretending to animate an image:
   - `autoPlay`
   - `muted`
   - `loop`
   - `playsInline`
   - `poster="/hero-poster.jpg"`
   - no controls for clean editorial pages unless the user asks
   - `preload="metadata"` for restraint
4. Keep the video frame visually identical to the image slot: same aspect, object-cover, restrained saturation/brightness, no extra border/HUD/controls.
5. Verify the file actually serves as `Content-Type: video/mp4` (or correct media type), the live HTML contains `<video>` and the source path, then run the normal lint/build/browser screenshot pass.

Example temporary preview command:

```bash
ffmpeg -y -loop 1 -i public/hero-poster.jpg -t 8 \
  -vf "scale=2200:-1,zoompan=z='min(zoom+0.00055,1.045)':x='iw/2-(iw/zoom/2)+sin(on/55)*18':y='ih/2-(ih/zoom/2)+cos(on/65)*10':d=240:s=1920x1080:fps=30,format=yuv420p" \
  -c:v libx264 -preset medium -crf 22 -movflags +faststart \
  public/hero-video.mp4
```

## Verification

After correction, verify with:

1. Targeted lint for the page/component.
2. Full build if project convention expects it.
3. A running dev server and HTTP 200 after any build/dev cache reset.
4. Real screenshot/visual check confirming the specific style correction: no visible gradients, mostly sharp edges, matching heading font family, and no obvious layout breakage.
5. For video swaps, verify the media route headers and live markup, not just the screenshot.
