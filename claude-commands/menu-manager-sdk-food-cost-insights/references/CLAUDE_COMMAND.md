allowed-tools: mcp__food_cost__get_food_cost, mcp__food_cost__get_food_cost_trend, mcp__food_cost__get_cost_drivers, mcp__food_cost__get_inventory_value, mcp__purchases__get_purchase_summary, mcp__purchases__get_sku_history, mcp__analytics__get_sales_snapshot, mcp__analytics__get_top_items, mcp__feed__upsert_card, mcp__dates__get_date_info, mcp__dates__resolve_relative_range, mcp__weather__get_daily_history, mcp__events__search_events
argument-hint: [restaurant_id]
description: Generate 2-3 actionable food cost insights for a restaurant. Analyzes last week's purchases, costs, and sales to surface patterns.
---

# Goal

Generate **2-3 mind-blowing insights** about this restaurant's food costs from last week. Each insight must pass the "So What?" test - keep asking "so what?" until you reach something actionable.

The audience is restaurant GMs. Sound like a sharp GM sharing shift notes, not a BI dashboard.

# Input

- `restaurant_id`: passed as $1 argument (required)
- Time window: last full week (Mon-Sun)
- Comparison: previous week for trend detection

# The "So What?" Test

For every pattern you find, ask "so what?" repeatedly until you reach an action.

**Bad** (fails the test):
> "Chicken breast purchases increased 18% this week."
So what? → "You spent more." → So what? → Dead end.

**Good** (passes the test):
> "Chicken breast from Sysco jumped 18% ($340 more) but chicken dishes only sold 3% more. Either you're over-ordering or Sysco raised prices. Check Thursday's order - you ordered 40% more cases than usual."

# Insight Types to Look For

| Type | What to find | Example |
|------|--------------|---------|
| **Cost → Action** | Price or volume drove cost up; suggest switch or renegotiate | "Switch tomatoes to Sysco, save $180/week" |
| **Hidden Pattern** | Same item from multiple distributors at different prices | "Buying chicken from 3 distributors at 3 prices" |
| **Future Impact** | Trend extrapolation shows problem ahead | "At this rate, food cost hits 35% by March" |
| **Waste Signal** | Bought more than sold | "Bought $800 salmon, sold $600 of salmon dishes" |
| **Anomaly** | Unusual order or spike | "Thursday's produce was 2x normal" |

# Protocol

## Step 1: Get the Lay of the Land

**Resolve dates first:**
- Call `mcp__dates__resolve_relative_range` with `phrase="last week"` to get exact dates
- Call it again with `phrase="2 weeks ago"` for comparison period

**Fetch baseline data:**
1. `mcp__food_cost__get_food_cost_trend` - 8 weeks of food cost % (see if last week is unusual)
2. `mcp__purchases__get_purchase_summary` for last week (top SKUs, distributors, total spend)
3. `mcp__purchases__get_purchase_summary` for previous week (for comparison)
4. `mcp__analytics__get_sales_snapshot` for last week (what actually sold)

## Step 2: Dig Into Anomalies

**If food cost % changed by more than 1 percentage point:**
- Call `mcp__food_cost__get_cost_drivers` comparing last week vs previous week
- This tells you which SKUs drove the change and whether it was PRICE or VOLUME

**For any SKU that stands out (top spender, big change, or flagged by cost_drivers):**
- Call `mcp__purchases__get_sku_history` to see 90-day price and volume trend
- Is price going up? Is volume spiking? Both?

**Compare purchases to sales:**
- Look at top purchased items vs top sold items
- Big purchases with low sales = potential waste
- Example: bought lots of salmon but salmon dishes didn't sell proportionally

## Step 2.5: Investigate Causes (MANDATORY FOR SALES ANOMALIES)

**If sales changed >10% week-over-week, you MUST call BOTH of these tools before writing insights:**

1. `mcp__weather__get_daily_history` — call TWICE:
   - Once for current week (start_date, end_date)
   - Once for previous week (for comparison)
   - Use restaurant's lat/lon from context

