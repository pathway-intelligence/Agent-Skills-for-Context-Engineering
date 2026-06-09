# Landing page reference comparison notes

Use this when the user asks to compare a Pathway landing branch against an external reference such as Spinlink/Nuno and judge visual polish.

## Evidence pattern

1. Load the external reference in a real browser and capture/inspect at least the above-the-fold screenshot.
2. Start or identify the local branch's dev server and verify route health with HTTP 200.
3. If the normal browser tool times out on the local Next route, use a deterministic headless browser screenshot fallback instead of downgrading to curl-only evidence:

```bash
'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
  --headless=new --disable-gpu --no-sandbox --disable-background-networking \
  --disable-extensions --user-data-dir=/tmp/pathway-landing-shot \
  --virtual-time-budget=8000 --hide-scrollbars --window-size=1440,1100 \
  --screenshot=/tmp/pathway-landing-local.png http://127.0.0.1:PORT/
```

4. Inspect the screenshot visually and compare concrete design axes, not generic praise.

## Critique axes that mattered

For a Spinlink/Nuno-inspired Pathway landing page, judge polish on:

- Visual specificity: does the page create a finished brand world, or does it feel like a tasteful hero concept?
- Narrative rhythm: is there a clear journey from hero to market shift to credibility/capability sections?
- Editorial texture: are there varied, intentional section types and magazine-like details without SaaS garnish?
- Typography and hierarchy: serif headline restraint, readable body copy, controlled density, not shouty.
- Hero media: concrete and intentional beats abstract blur when judging polish, even if the abstract version feels premium.
- CTA/nav maturity: complete nav and integrated CTAs feel more finished than ultra-minimal chrome.
- Brand fit vs polish: the Pathway version can be more appropriate for restaurant operators while still being less polished than the reference.

## Reporting style

Keep the verdict blunt and compact. Say which is more polished first, then give concrete reasons. Distinguish "more polished" from "more on-brand" so the user gets a design decision rather than mush.
