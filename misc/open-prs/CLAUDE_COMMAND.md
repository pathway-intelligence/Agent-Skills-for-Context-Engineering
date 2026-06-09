# Command: open-prs

List all open PRs in the pathway-web repo from the last N days.

## Arguments
- $ARGUMENTS: Optional. Number of days to look back. Must be `7` (default) or `14`.

## Steps

### 1. Fetch open PRs

Run the following command via Bash to get open PRs from the last N days (from $ARGUMENTS, default 7):

```
gh pr list --repo pathway-intelligence/pathway-web --state open --json number,title,author,createdAt,headRefName --limit 100 | jq --arg since "$(date -v-{N}d +%Y-%m-%d)" '[.[] | select(.createdAt >= $since)]'
```

Where `{N}` is the number of days from $ARGUMENTS (default 7). Only accept 7 or 14 as valid values.

### 2. Display as a table

Present the results as a markdown table with these exact columns:

| # | Title | Author | Created | Branch |
|---|-------|--------|---------|--------|

- **#**: PR number
- **Title**: PR title
- **Author**: GitHub login
- **Created**: Date formatted as `Mon D` (e.g. `Mar 9`)
- **Branch**: Branch name in backticks

Sort by most recent first (descending by created date).

### 3. Summary line

Above the table, include a one-line summary: **"X open PRs in the last N days"**

### 4. Create Linear tickets for PR reviews

For each open PR, create a Linear issue using `mcp__linear-server__save_issue`:

- **title**: "Review PR #{number}: {PR title}"
- **description**: "PR: {PR URL}\nAuthor: {author}\nBranch: {branch}"
- **team**: `c7caa2cd-a90e-488f-b21d-55ebb3c4c04b` (Pathway AI)
- **labels**: `["pr-review"]`
- **state**: `Todo`
- **cycle**: current cycle number (fetch via `mcp__linear-server__list_cycles` with teamId `c7caa2cd-a90e-488f-b21d-55ebb3c4c04b` and type `current`)
- **assignee**: `me`
- **priority**: `2` (High)

Do NOT set a project.

Before creating, check for existing open tickets with the `pr-review` label (using `mcp__linear-server__list_issues`) to avoid duplicates. Match by PR number in the title.

After creating, add a **Ticket** column to the table showing the Linear ticket identifier (e.g. PAT-XXX).

## Important Notes
- Do NOT analyze, review, or comment on the PRs. Just list them.
- If there are no open PRs in the time range, say so.
- If the user passes an argument other than 7 or 14, default to 7 and mention you did so.