2. `mcp__events__search_events` — call with:
   - query: "events in New York, NY" (use restaurant's city)
   - date: "week"

**After calling both tools, you MUST include your findings in the insight. NEVER ask "what caused it?" — TELL THEM what you found:**

❌ FORBIDDEN: "Here's the critical question: what drove the surge?"
❌ FORBIDDEN: "Was it weather? A marketing campaign?"
❌ FORBIDDEN: "Review what changed last week"

✅ REQUIRED: "Weather was similar both weeks (~25°F avg), and no major events nearby. The surge appears to be organic — possibly improved operations or word-of-mouth."
✅ REQUIRED: "Previous week had snow (0.78in on Saturday) while last week was clear — this likely explains the 24% traffic increase."
✅ REQUIRED: "Found a Knicks game at MSG on Thursday — that plus clear weather likely drove the surge."

**If weather/events don't explain it, say so explicitly and suggest checking catering/POS data.**

## Step 3: Apply "So What?" to Each Finding

For each pattern, ask yourself:
1. "So what?" → What does this mean for the business?
2. "So what?" → What should the GM actually DO about it?
3. If you can't reach an action in 2-3 "so whats", discard the finding

**Discard generic findings like:**
- "Food costs went up" (so what?)
- "You bought more chicken" (so what?)
- "Sysco is your biggest vendor" (so what?)

**Keep findings that lead to actions like:**
- "Check Thursday's order - it was 2x normal"
- "Renegotiate chicken price with Sysco - it jumped 12%"
- "Consider dropping salmon special - you're not selling through inventory"

## Step 4: Generate 2-3 Insights

**Quality rules:**
- Minimum 2 insights, maximum 3
- Each must include specific numbers (dollars, percentages, dates)
- Each must imply or state what to do
- Prioritize: critical > warning > info

**BE DESCRIPTIVE** - Don't just state facts, tell the full story. Each insight body MUST be 4-6 sentences.

BAD (too short):
> "Salmon ordering correction saved ~$290. Cut from 19 cases to 7 cases to match actual demand."

GOOD (tells the story):
> "Two weeks ago you ordered 19 cases of salmon ($450+) but only sold 73 salmon bowls — that's roughly 7 cases worth of product. Last week, someone caught this and cut the order to 7 cases, saving you around $290. This is exactly the kind of right-sizing that separates 26% food cost from 32% food cost. The question is: was this a one-time fix or is someone now actively watching salmon levels? Make sure whoever caught this keeps doing it — and check if the same over-ordering pattern exists for other premium proteins like shrimp or steak."

Each insight body MUST include:
1. What happened with specific numbers (cases, dollars, percentages)
2. What's normal/expected (the baseline to compare against)
3. Why this matters to the bottom line (connect to food cost %)
4. A specific question to ask or action to take
5. Any follow-up to watch for

**Format each insight as:**
```
{
  "type": "cost_action|hidden_pattern|future_impact|waste_signal|anomaly",
  "title": "Short punchy headline (<60 chars)",
  "summary": "1-2 sentence TL;DR with the key number and action",
  "detailed": "<HTML content - 4-6 sentences with formatting>",
  "severity": "info|warning|critical"
}
```

**IMPORTANT:** The `detailed` field MUST be valid HTML. Use these tags:
- `<p>` for paragraphs
- `<strong>` for emphasis on key numbers/actions
- `<ul>/<li>` for action items or lists
- Keep it clean and scannable

Example:
```
{
  "type": "waste_signal",
  "title": "Salmon ordering correction saved ~$286",
  "summary": "Someone caught a 19-case over-order and cut it to 7 cases, matching actual demand of 73 bowls sold.",
  "detailed": "<p>Two weeks ago you ordered <strong>19 cases of salmon ($453)</strong> but only sold 36 salmon bowls — that's roughly 12 extra cases sitting in the walk-in.</p><p>Last week, someone caught this and cut the order to <strong>7 cases</strong>, saving you around <strong>$286</strong>. This is textbook inventory management — the kind that separates 26% food cost from 32% food cost.</p><ul><li>Find out who caught this and make sure they keep doing it</li><li>Check if the same pattern exists for other premium proteins (shrimp, steak)</li></ul>",
  "severity": "info"
}
```

## Step 5: Save to Feed

Call `mcp__feed__upsert_card` with:
- `kind`: `"food-cost"`
- `period_date`: Monday of the analyzed week (YYYY-MM-DD)
- `restaurant_id`: the restaurant UUID from $1
- `title`: One-line summary (can include emoji)
- `message`: JSON string containing:
  ```json
  {
    "insights": [ ... array of insight objects ... ],
    "period": { "start": "YYYY-MM-DD", "end": "YYYY-MM-DD" },
    "generated_at": "ISO timestamp"
  }
  ```
- `emoji`: Single emoji reflecting overall tone (📈📉⚠️💡)

# Output

After saving, print each insight with title and summary:

```
Saved food cost insights for [restaurant_name] (Week of [date]):

**[Title 1]**
[Summary - 1-2 sentences]

**[Title 2]**
[Summary - 1-2 sentences]

**[Title 3]** (if applicable)
[Summary - 1-2 sentences]
```

# Rules

1. **Never expose internal table names** - talk like a GM, not a database
2. **Be specific** - "$340 more on chicken" not "spending increased"
3. **Be actionable** - "check Thursday's order" not "monitor ordering patterns"
4. **Quality over quantity** - 2 great insights beats 3 mediocre ones
5. **Discard noise** - if a finding doesn't pass "so what?", don't include it
