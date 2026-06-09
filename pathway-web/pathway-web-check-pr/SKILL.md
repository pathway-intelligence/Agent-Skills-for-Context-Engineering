---
name: check-pr
description: |
  Use when the user says "check pr", "address pr comments", "handle pr feedback",
  or wants to review and fix PR comments. Fetches latest PR comments, triages
  actionable vs noise, makes code fixes, commits, pushes, and replies.
---

# Check PR

Fetch the current branch's PR comments, triage them, fix actionable issues, commit, push, and reply.

---

## Step 1: Find the PR

```bash
gh pr view --json number,url,headRefName --jq '{number,url,headRefName}'
```

If no PR exists for the current branch, tell the user and stop.

---

## Step 2: Fetch all comments

Fetch three comment sources in parallel:

```bash
# Inline review comments
gh api repos/{owner}/{repo}/pulls/{number}/comments --paginate

# Review-level comments (approve/request changes/comment)
gh api repos/{owner}/{repo}/pulls/{number}/reviews --paginate

# Issue-level comments
gh api repos/{owner}/{repo}/issues/{number}/comments --paginate
```

---

## Step 3: Filter noise

**Skip these bot comments entirely — never address them:**
- `vercel[bot]` — deployment status
- `supabase[bot]` — branch preview status
- `greptile-apps[bot]` — trial/billing notices

**Bot reviews to READ but triage (not auto-skip):**
- `claude[bot]` — Claude Code PR reviews
- `devin-ai-integration[bot]` — Devin reviews
- `chatgpt-codex-connector[bot]` — Codex reviews

**Human comments: always read and address.**

---

## Step 4: Identify what's new

Track which comments have already been addressed by comparing against previous commits.
A comment is **new** if it was created after the last commit that mentioned "review" or "Fix" in its message,
OR if it hasn't been resolved/replied to.

Quick heuristic: compare `comment.created_at` against `git log --format='%aI' -1` (last push time).
Comments older than the last push were likely already addressed in a previous cycle.

---

## Step 5: Triage each new comment

For each new comment, classify as one of:

| Category | Action | Examples |
|----------|--------|----------|
| **Actionable bug** | Fix it | Race conditions, missing error handling, N+1 queries, security issues |
| **Actionable improvement** | Fix if low-effort | Missing null checks, unbounded queries, stale closures |
| **Already fixed** | Skip or reply "fixed in {sha}" | Issue was addressed in a previous commit |
| **Informational / analysis** | Skip | Notes about behavior, "worth noting" comments, design observations |
| **Nitpick / style** | Skip unless trivial | Naming preferences, comment style |
| **Won't fix** | Skip with reason | Suggestions that conflict with requirements or are overengineered |

**Decision rule:** Fix bugs and low-effort improvements. Skip everything else.
When in doubt about whether something is worth fixing, err toward fixing — it's cheaper than another review cycle.

---

## Step 6: Make fixes

For each actionable item:
1. Read the relevant file(s)
2. Make the fix
3. Group related fixes into a single commit

**Commit message format:**
```
Fix {reviewer} review: {brief summary}

Bug fixes:
- {description of each fix}

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>
```

Push after committing.

---

## Step 7: Reply to addressed comments

For each comment that was fixed, reply on the PR confirming the fix:

```bash
gh api repos/{owner}/{repo}/pulls/{number}/comments/{comment_id}/replies \
  -f body="Fixed in {commit_sha}: {brief description of what was changed}"
```

For issue-level comments that were addressed, reply on the issue thread:

```bash
gh api repos/{owner}/{repo}/issues/{number}/comments \
  -f body="Addressed {reviewer}'s feedback in {commit_sha}:
- {fix 1}
- {fix 2}"
```

**Do NOT reply to:**
- Comments you skipped (informational, nitpicks, won't-fix)
- Bot noise (vercel, supabase, greptile billing)
- Comments that were already resolved

---

## Step 8: Report

Output a summary:

```
PR #{number} check complete:
- {N} new comments found
- {X} fixed (list brief descriptions)
- {Y} skipped (informational/already fixed/nitpick)
- Pushed {commit_sha}
```

If no new comments were found: `PR #{number}: No new comments to address.`

---

## Important Rules

- **Read the FULL comment before deciding.** Bot reviewers often mix valid bugs with noise in one comment.
- **Don't over-fix.** Info notes, analysis comments, and "consider" suggestions are not bugs.
- **Don't reply to things you didn't fix.** Unnecessary replies create noise.
- **Group fixes into one commit per review cycle.** Don't create 10 tiny commits.
- **Never force-push or amend.** Always create new commits.
