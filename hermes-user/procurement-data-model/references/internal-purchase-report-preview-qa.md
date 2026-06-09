# Internal purchase report preview QA

Use this when rendering or reviewing internal previews for purchase/COGS reports (e.g. Ggiata bread weekly CSV previews) before customer send.

## Output shape the user wants

- Keep the internal preview skimmable. Do not dump every deterministic check row.
- Patty/agentic review should be: one status line plus ~5 bullets. No section zoo.
- Remove boilerplate status cards like `Internal Preview Patty Review / Status COMPLETE / Patty reviewed coverage...`; the actual Patty finding block is enough.
- Remove noisy proof detail tables unless the user explicitly asks for audit detail.
- Summarize proof-check metrics to relevant bits only:
  - Status
  - Latest week
  - Latest-week spend
  - Coverage summary
  - Main finding
- Use bigger dashboard-like typography, better font stack, and bold important values/risks (status, dollars, percentages, missing/underreported/bug/must fix).
- Strip scratchpad tags such as `<working>...</working>` or `<thinking>...</thinking>` from rendered output even if the model emits them. Never show process notes in the email.

## Analysis discipline

- Deterministic arithmetic beats model inference. Compute exact included/missing days from totals before stating which day is missing.
- If a weekly CSV total equals Mon-Sat table totals, the missing day is Sunday, even if Patty says Saturday. Override the model.
- For rolling weekly exports, separate normal window movement from data defects:
  - adding the new latest week and dropping the oldest week is normal
  - vendor leakage, partial latest-week days, or late-ingested invoices changing prior weeks are QA findings
- When comparing a CSV to source purchase tables, verify daily totals and show which exact date(s) reconcile to the CSV total.

## Common pitfalls from Ggiata bread preview

- A non-Bread Artisan SKU (`Nature's Produce` gluten-free ciabatta) can be bucketed as `Ciabatta` and contaminate Bread Artisan-only reports. Filter by distributor/vendor explicitly when the report is customer-facing for Bread Artisan.
- Late-ingested invoices can change prior-week totals; explain whether the change is valid all-vendor completeness or invalid vendor leakage for the report scope.
- Latest-week partial data is easy to mislabel. For week 06/01/2026, CSV spend $16,433.10 matched Mon-Sat Bread Artisan table spend exactly; Sunday 06/07 existed in DB but was absent from the CSV/report.
