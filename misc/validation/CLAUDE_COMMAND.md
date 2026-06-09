# Command: validation

Analyze recently merged PRs, assess their impact, and create Linear validation tickets.

$ARGUMENT optionally specifies a time range (e.g., "1 week", "3 days", "since 2026-03-01") or PR numbers. If empty, defaults to the last 2 weeks.

## Instructions

### 1. Fetch merged PRs

Use the Bash tool to run `gh pr list` against this repo:

```
gh pr list --state merged --limit 30 \
  --json number,title,author,mergedAt,headRefName,additions,deletions,changedFiles \
  --jq '.[] | select(.mergedAt >= "<since_date>")' \
  -R pathway-intelligence/pathway-web
```

If $ARGUMENT specifies PR numbers, fetch only those PRs instead.

Calculate `<since_date>` from $ARGUMENT (default: 2 weeks ago). Format as ISO date.

### 2. Analyze each PR's diff

For each merged PR, fetch the diff stats:

```
gh pr diff <number> --stat
```

Also fetch the PR body for context:

```
gh pr view <number> --json body,title,labels
```

Use subagents (Agent tool with subagent_type "general-purpose") to analyze multiple PRs in parallel when there are more than 3.

### 3. Classify each PR

For each PR, determine:

- **Change size**: S / M / L / XL based on:
  - S: < 50 lines changed, 1-2 files
  - M: 50-200 lines, 3-5 files
  - L: 200-500 lines, 5-10 files
  - XL: 500+ lines or 10+ files

- **Change type** (can be multiple):
  - `ui` — Visual/layout changes, new pages, component changes
  - `data` — Database queries, data transformations, API calls
  - `logic` — Business logic, calculations, state management
  - `config` — Configuration, environment, build changes
  - `fix` — Bug fixes
  - `refactor` — Code restructuring without behavior change

- **Validation priority**: critical / high / medium / low based on:
  - `critical` — New user-facing features, payment/cost calculations, data mutations
  - `high` — UI changes to existing flows, API integrations, auth changes
  - `medium` — Bug fixes, moderate UI tweaks, new non-critical pages
  - `low` — Refactors, config changes, test-only changes, documentation

- **Suggested validation steps**: 2-5 concrete steps a human should manually test

### 4. Present summary and ask for input

Present all PRs in a table:

```
| PR | Title | Size | Type | Priority | Author |
|----|-------|------|------|----------|--------|
```

Then ask the user:
1. Which PRs should get validation tickets? (default: all critical + high priority)
2. Whether to adjust any priority levels
3. Whether any PRs should be grouped into a single validation ticket (e.g., related PRs)
4. Who should be assigned (if anyone)

Use the AskUserQuestion tool for this interaction.

### 5. Create Linear validation tickets

For each selected PR (or group of PRs), create a Linear issue using `mcp__linear-server__create_issue` with:

- **Team ID**: `c7caa2cd-a90e-488f-b21d-55ebb3c4c04b` (Pathway AI)
- **Project ID**: `c96225c1-b4ee-4299-97e7-dfc1824819c0` (Pathway Web)
- **Title**: `[Validation] <PR title>` (or `[Validation] <grouped description>` for grouped PRs)
- **Description** (markdown):
  ```
  ## What to validate
  <Brief description of what changed and why it needs validation>

  ## PRs included
  - #<number> — <title> (merged <date>) — <link>

  ## Change details
  - **Size**: <S/M/L/XL> (<additions>+ / <deletions>-)
  - **Type**: <change types>
  - **Priority**: <priority>

  ## Validation steps
  1. <step 1>
  2. <step 2>
  ...

  ## What to look for
  - <specific things that could go wrong>
  - <edge cases to test>
  ```
- Do NOT set priority or labels unless the user specifies them

### 6. Summary

After creating tickets, present:
- List of created tickets with their Linear URLs/identifiers
- Total count of validation items created
- A reminder of which PRs were skipped and why (if any)
