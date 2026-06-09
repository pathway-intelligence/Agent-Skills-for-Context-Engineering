# Pathway landing page editorial redesign notes

Use this when redesigning Pathway marketing/landing pages from visual references such as Nuno/Spinlink-style hospitality sites.

## Design fidelity lessons
- Do not infer generic SaaS polish from a hospitality/editorial reference. If the reference is flat and sharp, avoid gradients, glow layers, glass panels, excessive cards, and big rounded pills.
- Inspect the reference's actual computed styles when possible. For the Nuno/Spinlink reference in this session, headings used a condensed Times-style serif stack (`"Times New Roman MT Condensed", "Times New Roman", Georgia, serif`) with regular weight, relatively calm line-height, and modest negative tracking. Body/nav were Aileron/Inter-like sans.
- Keep typography editorial, not poster-shouty. If the user says the text is too shouty, reduce max heading size, increase line-height toward ~1.0, and back off extreme negative tracking before changing copy.
- Match proportions first: often a true 50/50 text/video hero with generous margins, restrained body copy, and one high-quality media panel feels closer than adding motion or effects. If the user asks for the video to be the entire right half, make the hero itself a two-column full-viewport grid and let the video panel be `min-h:100svh` / full-height on desktop — do not leave it as a smaller card inside a padded container.
- Keep the initial landing hero quiet. For this Pathway editorial direction, the full top nav should be hidden on initial load and appear only after scrolling. A standalone Pathway logo may still appear at first, but it belongs inside the same left/text panel as the headline; position it absolutely inside that panel so it does not push the hero copy down or float across the whole page.
- Use solid blocks and thin borders for polish. A small `4px` radius is acceptable for buttons if the reference uses it; otherwise keep cards and panels mostly square.

## Asset/deployment pitfalls for landing hero media
- When the user points to an actual hero video/logo asset, search the filesystem and branches before substituting a nearby placeholder. Do not keep a wrong-but-working placeholder video just because it renders.
- If you add a local hero video under `public/`, check `git check-ignore -v public/<asset>` before committing. This repo previously ignored `public/hero.mp4` because the video was assumed to be CDN-hosted; remove/update the ignore rule when the design intentionally bundles the local asset, or the page will work locally and disappear from the PR.
- For large media assets, verify both the page and the asset endpoint (`curl -I /hero.mp4` should show `Content-Type: video/mp4` and a sane content length), then do browser/screenshot verification for layout.

## Patty agent on a landing page
- Prefer reusing the existing public landing chat seam (`/api/landing-chat` and `src/components/landing-chat.jsx`) instead of wiring the authenticated Patty app surface into marketing pages.
- The landing page agent should be an embedded editorial section: left explanatory copy, right flat chat panel. It should invite exploration before demo/signup and support sample CSV/PDF/image uploads if the public API already supports them.
- If the existing chat component was designed as a full-screen takeover, add an explicit embedded mode rather than duplicating chat logic.
- Keep the embedded chat visually aligned with the page: flat background, thin borders, square-ish controls, and the same body font utility as the landing page.

## Verification pitfalls
- A screenshot taken with a huge viewport can distort `100svh` hero sections and keep lower sections out of view. Do not use a giant viewport as a substitute for scrolling when verifying lower landing sections.
- For lower-page visual proof, use a normal viewport and scroll the target section into view via browser automation or capture multiple normal-height screenshots.
- Curl/SSR HTML can prove the route and server-rendered strings exist, but it is not visual proof and may not reflect hydrated client-only UI. Label it as route/DOM evidence only.
