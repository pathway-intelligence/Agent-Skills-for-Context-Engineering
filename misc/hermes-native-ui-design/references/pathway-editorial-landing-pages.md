# Pathway editorial landing-page direction

Use this when redesigning Pathway marketing/landing pages with Hermes-native polish plus hospitality/editorial references such as Nuno/Spinlink.

User preference signals from prior landing-page work:
- Avoid gradients as a primary visual device.
- Avoid over-rounded corners, pill buttons, and heavy card-based SaaS layouts.
- Avoid shouty oversized typography. Use restrained editorial proportions.
- Prefer solid color blocks, sharp or nearly sharp edges, thin borders, and generous negative space.
- Prefer hospitality/editorial imagery and real restaurant video assets over generated placeholders or approximations.
- If the user names concrete assets (`hero.mp4`, `pathway.svg`), find and use the exact asset; do not substitute a similar file.

Reference-style implementation notes:
- Inspect reference sites visually and with computed styles before coding: heading family, size, line-height, weight, letter-spacing, body font, border radius, palette.
- Nuno/Spinlink-like hero typography observed: condensed serif feel, roughly 60px desktop heading, weight 400, tight but not aggressive line-height, body sans around 18px with generous line-height.
- Pathway vibe should feel like an operator-grade restaurant publication/product page, not a VC SaaS template.

Verification checklist:
1. Run lint/build for the Next app.
2. Run the dev server in a visible Herdr pane.
3. Open the page in Vivaldi for the user.
4. Verify the actual browser output with screenshot/browser tooling; curl alone is not enough.
5. For video/logo/static assets, verify serving (`curl -I`) and git inclusion (`git check-ignore -v`).
