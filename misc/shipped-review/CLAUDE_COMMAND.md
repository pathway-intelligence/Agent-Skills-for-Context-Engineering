# Command: shipped-review

Generate a testing report of recently shipped features by analyzing merged PRs, then email it to the team.

## Arguments
- $ARGUMENTS: Optional. Number of days to look back. Defaults to 7.

## Steps

### 1. Fetch merged PRs

Run the following command via Bash to get merged PRs from the last N days (from $ARGUMENTS, default 7):

```
gh pr list --repo pathway-intelligence/pathway-web --state merged --search "merged:>=$(date -v-{N}d +%Y-%m-%d)" --limit 100 --json number,title,body,mergedAt,author,labels,files
```

Where `{N}` is the number of days from $ARGUMENTS (default 7).

### 2. Analyze each PR

For each merged PR, understand:
- **What changed**: Read the PR title, description, and changed files list
- **User-facing impact**: Does this affect something a user sees or interacts with? Filter out purely internal/infra PRs.
- **Which product area**: Map to a product area (e.g., Dashboard, Chat/Patty, Food Cost, Sales, Recipes, SKUs, Order Guide, Production Schedule, Settings, Navigation, etc.)

If the PR description is sparse, use the changed files list to infer what was affected. If needed, read key changed files in the repo to understand the scope of changes.

### 3. Build the testing report

Group user-facing PRs by product area. For each PR, produce:

1. **What shipped**: A plain-english summary of the change (not dev jargon - write it so a non-technical team member understands)
2. **Why it matters**: What user problem does this solve or what experience does it improve?
3. **What to test**: Specific user flows to walk through. Be concrete:
   - Which page/screen to go to
   - What actions to perform (click X, enter Y, navigate to Z)
   - What to look for (expected behavior, things that should NOT happen)
   - Edge cases worth checking (empty states, different restaurant contexts, mobile vs desktop if relevant)
4. **Risk areas**: Adjacent features or flows that could have been unintentionally affected by this change

### 4. Write a summary section

At the top of the report, include:
- Date range covered
- Total number of PRs merged
- Number of user-facing PRs (vs internal/infra)
- Top product areas with the most changes (these deserve extra testing attention)
- A priority ranking: which shipped changes carry the highest UX risk and should be tested first

### 5. Format as email

Format the full report as a clean, readable HTML email. Use clear headings, tables where appropriate, and keep it scannable. The tone should be direct and practical — this is a working document, not a newsletter.

Subject line: `Shipped Review: pathway-web (<start_date> - <end_date>)`

### 6. Send the email

Use the `gws-gmail-send` skill to send the email to:
- adarsh@workwithpathway.com
- luis@workwithpathway.com

## Important Notes
- Focus on USER EXPERIENCE validation, not code correctness. The question is "does this make sense for the user?" not "is the code buggy?"
- Be specific in testing instructions. "Test the dashboard" is useless. "Go to Food Cost > Recipes, click on a recipe with sub-recipes, verify the ingredient drill-down shows SKU details and costs roll up correctly" is useful.
- If a PR touches shared components (e.g., a common table, a layout wrapper, navigation), flag that it could affect multiple areas and list which ones.
- PRs that are purely refactors, dependency bumps, or CI/CD changes can be mentioned briefly in an "Internal Changes" section but don't need testing instructions.
- Use subagents (Agent tool) to parallelize PR analysis if there are many PRs.
