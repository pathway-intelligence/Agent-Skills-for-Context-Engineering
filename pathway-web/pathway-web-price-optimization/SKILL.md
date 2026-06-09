---
name: price-optimization
description: Use when the user invokes `/price-optimization <restaurant>`. Produces a customer-facing pricing recommendation PDF for a Pathway restaurant by pulling unit volumes from POS data, scraping the restaurant's own menu and 3–5 competitors via the pathway-browse skill, running price-change scenarios (sweeps in BOTH directions — increase OR decrease — across elasticity bands), picking the 1–2 items with the strongest expected gross-profit lift, rendering a styled PDF, and refining the recommendation via an adversarial debate with codex.
license: MIT
allowed-tools: Bash, Skill, Edit, Write, Read
---

# /price-optimization — Pathway pricing recommendation skill

This skill produces a customer-facing PDF pricing recommendation for any restaurant in the Pathway database. It runs end-to-end with one command: `/price-optimization <restaurant>`.

## Lock-in rules (do not violate)

1. **All browsing goes through the `/pathway-browse` skill (cloud mode).** Never use WebSearch, WebFetch, or the `browse`/`fetch`/`search` Browserbase skills for any external lookup. Every URL fetch is `browser-harness` via pathway-browse.
2. **Never use realized-price averages from POS data as evidence.** `SUM(net_price) / SUM(qty)` from `order_actual` is contaminated by modifier attach, size mix, and channel markup — it is not menu price. Use unit volumes only.
3. **No meta-narration in the PDF.** Per `~/.claude/CLAUDE.md` — never include "what changed from earlier," "methodology revisions," "the honest read," or any self-referential framing in the customer deliverable.
4. **Page-break quality.** No orphan paragraphs. Each major section on its own page. Use the page-break CSS conventions from `report-template.html`.
5. **Recommendation direction is an output of the math, not a predetermined input.** The skill can recommend a price increase OR a price decrease — whichever the scenario math shows raises expected gross profit.

## Step 1 — Resolve the restaurant

Argument is the restaurant name fragment from the slash command (e.g. `/price-optimization wash-park` → `wash-park`).

Query Pathway-main Supabase:

```sql
SELECT restaurant_id, restaurant_name, business_id, address, timezone, active_status
FROM restaurant_locations
WHERE restaurant_name ILIKE '%<arg>%'
  AND active_status = true
LIMIT 5;
```

- One match → proceed.
- Multiple matches → ask user to pick.
- No matches → tell user and stop.

Save: `restaurant_id`, `restaurant_name`, `address`, `business_id` for later steps.

## Step 2 — Pull unit volumes (clean evidence)

```sql
SELECT
  menu_item,
  SUM(qty) AS annual_units,
  SUM(net_price) AS annual_revenue,
  COUNT(DISTINCT business_date) AS days_sold
FROM order_actual
WHERE restaurant_id = '<id>'
  AND business_date >= CURRENT_DATE - INTERVAL '12 months'
  AND (void_flag IS NULL OR void_flag IN ('false','f'))
GROUP BY menu_item
HAVING SUM(qty) >= 100   -- filter noise / rare items
ORDER BY annual_revenue DESC
LIMIT 30;
```

This is the candidate set — items the restaurant actually sells in volume. **Do NOT compute average prices from this query for any analytical purpose.** `annual_revenue` is for revenue-share ranking only.

## Step 3 — Scrape the restaurant's own current menu prices

Chain to `/pathway-browse` in cloud mode. The restaurant's actual menu lives on their own website, NOT on aggregators (Otter/UberEats apply markups that contaminate the read).

Workflow:

1. Invoke the Skill tool with `pathway-browse` and instruct it to start a cloud session named `price-opt`.
2. Drive the cloud browser to the restaurant's website (try `https://<restaurant-domain>/menu` patterns; if unknown, ask the user once for the URL).
3. Extract menu items + prices via `js(...)`. Template extraction:

