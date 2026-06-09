# Automated PR review bot retriggering

Use this when the user needs Claude/Devin-style bot reviews on the same PR after a squash/amend/force-push.

## Pattern

1. Verify the PR and current head SHA:
   - `gh pr view <pr> --json number,url,state,headRefName,baseRefName,commits,reviews,comments,statusCheckRollup`
   - Confirm the PR has the intended single/current commit before asking bots to review.

2. Prefer same-PR retriggering before opening a duplicate PR:
   - If a PR already exists for the branch, reuse it.
   - Update the title/body if needed.
   - Close and reopen only when the user explicitly wants automation retriggered or reviewer apps appear stale.

3. To retrigger on the same PR:
   - `gh pr close <pr> --comment "Temporarily closing/reopening to retrigger automated reviews on the latest commit."`
   - `gh pr reopen <pr>`
   - Add a separate explicit comment, because multi-command shell quoting can swallow bot mentions:
     ```
     @claude review

     @devin review

     Please review the latest commit on this PR: <short-sha>.
     ```
   - Also try formal reviewer requests when the bots are requestable users:
     - `gh pr edit <pr> --add-reviewer devin-ai-integration`
     - `gh pr edit <pr> --add-reviewer claude`

4. Verify actual bot activity, not just that commands succeeded:
   - Check latest comments/reviews and commit OIDs:
     `gh pr view <pr> --json comments,reviews,statusCheckRollup`
   - A stale review may be attached to an older commit even if the PR has a newer one.
   - Claude may appear as a check-run comment rather than a formal PR review.
   - Devin may not post a fresh review after close/reopen/comment; it may require a new SHA or app-side retrigger.

5. If a bot still does not wake up:
   - Report that clearly.
   - Only create a harmless amended commit/new SHA if the user approves or explicitly asks for forced bot retriggering.
   - Do not create fake churn silently.

## Pitfalls

- Do not open duplicate PRs just to trigger automation unless the user explicitly asks. Reuse the existing PR first.
- Do not assume `gh pr comment` worked if mixed with other heredoc/quoted shell commands; verify the comment is visible.
- Do not report "Devin reviewed the latest commit" unless the `reviews[].commit.oid` or the review body confirms the current SHA.
- CI may be retriggered by close/reopen. If it fails, inspect the failure and distinguish PR-related failures from unrelated existing suite failures.