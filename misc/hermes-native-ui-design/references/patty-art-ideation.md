# Patty / restaurant-ops art ideation notes

Session-derived pattern for turning the Hermes atmospheric dashboard feel into Patty-specific art.

## What worked

When adapting Hermes-style atmosphere to Patty, avoid a direct clone of the Hermes filler layer. Use restaurant-ops subject matter as the texture source:

- receipt / invoice grid lines
- kitchen tickets and prep notes
- vendor spikes, food-cost and labor readouts
- clipboard / order guide motifs
- warm kitchen glow over deep green / teal
- cream, amber, sage, and restrained red accents

The strongest directions were not literal diagram portraits. Better class-level directions:

1. **Ink poster / Xiaohei-ish editorial** — bold cream paper, black brush shapes, red seal/stamp, female chef-manager as commanding poster figure. Strongest brand-art direction.
2. **p5.js signal field** — particles / flow fields form a chef-manager silhouette; good for live backgrounds and Hermes-adjacent procedural atmosphere.
3. **Text-flow / pretext-ish pass** — restaurant operations prose flows around Patty like steam around the pass; good for interactive hero backgrounds.
4. **ASCII manager terminal** — terminal sculpture with chef hat + clipboard; good for internal ops and hacker-terminal personality.
5. **Pixel kitchen boss** — arcade mascot/icon; fun, less premium, useful for small product moments.

## Pitfall

Do not hand-draw a complicated female chef in plain SVG line art unless the style is intentionally diagrammatic. It can read funny/awkward fast. If a character sketch looks like a diagram, switch medium: ink poster, p5 generative silhouette, ASCII, pixel, or text-as-geometry.

## Recommended comparison workflow

For fast ideation, create one self-contained `index.html` per direction and serve each on its own localhost port, e.g. `9211`–`9215`. Open all in the browser for tab-by-tab comparison, then rank them bluntly by use case.