```python
BU_NAME=price-opt browser-harness -c "
import json
items = js('''
const out = [];
document.querySelectorAll('*').forEach(el => {
  const t = (el.textContent || '').trim();
  if (/^\\\$\\d{1,2}(\\.\\d{2})?(\\/\\\$\\d{1,2}(\\.\\d{2})?)?\$/.test(t) && el.children.length === 0) {
    let p = el.parentElement;
    for (let i = 0; i < 4 && p; i++) {
      const heading = p.querySelector('h1,h2,h3,h4,h5,h6,strong,b');
      if (heading) {
        const name = heading.textContent.trim();
        if (name && name.length < 80 && name !== t) {
          out.push({name, price: t});
          break;
        }
      }
      p = p.parentElement;
    }
  }
});
return out;
''')
print(json.dumps(items, indent=2))
"
```

Save to `/tmp/<restaurant>-own-menu.json`.

**Quality check:** if the extraction returns fewer items than the unit-volume query, the page is JS-rendered late or has a non-standard structure. Take a screenshot, adapt the JS selector, retry once. If still failing, ask the user for the menu URL or a PDF path.

## Step 4 — Identify competitors via pathway-browse

Same cloud session. Drive Google Maps to the restaurant's `address` from Step 1, search for the concept (e.g., "healthy bowls" / "specialty coffee" / "burgers" — pick from the top categories in the unit-volume query).

```python
BU_NAME=price-opt browser-harness -c "
new_tab('https://www.google.com/maps/search/healthy+bowl+restaurants/@<lat>,<lon>,14z')
wait_for_load()
import time; time.sleep(4)
# Extract competitor names + maps URLs from the results panel
results = js('''
const cards = document.querySelectorAll('[role=\"feed\"] [role=\"article\"]');
return Array.from(cards).slice(0, 6).map(c => {
  const link = c.querySelector('a[href*=\"/maps/place/\"]');
  const name = c.querySelector('[class*=\"fontHeadlineSmall\"]')?.textContent?.trim();
  return {name, url: link?.href};
}).filter(x => x.name);
''')
print(json.dumps(results, indent=2))
"
```

- Skip the target restaurant itself (match by name).
- Pick top 3–5 by review count or relevance.
- Present the list to the user for confirmation before scraping each.

## Step 5 — Scrape each competitor

For each confirmed competitor URL (their own website, not Google Maps), drive the cloud browser and extract the menu the same way as Step 3. Save outputs as `/tmp/<restaurant>-comp-<n>.json`.

If a competitor's website doesn't expose prices cleanly, fall back to scraping their direct order page (`order.<domain>` / `<domain>/order`). Do NOT use aggregator (Uber Eats / DoorDash / Otter) URLs — markups distort the comparison.

## Step 6 — Item matching + scenario math

For each item in the unit-volume query (Step 2):

1. **Match to a competitor item** — use category heuristics + LLM judgment:
   - Smoothie → competitor's comparable smoothie (volume tier match)
   - Latte (size X) → competitor's latte at the same size
   - Bowl → competitor's bowl in the same protein/style tier
   - Salad → competitor's salad in the same protein tier
   - If no clean match → exclude this item from analysis (no comp anchor)

2. **Define plausible price range:**
   - `floor` = MIN(current_price × 0.80, min(competitor_prices) × 0.95)
   - `ceiling` = MAX(current_price × 1.15, max(competitor_prices) × 1.10)
   - This bounds the sweep so we don't propose absurd numbers.

3. **Sweep candidate prices** in 2.5% steps from floor to ceiling.

4. **For each (candidate_price, elasticity) cell** where elasticity ∈ {−0.57, −0.81, −0.92}:
   ```
   pct_change = (candidate_price - current_price) / current_price
   pct_volume_change = elasticity × pct_change    # negative elasticity → opposite-direction volume move
   new_volume = current_annual_units × (1 + pct_volume_change)
   new_revenue = new_volume × candidate_price
   # Food cost held constant per unit (we don't have item-level FC reliably).
   # Use category default FC% (smoothies 28%, lattes 12%, bowls 25%, salads 20%, other 22%).
   new_gp = new_revenue × (1 - food_cost_pct)
   gp_delta = new_gp - current_gp
   ```

5. **Pick the candidate price** that maximizes expected GP **under the conservative band (−0.92)**. If the chosen price ≈ current price (within ±2%), record "no change" for this item.

6. **Rank items by absolute |gp_delta|.** Top 1–2 with positive delta become the recommendation. Direction (up vs down) is whatever the math says.

## Step 7 — Build scenarios for the report

For each recommended item, produce a small scenario table:

| Scenario | Volume change | New revenue | GP delta |
|---|---|---|---|
| Optimistic (−0.57) | … | … | … |
| Moderate (−0.81) | … | … | … |
| Conservative (−0.92) | … | … | … |

