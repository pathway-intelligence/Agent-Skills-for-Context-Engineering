# Command: bugbash-report

Generate a detailed bug bash report from Linear tickets labeled "Bug bash".

## Arguments
- $ARGUMENTS: Optional. A date in YYYY-MM-DD format. If not provided, use today's date.

## Steps

### 1. Fetch tickets
- Use the `mcp__linear-server__list_issues` tool with these parameters:
  - `label`: `Bug bash`
  - `team`: `Pathway AI`
  - `createdAt`: The target date (from $ARGUMENTS or today)
  - `limit`: `250`
  - `orderBy`: `createdAt`

### 2. Get full details
- For any tickets where the description is sparse or screenshot-only, use `mcp__linear-server__get_issue` to fetch the full details.
- Collect for each ticket: ID, title, full description, priority, assignee, status.

### 3. Categorize tickets
Group every ticket into these categories:
1. **Scroll & Layout Bugs** — broken scroll, overflow, layout issues
2. **Default State & View Issues** — wrong defaults on page load
3. **Button Placement & Visibility** — buttons hard to find or misplaced
4. **Terminology & Copy** — confusing labels, wording, naming
5. **UX Flow & Navigation** — broken user journeys, dead ends, wrong navigation behavior
6. **Visual Polish & Styling** — cosmetic/aesthetic issues
7. **Validation & Data Integrity** — missing validation, bad data allowed
8. **Performance** — slow load times, lag
9. **Patty (AI Agent) Enhancements** — improvements to chat, agent tools, agent output
10. **Feature Additions** — net-new functionality requests
11. **Bugs (Functional)** — actually broken functionality
12. **Product / UX Redesign** — larger UX changes needing design discussion

### 4. Write the document
- Create a markdown file at `docs/bug-bash-<date>.md`
- For each category, create a table with columns: Ticket ID, Page/Area, What to Fix
- The "What to Fix" column must contain **specific, actionable instructions** — not just a restatement of the problem
- At the end, add a "Recommended Fix Order" section that batches work into phases:
  - Batch 1: Quick UI wins (scroll, defaults, copy, small fixes)
  - Batch 2: UX flow fixes and validation
  - Batch 3: Performance
  - Batch 4: Patty/agent enhancements
  - Batch 5: Feature additions
  - Batch 6: Redesigns (need design discussion first)

### 5. Summary
- Present a concise summary to the user showing:
  - Total ticket count
  - Count per category
  - Top priority items
  - Recommended fix order

## Team Info
- Team: Pathway AI
- Team ID: c7caa2cd-a90e-488f-b21d-55ebb3c4c04b

## Important Notes
- Use subagents (Task tool) if the ticket data is too large to process in the main context
- Read ALL ticket data before summarizing — do not skip any tickets
- Every ticket must appear in exactly one category
- If a ticket could fit multiple categories, pick the most actionable one
