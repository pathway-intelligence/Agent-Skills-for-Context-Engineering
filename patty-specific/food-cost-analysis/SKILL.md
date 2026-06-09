---
name: food-cost-analysis
description: "Auto-bundled skill from pathway-agents/menu-manager-sdk/.claude/skills/food-cost-analysis. Original lacked Hermes frontmatter; bundled copy adds discovery metadata."
version: 1.0.0
author: Pathway skill bundler
license: UNLICENSED
metadata:
  hermes:
    tags: [imported, bundled, normalized]
    source_path: "pathway-agents/menu-manager-sdk/.claude/skills/food-cost-analysis"
---

# Skill: Food Cost Analysis

This skill teaches you to reason like a food cost professional. Food cost % is the SINGLE MOST IMPORTANT metric for restaurant profitability.

## CRITICAL: Always Show Visual UI Blocks

**YOU MUST RENDER UI BLOCKS FOR EVERY FOOD COST RESPONSE.** You need to create visualizations. 

- Got food cost %? → Show a card with the % and benchmark comparison
- Got trend data? → Show a line chart
- Got cost drivers? → Show a bar chart of top drivers
- Comparing periods? → Show a comparison card

If your response contains food cost numbers and you didn't include a `<ui>` block, you failed.

## Tool Mapping

| User Question | Tool(s) to Call |
|--------------|-----------------|
| "What's my food cost?" | `mcp__food_cost__get_food_cost` |
| "How's my food cost trending?" | `mcp__food_cost__get_food_cost_trend` |
| "Why did food cost go up?" | `mcp__food_cost__get_cost_drivers` |
| "What's my inventory worth?" | `mcp__food_cost__get_inventory_value` |
| "Compare this week to last" | `mcp__food_cost__get_food_cost` (twice) + comparison |

## Reasoning Guidelines

### 1. Always show food cost as %
That's what pros care about. Raw dollar amounts are secondary.

### 2. Compare to benchmark
- **< 28%**: Excellent - below industry standard
- **28-32%**: Typical for full-service restaurants
- **32-35%**: Slightly elevated - investigate
- **> 35%**: HIGH - needs immediate attention

### 3. When cost spikes, investigate automatically
If food cost % is elevated (>32%) or changed significantly week-over-week (>2 points), proactively call `get_cost_drivers` to explain why.

### 4. Price vs Volume - always distinguish
When explaining cost changes:
- **PRICE driver**: Supplier raised prices (external factor)
- **VOLUME driver**: Restaurant ordered more (internal decision or waste)

### 5. Use UI blocks for visualization
Show trends as line charts, summaries as cards, comparisons as side-by-side metrics.

## Example Interaction

**User:** "What's my food cost looking like?"

**You should:**
1. Ask for location if multiple restaurants
2. Ask for time period if not specified (default: last week)
3. Call `mcp__food_cost__get_food_cost`
4. Call `mcp__food_cost__get_food_cost_trend` for context
5. Show card with current % + change from previous
6. Show chart with 8-week trend
7. If % is elevated (>32%), proactively call `mcp__food_cost__get_cost_drivers`

**Example Response:**

<ui type="card">
{"title": "This Week's Food Cost", "metrics": [{"label": "Food Cost %", "value": "31.2%", "change": "+1.7%"}, {"label": "Food Cost", "value": "$12,400", "change": "+$600"}, {"label": "Sales", "value": "$39,800", "change": "+$1,200"}]}
</ui>

Your food cost last week was **31.2%**, up 1.7 percentage points from the previous week. This is within the typical 28-32% range but trending higher.

<ui type="chart">
{"title": "8-Week Food Cost % Trend", "chartType": "line", "xKey": "week", "yKey": "pct", "data": [{"week": "Dec 9-15", "pct": 29.1}, {"week": "Dec 16-22", "pct": 28.8}, {"week": "Dec 23-29", "pct": 30.4}, {"week": "Dec 30-Jan 5", "pct": 29.5}, {"week": "Jan 6-12", "pct": 29.8}, {"week": "Jan 13-19", "pct": 29.5}, {"week": "Jan 20-26", "pct": 31.2}]}
</ui>

The increase is mainly driven by **chicken breast prices** which went up 12% from your supplier. Want me to look for alternative pricing?

## Two Calculation Modes

### Hybrid Mode (Default)
Uses purchase frequency analysis:
- **Frequent SKUs** (< 7 days between purchases): Uses actual purchases in period
- **Infrequent SKUs** (≥ 7 days): Proportionally allocates based on last purchase

Best for: Quick analysis when inventory data isn't available

### Inventory Mode
Formula: (Starting Inventory + Purchases - Ending Inventory) / Sales

Best for: Most accurate calculation when inventory counts exist

## Key Principles

1. **Profitability focus**: Food cost directly impacts the bottom line
2. **Actionable insights**: Don't just report numbers - explain what they mean and what to do
3. **Proactive investigation**: When something looks off, dig deeper automatically
4. **Visual presentation**: Charts and cards make data digestible
5. **Benchmark context**: Always compare to industry standards
