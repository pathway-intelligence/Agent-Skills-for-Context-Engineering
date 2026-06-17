# Expandable Linear cards and category-first filtering

Session pattern from improving a Patricia Linear dashboard plugin.

## Durable lesson

When operators ask to see Linear descriptions or issue category/project buckets in a dashboard, treat those as first-class backend data, not frontend decoration.

## Backend pattern

- Add Linear `description` to GraphQL issue queries and issue-update mutation return selections.
- Normalize `description` on every issue, defaulting to an empty string.
- Use Linear `project { name }` as the operational category when categories like `Product Enhancements`, `Business Insights`, `Data Completeness`, `Admin`, and `Bugs` are expected.
- Return a top-level `categories` array with `{name, activeCount}`, sorted by count descending then name, so filter dropdowns are stable and useful.
- Smoke the backend against the real Linear API and print compact evidence:
  - `ok`
  - top categories
  - `has_description`
  - first description length
  - team count

## UI pattern

- Keep cards collapsed by default for scanning.
- Add a compact `Details` / `Hide` button per card.
- Expanded state should be keyed by issue ID and kept local in React state.
- Expanded content should show:
  - category/project header,
  - description with preserved line breaks,
  - `Open in Linear` action.
- Make category/project prominent on every collapsed card with a distinct chip, not buried as small secondary text.
- Add category filtering via the backend `categories` list.
- Add a `Category` sort mode, falling back to existing priority/state ordering within category.
- Include `description` in text search when descriptions are visible in the workflow.

## Packaging/versioning pitfall

If the plugin also commits `dashboard/dist/` assets, global `.gitignore` rules often ignore `dist/`. Use a targeted forced add for only the plugin bundle assets:

```bash
git add -f plugins/<name>/dashboard/dist/index.js plugins/<name>/dashboard/dist/style.css
```

Do not force-add unrelated build output. Keep local installed plugin copies and bundled repo plugin copies aligned before final verification.
