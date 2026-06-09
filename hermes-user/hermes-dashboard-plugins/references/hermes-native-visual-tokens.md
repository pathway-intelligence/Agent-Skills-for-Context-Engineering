# Hermes-native plugin visual tokens

Use this when a Hermes dashboard plugin looks too custom or flashy and needs to blend into the host dashboard.

## Practical token set

Prefer host CSS variables instead of hardcoded colors/radii/fonts:

- `--midground` / `--midground-base`: primary cream foreground/accent.
- `--background-base`: dark teal canvas base.
- `--color-card`: native card background.
- `--color-border`: native thin border.
- `--color-muted-foreground` or explicit `color-mix(... var(--midground-base) ...)`: subdued text.
- `--color-success`, `--color-warning`, `--color-destructive`: status dots.
- `--theme-radius`: dashboard radius.
- `--theme-font-sans`, `--theme-font-mono`, `--theme-font-display`: typography.

## Visual recipe

- Let the dashboard/backdrop provide the main atmosphere; plugin root should not paint a competing full-screen gradient unless needed.
- Use `background: var(--color-card)` and `border: 1px solid var(--color-border)` for panels.
- Use compact cards and muted metadata; avoid giant glow layers.
- Use a thin left accent bar or small status dot for per-row color, not whole-card neon.
- Buttons should look like dashboard buttons: cream primary (`var(--midground)` on `var(--background-base)`) or muted transparent secondary.
- Use `SDK.fetchJSON` for data and keep status-board refresh modest (15s is fine).

## Verification pattern

After visual restyling:

1. `node --check dashboard/dist/index.js`.
2. `python -m py_compile dashboard/plugin_api.py` if backend exists.
3. Curl static assets under `/dashboard-plugins/<name>/dist/...` and the route page.
4. If the user wants to see it locally, actually open the page in their browser and verify with a screenshot/vision path, not just HTTP 200.