Use these to frame the "if sales hold / drop X%" narrative in the recommendation cards.

## Step 8 — Render PDF

Read `~/.claude/skills/price-optimization/report-template.html` and substitute placeholders. The template uses Python `str.format(...)`-style `{placeholder}` markers.

Required placeholders:
- `{restaurant_name}`, `{report_date}`, `{addresses}`
- `{short_version_intro}` — 2-line setup
- `{headline_box_text}` — the green callout describing the central finding
- `{recommendations_html}` — one card per recommended item (1–2 cards)
- `{scenarios_html}` — sensitivity table
- `{competitor_tables_html}` — one h3 + table per competitor category
- `{insights_bullets_html}` — "what this tells us" 3–5 bullets
- `{risks_html}` — risks & how to manage
- `{appendix_sources_html}` — list of URLs scraped

Use the helper:

```bash
python3 ~/.claude/skills/price-optimization/render.py \
  --template ~/.claude/skills/price-optimization/report-template.html \
  --data /tmp/<restaurant>-report-data.json \
  --output ~/Documents/<restaurant>-pricing.pdf
```

The helper substitutes, writes the HTML to a temp file, and shells out to Chrome headless for PDF.

## Step 9 — Debate & refine via `/debate`

After the first PDF renders:

1. Formulate the proposition in one sentence — e.g., *"<Restaurant> should lower Cobb Salad from $20.00 to $17.50 starting <date>, with a pre-registered rollback rule."*
2. Invoke `/debate` (chain via Skill tool):
   - `reset` debate state
   - `role` brief: tell codex to read the PDF at `~/Documents/<restaurant>-pricing.pdf` and argue adversarially against the proposition. Use the briefing template inside the debate skill.
3. Open with strongest argument (the scenario math). Run the debate per the debate skill's own stopping conditions — let it conclude naturally (codex concedes, Claude concedes, substantive convergence, or the debate skill's internal stop).
4. Read the transcript at `/tmp/claude-debate/transcript.md`.
5. **Decision:**
   - Codex conceded → keep the report as-is.
   - Claude conceded a real flaw → fix the report-data JSON, re-render PDF.
   - Impasse → append codex's strongest residual objection to the Risks section, re-render.
6. Save final PDF to `~/Documents/<restaurant>-pricing.pdf`. Copy debate transcript to `~/Documents/<restaurant>-pricing-debate.md`.

## Step 10 — Report back to the user

Tell the user:
- Path to the final PDF
- The 1–2 recommended changes (item, current → new price, expected GP delta)
- Whether the debate produced any refinements
- Path to debate transcript

Do **not** narrate the steps you ran. The user knows what the skill does.

---

## Failure modes

| Symptom | Cause | Fix |
|---|---|---|
| Multiple restaurants match the name | Ambiguous arg | Ask user to disambiguate by location or restaurant_id |
| Step 2 returns < 5 items | Restaurant has no recent sales or wrong restaurant_id | Halt, tell user |
| Step 3 scrape returns empty / wrong items | Website is JS-rendered late, or non-standard structure | Take screenshot, adapt JS selector, retry once. Then ask user for menu URL |
| Step 4 finds no competitors | Address geocoding off, or thin local market | Ask user for 2–3 competitor URLs directly |
| Step 5 returns aggregator-marked-up prices | Scraping wrong URL | Restart with direct website URL only |
| Step 6 recommends absurd price (e.g. $50 latte) | Sweep bounds too wide or elasticity sign flipped | Verify floor/ceiling math; clamp output |
| Step 8 Chrome PDF render fails | Chrome not at `/Applications/Google Chrome.app/...` | Check `which chromium google-chrome`; update render.py path |
| Step 9 codex starts writing code on `/goal`-style turn | `/goal` syntax in debate.py role brief | Avoid `/goal` literal in role text |
| Page breaks ugly in final PDF | Long card or table forced mid-page | Trim card content; ensure `.card { page-break-inside: avoid }` |

## What this skill does NOT do

- Does not propose new database schema or migrations
- Does not write to `restaurant_config` or any other Pathway table
- Does not run experiments — only produces recommendations
- Does not store competitor URLs between runs (re-discovered each run via Step 4)
- Does not call WebSearch or WebFetch
