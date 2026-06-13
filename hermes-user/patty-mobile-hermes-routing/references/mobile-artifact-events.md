# Patty mobile artifact events

Session lesson: Patty mobile can receive artifact payloads as an embedded assistant-text marker rather than as a clean NDJSON event. If the parser only handles token/final/tool events, the user sees raw control text like:

```text
PATTY_ARTIFACT_EVENT: {"type":"artifact","artifact":{"kind":"markdown","title":"E+ROSE 505 Daily Sales Report - June 11, 2026","content":"**E+ROSE - 505 | Daily Sales Report**\n..."}}

Your sales report for yesterday has been generated above.
```

That is a protocol leak. Fix at the mobile stream adapter layer.

## Recommended parser behavior

- Extend the stream event union with:

```ts
type PattyArtifactEvent = {
  type: 'artifact';
  artifact: {
    kind: string;
    title?: string | null;
    content?: string | null;
    url?: string | null;
  };
};
```

- In `parsePattyNdjsonLine`, handle both:
  - `{ type: 'artifact', artifact: { ... } }`
  - final/assistant/message text containing `PATTY_ARTIFACT_EVENT:`

- Implement a marker extractor that:
  1. Finds `PATTY_ARTIFACT_EVENT:`.
  2. Finds the next `{`.
  3. Scans to the balanced closing `}` while respecting quoted strings and escapes.
  4. Parses the JSON.
  5. Normalizes either wrapper shape (`{type:'artifact', artifact:{...}}`) or raw artifact shape (`{kind,title,content,url}`).
  6. Removes the marker and optional following blank line from user-visible text.

Do not use a naïve regex like `/\{.*\}/` for this. Multiline markdown content and braces inside strings will break it.

## Runtime rendering fallback

Until mobile has rich artifact cards:

- Collect markdown artifacts during a run.
- At final yield, render artifact markdown content first.
- Append the cleaned assistant text after a blank line.
- For URL artifacts, render a markdown link using title/url.

This turns the bad raw marker into:

```md
**E+ROSE - 505 | Daily Sales Report**
...

Your sales report for yesterday at the 505 location has been generated above.
```

## Regression tests

Add tests that verify:

1. `extractPattyArtifactEvents()` extracts artifact content and returns cleaned text.
2. `parsePattyNdjsonLine()` emits `{type:'artifact'}` before `{type:'final'}` for assistant text containing a marker.
3. Existing token/session/tool/error parsing stays intact.

Run:

```bash
cd mobile-app
npm run typecheck
npm run lint
npm test
```
