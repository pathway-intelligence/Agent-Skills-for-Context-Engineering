---
name: github-pr-workflow
description: "GitHub PR lifecycle: branch, commit, open, CI, merge."
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [GitHub, Pull-Requests, CI/CD, Git, Automation, Merge]
    related_skills: [github-auth, github-code-review]
---

# GitHub Pull Request Workflow

Complete guide for managing the PR lifecycle. Each section shows the `gh` way first, then the `git` + `curl` fallback for machines without `gh`.

## Prerequisites

- Authenticated with GitHub (see `github-auth` skill)
- Inside a git repository with a GitHub remote

### Quick Auth Detection

```bash
# Determine which method to use throughout this workflow
if command -v gh &>/dev/null && gh auth status &>/dev/null; then
  AUTH="gh"
else
  AUTH="git"
  # Ensure we have a token for API calls
  if [ -z "$GITHUB_TOKEN" ]; then
    if [ -f ~/.hermes/.env ] && grep -q "^GITHUB_TOKEN=" ~/.hermes/.env; then
      GITHUB_TOKEN=$(grep "^GITHUB_TOKEN=" ~/.hermes/.env | head -1 | cut -d= -f2 | tr -d '\n\r')
    elif grep -q "github.com" ~/.git-credentials 2>/dev/null; then
      GITHUB_TOKEN=$(grep "github.com" ~/.git-credentials 2>/dev/null | head -1 | sed 's|https://[^:]*:\([^@]*\)@.*|\1|')
    fi
  fi
fi
echo "Using: $AUTH"
```

### Extracting Owner/Repo from the Git Remote

Many `curl` commands need `owner/repo`. Extract it from the git remote:

```bash
# Works for both HTTPS and SSH remote URLs
REMOTE_URL=$(git remote get-url origin)
OWNER_REPO=$(echo "$REMOTE_URL" | sed -E 's|.*github\.com[:/]||; s|\.git$||')
OWNER=$(echo "$OWNER_REPO" | cut -d/ -f1)
REPO=$(echo "$OWNER_REPO" | cut -d/ -f2)
echo "Owner: $OWNER, Repo: $REPO"
```

---

## 1. Branch Creation

This part is pure `git` — identical either way:

```bash
# Make sure you're up to date
git fetch origin
git checkout main && git pull origin main

# Create and switch to a new branch
git checkout -b feat/add-user-authentication
```

### Dirty worktree / multi-worktree branch creation

When the user asks to "pull, then make a branch off main" but the current worktree has unrelated dirty files, do NOT checkout `main`, pull, stash, or otherwise stir someone else's prep into your sauce. Preserve the dirty worktree untouched and create a clean sibling worktree from updated `origin/main`:

```bash
git fetch origin main --prune
git worktree add ../feat-short-name -b feat/short-name origin/main
git -C ../feat-short-name status --short --branch
```

This is especially important in Herdr worktrees where the current slug may already contain in-flight work. Report the new worktree path explicitly. Do not commit or push unless the user explicitly asked.

Branch naming conventions:
- `feat/description` — new features
- `fix/description` — bug fixes
- `refactor/description` — code restructuring
- `docs/description` — documentation
- `ci/description` — CI/CD changes

## 2. Making Commits

Use the agent's file tools (`write_file`, `patch`) to make changes, then commit.

Before staging, inspect the worktree and deliberately exclude unrelated dirty files. If the user asked for one fix and another modified file is present, stage only the intended path(s), commit those, and explicitly report that the unrelated file was left uncommitted. Do not use `git add .` unless the task scope truly includes every dirty file.

If the intended branch also has pre-existing dirty files from another workflow, keep them out of your commit and out of your rebase. Use targeted index staging (`git apply --cached <patch>` or `git add <specific-new-files>`) rather than staging the dirty working tree. If a push is rejected because the remote advanced, stash only the pre-existing dirty paths, rebase your committed change onto the updated remote, resolve conflicts, push, then pop the stash to restore the user's worktree. Use `--force-with-lease` only when amending/rebasing a branch you already pushed and you have verified the remote tip.

Before committing or pushing, verify the exact branch and PR target. If the user asks to add work to an existing PR, do not create a new branch/PR by reflex. Run `git branch --show-current`, inspect `gh pr view <PR> --json number,headRefName,baseRefName,state,url`, and make sure the commit lands on that PR's `headRefName`. This is especially important in multi-worktree repos where the current worktree slug may not match the PR branch. A clean implementation on the wrong branch is still a bloody mess.

If an intended file also contains unrelated local debug hunks, stage the file, inspect `git diff --cached`, then remove only the unrelated hunk from the index while preserving the user's working tree. A reliable pattern is to write a reverse patch for the staged hunk and apply it only to the index with `git apply --cached /tmp/unstage-hunk.patch`. This keeps local scratch changes intact and prevents mystery debug logs from sneaking into the PR.

```bash
# Inspect first — don't serve a dirty-worktree mystery stew
git status --short --branch
git diff -- path/to/intended-file

# Stage specific files only
git add src/auth.py src/models/user.py tests/test_auth.py

# If needed, surgically unstage an unrelated hunk while leaving it in the worktree
git diff --cached -- src/auth.py
# write /tmp/unstage-hunk.patch that reverts only the unwanted staged hunk
git apply --cached /tmp/unstage-hunk.patch

# Commit with a conventional commit message
git commit -m "feat: add JWT-based user authentication

- Add login/register endpoints
- Add User model with password hashing
- Add auth middleware for protected endpoints
- Add unit tests for auth flow"
```

Commit message format (Conventional Commits):
```
type(scope): short description

Longer explanation if needed. Wrap at 72 characters.
```

Types: `feat`, `fix`, `refactor`, `docs`, `test`, `ci`, `chore`, `perf`

## 3. Pushing and Creating a PR

### Push the Branch (same either way)

```bash
git push -u origin HEAD
```

### Branch-on-base discipline

When the user asks for work to merge into an existing feature branch, do not commit directly to that base branch like a donkey dumping sauce straight into the stock pot. Create a new feature branch from the intended base, put only the new work there, and open the PR with `--base <intended-base> --head <new-feature-branch>`.

Good pattern:

```bash
git fetch origin --prune
git checkout -B feat/my-increment origin/codex/existing-feature-base
# apply/cherry-pick the new commit(s), verify, then:
git push -u origin feat/my-increment
gh pr create --base codex/existing-feature-base --head feat/my-increment --title "..." --body-file /tmp/pr-body.md
gh pr view <new-pr> --json number,url,baseRefName,headRefName,commits
```

Pitfall: after `gh pr create`, a plain `gh pr view` may show the PR for the current checked-out branch, not the PR you just created if you created a PR for a different head. Capture the created PR URL/number and verify that specific PR number. Check both `baseRefName` and `headRefName`; do not assume the CLI plated the right dish.

If you accidentally pushed the new commit onto the intended base branch, repair it by:

1. Creating a feature branch at the accidental commit.
2. Resetting the base branch back to its previous tip.
3. Force-pushing the base with `--force-with-lease`.
4. Opening/verifying the PR from the feature branch onto the base branch.

Only do the force-push repair when you can identify the exact previous base tip and the branch is within the user's requested scope.

### Create the PR

**With gh:**

```bash
gh pr create \
  --title "feat: add JWT-based user authentication" \
  --body "## Summary
- Adds login and register API endpoints
- JWT token generation and validation

## Test Plan
- [ ] Unit tests pass

Closes #42"
```

Options: `--draft`, `--reviewer user1,user2`, `--label "enhancement"`, `--base develop`

**With git + curl:**

```bash
BRANCH=$(git branch --show-current)

curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github.v3+json" \
  https://api.github.com/repos/$OWNER/$REPO/pulls \
  -d "{
    \"title\": \"feat: add JWT-based user authentication\",
    \"body\": \"## Summary\nAdds login and register API endpoints.\n\nCloses #42\",
    \"head\": \"$BRANCH\",
    \"base\": \"main\"
  }"
```

The response JSON includes the PR `number` — save it for later commands.

To create as a draft, add `"draft": true` to the JSON body.

## GitHub Actions deploy workflow edits

When the task is to make a GitHub Actions deploy run from a specific branch, edit the workflow trigger deliberately instead of assuming `main` is correct:

```yaml
on:
  push:
    branches:
      - feature-or-pilot-branch
    paths:
      - ".github/workflows/deploy-thing.yml"
      - "service-or-wrapper/**"
  workflow_dispatch:
```

Workflow files are security-sensitive. Do not insert untrusted issue/PR/comment text directly into `run:` commands. Prefer static branch names or controlled env vars, and preserve narrowed `paths` when possible.

Verification pattern after pushing a workflow change:

```bash
git diff -- .github/workflows/<workflow>.yml
# parse with an available YAML parser if actionlint is unavailable
git add .github/workflows/<workflow>.yml
git commit -m "ci: deploy <thing> from <branch>"
git push origin <branch>
gh run list --repo OWNER/REPO --workflow "Workflow Name" --branch <branch> --limit 5
gh run watch <run-id> --repo OWNER/REPO --exit-status
```

If the workflow deploys a remote service, finish with a real runtime health check against the deployed service/VM; a green Action is not proof the service is healthy.

## 4. Monitoring CI Status

### Check CI Status

**With gh:**

```bash
# One-shot check
gh pr checks

# Watch until all checks finish (polls every 10s)
gh pr checks --watch
```

**With git + curl:**

```bash
# Get the latest commit SHA on the current branch
SHA=$(git rev-parse HEAD)

# Query the combined status
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/commits/$SHA/status \
  | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Overall: {data['state']}\")
for s in data.get('statuses', []):
    print(f\"  {s['context']}: {s['state']} - {s.get('description', '')}\")"

# Also check GitHub Actions check runs (separate endpoint)
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/commits/$SHA/check-runs \
  | python3 -c "
import sys, json
data = json.load(sys.stdin)
for cr in data.get('check_runs', []):
    print(f\"  {cr['name']}: {cr['status']} / {cr['conclusion'] or 'pending'}\")"
```

### Poll Until Complete (git + curl)

```bash
# Simple polling loop — check every 30 seconds, up to 10 minutes
SHA=$(git rev-parse HEAD)
for i in $(seq 1 20); do
  STATUS=$(curl -s \
    -H "Authorization: token $GITHUB_TOKEN" \
    https://api.github.com/repos/$OWNER/$REPO/commits/$SHA/status \
    | python3 -c "import sys,json; print(json.load(sys.stdin)['state'])")
  echo "Check $i: $STATUS"
  if [ "$STATUS" = "success" ] || [ "$STATUS" = "failure" ] || [ "$STATUS" = "error" ]; then
    break
  fi
  sleep 30
done
```

## 5. Auto-Fixing CI Failures

When CI fails, diagnose and fix. This loop works with either auth method.

### Step 1: Get Failure Details

**With gh:**

```bash
# List recent workflow runs on this branch
gh run list --branch $(git branch --show-current) --limit 5

# View failed logs
gh run view <RUN_ID> --log-failed
```

**With git + curl:**

```bash
BRANCH=$(git branch --show-current)

# List workflow runs on this branch
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  "https://api.github.com/repos/$OWNER/$REPO/actions/runs?branch=$BRANCH&per_page=5" \
  | python3 -c "
import sys, json
runs = json.load(sys.stdin)['workflow_runs']
for r in runs:
    print(f\"Run {r['id']}: {r['name']} - {r['conclusion'] or r['status']}\")"

# Get failed job logs (download as zip, extract, read)
RUN_ID=<run_id>
curl -s -L \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/runs/$RUN_ID/logs \
  -o /tmp/ci-logs.zip
cd /tmp && unzip -o ci-logs.zip -d ci-logs && cat ci-logs/*.txt
```

### Step 2: Fix and Push

After identifying the issue, use file tools (`patch`, `write_file`) to fix it:

```bash
git add <fixed_files>
git commit -m "fix: resolve CI failure in <check_name>"
git push
```

### Step 3: Verify

Re-check CI status using the commands from Section 4 above.

### Auto-Fix Loop Pattern

When asked to auto-fix CI, follow this loop:

1. Check CI status → identify failures
2. Read failure logs → understand the error
3. Use `read_file` + `patch`/`write_file` → fix the code
4. `git add . && git commit -m "fix: ..." && git push`
5. Wait for CI → re-check status
6. Repeat if still failing (up to 3 attempts, then ask the user)

## 6. Merging

**With gh:**

```bash
# Squash merge + delete branch (cleanest for feature branches)
gh pr merge --squash --delete-branch

# Enable auto-merge (merges when all checks pass)
gh pr merge --auto --squash --delete-branch
```

**With git + curl:**

```bash
PR_NUMBER=<number>

# Merge the PR via API (squash)
curl -s -X PUT \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/pulls/$PR_NUMBER/merge \
  -d "{
    \"merge_method\": \"squash\",
    \"commit_title\": \"feat: add user authentication (#$PR_NUMBER)\"
  }"

# Delete the remote branch after merge
BRANCH=$(git branch --show-current)
git push origin --delete $BRANCH

# Switch back to main locally
git checkout main && git pull origin main
git branch -d $BRANCH
```

Merge methods: `"merge"` (merge commit), `"squash"`, `"rebase"`

### Enable Auto-Merge (curl)

```bash
# Auto-merge requires the repo to have it enabled in settings.
# This uses the GraphQL API since REST doesn't support auto-merge.
PR_NODE_ID=$(curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/pulls/$PR_NUMBER \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['node_id'])")

curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/graphql \
  -d "{\"query\": \"mutation { enablePullRequestAutoMerge(input: {pullRequestId: \\\"$PR_NODE_ID\\\", mergeMethod: SQUASH}) { clientMutationId } }\"}"
```

## 7. Complete Workflow Example

```bash
# 1. Start from clean main
git checkout main && git pull origin main

# 2. Branch
git checkout -b fix/login-redirect-bug

# 3. (Agent makes code changes with file tools)

# 4. Commit
git add src/auth/login.py tests/test_login.py
git commit -m "fix: correct redirect URL after login

Preserves the ?next= parameter instead of always redirecting to /dashboard."

# 5. Push
git push -u origin HEAD

# 6. Create PR (picks gh or curl based on what's available)
# ... (see Section 3)

# 7. Monitor CI (see Section 4)

# 8. Merge when green (see Section 6)
```

## Branch/PR Triage Pitfalls

### Push rejected after remote advanced while local dirty work exists

When a push is rejected with `fetch first` and the worktree has unrelated dirty/untracked files, do not pull/rebase with the whole dirty kitchen exposed. Preserve the user's existing work first, then replay only your committed change:

```bash
# Inspect and identify unrelated dirty files before touching history
git status --short --branch
git fetch origin <branch> --prune

# Stash only the dirty tracked paths that could interfere; leave untracked files alone unless they are yours
# Use explicit paths, not a blind all-files stash, when possible.
git stash push -m pre-rebase-existing-dirty -- path/one path/two

# Rebase the committed work onto the updated remote branch
git rebase origin/<branch>

# If conflicts appear, resolve only the files in your commit; preserve upstream changes and user intent.
grep -R "<<<<<<<\|=======\|>>>>>>>" -n <changed-files> || true
git add <resolved-files>
GIT_EDITOR=true git rebase --continue

# Validate, push, then restore the user's dirty work
git push origin HEAD
git stash pop
```

Important: if you had staged only selected hunks before the commit, confirm the rebase commit still contains only those hunks. After `stash pop`, report any pre-existing dirty/untracked files as preserved, not part of the PR.

- Automated PR review bot retriggering has a dedicated reference: `references/automated-review-bot-retrigger.md`. Use it when the user needs Claude/Devin reviews on the same PR after squash/amend/force-push; verify bot review commit SHAs instead of assuming comments are fresh.
- When the user asks to put work "onto", "merge onto", or "merge into" an in-flight feature branch, do NOT commit/push directly to that base branch unless they explicitly say to modify the branch itself. Create a new feature branch containing the intended commit(s), open the PR with `--base <target-feature-branch> --head <new-feature-branch>`, and verify the PR metadata. If you already dumped the commit on the base branch, repair it: branch the commit, reset the base branch to its previous tip, force-push with lease, then create the PR against the restored base. This keeps stacked work reviewable instead of serving branch soup raw.

When summarizing pending PRs and recent branch work, do not just list recent refs like a donkey dumping the whole pantry on the pass. Filter deliberately:

1. Fetch first: `git fetch --all --prune`.
2. For open PRs, use `gh pr list --author @me --state open --json number,title,headRefName,baseRefName,createdAt,updatedAt,url,mergeStateStatus,reviewDecision` and apply the user's recency window to `createdAt` OR `updatedAt`.
3. For local unpushed work, inspect all local heads with `git for-each-ref refs/heads`, but count only branches with real commits not already represented upstream:
   - If an upstream/same-name origin ref exists, use `git rev-list --count <upstream>..<branch>`.
   - If local-only, compare against `origin/main` and report only if ahead count is > 0.
4. For pushed branches without open PRs, compare remote refs against open PR head names, but then verify whether the branch tip/change is already merged before calling it pending.
5. Use both ancestry and patch-equivalence checks:
   - `git merge-base --is-ancestor <ref> origin/main` tells whether the exact tip is already in main.
   - `git cherry -v origin/main <ref>` catches patches already applied through another branch; `- <sha>` means the patch is already in main even if ancestry says no.
6. Check local and remote refs separately. A local branch can lag or differ from `origin/<branch>`, so `feat/x` may hide the true remote tip unless you explicitly inspect `origin/feat/x`.
7. If the user asks to delete a redundant local branch, verify you are not on it, verify patch equivalence/merged status, then delete only the requested local branch with `git branch -D <branch>`. Do not delete remote branches unless explicitly asked.

## Pending Branch / PR Triage

Use this when the user asks “what PRs/branches are pending?”, “was this merged?”, or “how should I merge these?” Do not trust branch names or PR state alone — that’s how stale branch soup gets served raw.

1. Fetch first:

```bash
git fetch --all --prune
```

2. List recent open PRs by the user:

```bash
gh pr list --repo OWNER/REPO --author @me --state open --limit 100 \
  --json number,title,headRefName,baseRefName,updatedAt,createdAt,url,isDraft,reviewDecision,mergeStateStatus
```

3. For candidate local/remote branches, classify by real unapplied work, not just ancestry:

```bash
# Ancestry: true only if the exact branch tip is contained in main
git merge-base --is-ancestor BRANCH origin/main; echo $?

# Count unique commits by ancestry
git rev-list --count origin/main..BRANCH

# Patch-equivalence: '+' means patch is NOT in main; '-' means equivalent patch already landed elsewhere
git cherry -v origin/main BRANCH
```

Interpretation:
- `git merge-base --is-ancestor BRANCH origin/main` true + zero ahead = merged, safe to exclude.
- `git cherry` showing only `-` lines = functionally merged even if ancestry says not merged; exclude from pending and consider deleting stale branches.
- `git cherry` showing `+` lines = genuinely pending patch content.
- A branch can have an old merged PR and still contain newer unmerged commits added after the PR merged. Always inspect `git log origin/main..BRANCH` before calling it done.

4. Check exact PR history for a branch when the name looks familiar:

```bash
gh pr list --repo OWNER/REPO --state all --head OWNER:BRANCH --limit 20 \
  --json number,state,title,mergedAt,url,baseRefName,headRefName
```

Pitfall: GitHub may show a merged PR for the branch name, but `git cherry` can still show `+` commits. That means the branch was reused or advanced after merge. Treat only the `+` commits as pending.

5. Compare local and remote refs separately. A local branch may be behind a remote branch with the same name, or vice versa:

```bash
for ref in BRANCH origin/BRANCH; do
  git rev-parse --verify --quiet "$ref" >/dev/null || continue
  echo "$ref"
  git log -1 --format='%h %ci %s' "$ref"
  git rev-list --count origin/main.."$ref"
  git cherry -v origin/main "$ref"
done
```

6. For merge ordering, inspect file overlap before advising:

```bash
for b in branch-a branch-b branch-c; do
  echo "## $b"
  git diff --name-only origin/main...$b
 done
```

Guidance:
- Small isolated correctness fixes first.
- Split contaminated branches before merge if they contain unrelated commits.
- Big cross-cutting dashboard/API branches last, after rebasing on latest main.
- If a branch already had a PR merged and now has one extra commit, prefer a new clean branch made from `origin/main` plus `git cherry-pick <unmerged-sha>` rather than reopening/reusing the stale branch.

## Rebasing a Feature Branch onto a Consolidated Base

Use this when a branch was built on an older feature base and the user asks to rebase it onto a newer consolidated branch. Do not blindly replay the whole old stack — duplicate foundational commits will create a conflict buffet.

1. Fetch and inspect what is actually unique relative to the old base and the new base:

```bash
git fetch origin OLD_BASE NEW_BASE --prune
git log --oneline --reverse origin/OLD_BASE..HEAD
git cherry -v origin/NEW_BASE HEAD
```

2. If the new base already contains rebaked/patch-equivalent versions of old commits, rebase only the commits that are unique relative to the old base:

```bash
git rebase --onto origin/NEW_BASE origin/OLD_BASE $(git branch --show-current)
```

3. If a normal `git rebase origin/NEW_BASE` hits conflicts on an old foundational commit and `git cherry` shows the newer base already has that logical work, abort the raw rebase and redo it with `--onto` as above. Do not hand-resolve duplicate commits unless the diff proves the new base is missing real changes.

4. After the rebase, validate and push with lease:

```bash
git status --short --branch
git log --oneline --decorate --max-count=8
npm test -- <targeted suites> --run
npm run build
git push -u origin HEAD --force-with-lease
```

5. Open the PR against the new consolidated base and verify the PR metadata:

```bash
gh pr create --base NEW_BASE --head $(git branch --show-current) --title "..." --body-file /tmp/pr-body.md
gh pr view --json url,baseRefName,headRefName,mergeStateStatus,state
```

## Consolidating Iterative Branch History for Review

Use this when a branch has accumulated many fixup/iteration commits and the user wants a clean review stack. Cook the final diff first, then rewrite history deliberately.

1. Inspect base, PR metadata, diff, and current status:

```bash
git fetch origin --prune
git status --short --branch
gh pr view --json number,url,baseRefName,headRefName,state,title,commits || true
git log --oneline --reverse origin/main..HEAD
git diff --stat origin/main..HEAD
```

2. Make cleanup/refactor changes as a normal top commit first. Validate before history surgery:

```bash
python -m compileall -q <python-src-dirs>
bash -n <changed-shell-scripts>
# plus repo-specific build/test gates
```

3. Before destructive rewrite commands (`git reset --hard`, rebase/squash, force-push), create a backup ref and make sure the user/tool approval explicitly permits rewriting this branch:

```bash
git branch backup/<branch>-before-cleanup-$(date +%Y%m%d%H%M%S) HEAD
```

4. Rebuild a small logical stack from the target base. A common shape:
- `feat: add <runtime/core capability>`
- `docs: document <workflow/architecture>` if docs are substantial
- `refactor: trim <branch/topic> cruft` as the final top commit

5. Force-push only with lease and report the backup ref:

```bash
git push --force-with-lease origin HEAD:<branch>
```

Do not bypass an approval denial for reset/rewrite/force-push. Stop and ask for explicit approval.

## Consolidating Overlapping PRs / Branch Soup

Use this when the user asks to replace several pending PRs with one clean PR. The goal is a cooked, reviewable stack — not a bloody stew of accidental merge commits.

1. Start from `origin/main`, especially in multi-worktree repos where local `main` may be checked out elsewhere:

```bash
git fetch origin
git checkout -B feat/consolidated-topic origin/main
```

2. Cherry-pick only the verified unapplied commits, in dependency order. Exclude commits for separate review domains even if they apply cleanly.

```bash
git cherry-pick <sha-small-fix> <sha-ui-fix> <sha-cross-cutting-feature> <sha-perf-fix>
```

3. If a cherry-pick conflict combines two user requirements, resolve to the explicit product rule, not whichever side Git happened to present. Example patterns:
- Preserve newly added business-wide/default-scope behavior while also preserving location inclusion rules.
- Do not silently filter entities out if the user said they should remain visible.

4. After `git cherry-pick --continue`, do not immediately re-run the same cherry-pick list. Git may already be continuing the original sequencer. First verify:

```bash
git status --short --branch
git log --oneline --reverse origin/main..HEAD
```

If the expected commits are already present and status is clean, move on. Re-applying the same SHAs serves duplicate conflicts raw.

5. Verification hierarchy for consolidated PRs:
- Run the normal project gates (`lint`, full tests, build) when practical.
- If the full suite has unrelated existing failures, do not pretend it passed. Run and report targeted tests for the changed behavior, then include the full-suite failure caveat in the PR body.
- Always run the production build for frontend PRs if the user asked to raise the PR.

6. Push, create the replacement PR, then close only the superseded PRs the new one intentionally replaces. Leave agreed-separate PRs open.

```bash
git push -u origin HEAD
gh pr create --base main --head $(git branch --show-current) --title "..." --body-file pr-body.md
gh pr close OLD --comment "Closing in favor of consolidated PR #NEW."
```

## Verifying a Consolidated PR Contains Another Branch's Updates

Use this when the user asks “does this PR include branch X?” after cherry-picking or consolidating several branches. Do not answer from commit SHAs alone — cherry-picks and conflict resolutions rebake hashes, so a raw `git log A..B` can make included work look missing.

1. Fetch both refs and compare both directions:

```bash
git fetch origin SOURCE_BRANCH TARGET_BRANCH
git log --oneline origin/TARGET_BRANCH..origin/SOURCE_BRANCH
git log --oneline origin/SOURCE_BRANCH..origin/TARGET_BRANCH
git merge-base origin/SOURCE_BRANCH origin/TARGET_BRANCH | xargs git log -1 --oneline
```

2. Use patch-equivalence before calling something missing:

```bash
git cherry -v origin/TARGET_BRANCH origin/SOURCE_BRANCH
```

Interpretation:
- `- <sha>` = the source patch is already present in target, even if the SHA differs.
- `+ <sha>` = likely missing patch content, but inspect the exact diff before declaring it missing.
- Large foundational commits may show `+` after conflict resolution or nearby edits; verify by file diff and behavior, not by SHA superstition.

3. For any suspicious `+` commit, inspect its files and compare just those paths:

```bash
git show --stat --oneline <sha>
git diff --stat origin/TARGET_BRANCH..origin/SOURCE_BRANCH -- path/one path/two
git diff --unified=3 origin/TARGET_BRANCH..origin/SOURCE_BRANCH -- path/one path/two
```

If the path diff is empty after cherry-picking, the target has the effective update. If the diff remains, cherry-pick or manually apply that specific review cleanup.

4. After adding a missing source-branch commit, validate and push, then verify the remote ref contains the new commit:

```bash
git cherry-pick <sha>
git diff --check origin/TARGET_BRANCH..HEAD
npm run build   # or the repo’s relevant gate
git push origin TARGET_BRANCH
git log --oneline -5 origin/TARGET_BRANCH
git branch -r --contains HEAD
```

Pitfall: `gh pr view --json commits` may not be ordered how you expect. Use `git log origin/<head>` for the authoritative remote head order.

## Quick PR Summary for the User

When the user asks for a quick summary of a PR, keep it short and grouped by behavior, not a verbose commit-by-commit recitation. First ground it with `gh pr view ... --json title,url,headRefName,baseRefName,state,mergeStateStatus,reviewDecision,commits`, then summarize:

- PR number/title/url.
- 4–8 bullets grouped by feature area or bug class.
- Status line: open/merged/draft, review/merge state, and latest local validation if you actually ran it.
- Avoid decorative markdown and avoid dumping every warning unless it blocks the PR.

## Handling PR Review Cleanup Without Scope Creep

Use this when reviewers leave useful cleanup comments on a PR that already combines several related changes. The goal is to address the valid review signal, verify it, and avoid turning the PR into a roaming refactor buffet.

1. Separate review comments into:
   - In-scope correctness or maintainability cleanup for files already touched by the PR.
   - Documentation/constant-name clarification that reduces reviewer confusion.
   - Out-of-scope duplicate patterns in older unrelated routes/files.

2. Apply the smallest in-scope cleanup. Good pattern:
   - Extract repeated logic into a tiny shared helper if the same PR family duplicated it across multiple touched routes.
   - Reuse the helper only in the routes/files touched by the PR unless the user explicitly asked for a broader refactor.
   - Add a short comment for magic thresholds when config plumbing would be fake ceremony.

3. Do not refactor the whole repository just because search finds similar old code. Call that out as intentionally avoided scope creep in the PR comment/body. Reviewers need to know it was a deliberate boundary, not missed produce rotting in the back of the fridge.

4. Verify before pushing:

```bash
git diff --check
npm test -- --run <targeted-test-file-or-pattern>
npm run build
```

Adjust the test command to the repo. If only targeted tests are practical, say exactly which targeted suite passed and whether the build passed.

5. After push, leave a concise PR comment with:
   - What review cleanup was addressed.
   - What validation passed.
   - What was intentionally not broadened and why.

Example:

```bash
gh pr comment <PR> --repo OWNER/REPO --body-file - <<'EOF'
Addressed the useful review cleanup:
- Extracted duplicated local-date conversion into a shared helper.
- Reused it in the cost routes touched by this PR.
- Documented the weekly frequency threshold.

Validation:
- Targeted tests passed
- npm run build passed

I intentionally did not refactor older unrelated routes with similar helpers in this PR to avoid dragging unrelated churn into this review.
EOF
```

## Recovering from an Accidental Commit/PR on the Wrong Branch

Use this when you committed valid work to the wrong branch or opened a duplicate/polluted PR, but the work belongs on an existing PR branch. Do not hand-wave it. Move the commit, verify both PRs, and preserve unrelated local changes.

1. Identify the good commit and the intended PR head:

```bash
git status --short --branch
git log --oneline --decorate --max-count=8
gh pr view INTENDED_PR --json number,url,state,headRefName,baseRefName,commits
gh pr view WRONG_PR --json number,url,state,headRefName
```

2. Move the commit onto the intended branch. In a separate worktree or clean checkout, fetch and cherry-pick only the relevant commit:

```bash
git fetch origin
git checkout INTENDED_HEAD_BRANCH
git pull --ff-only origin INTENDED_HEAD_BRANCH
git cherry-pick GOOD_COMMIT_SHA
```

If the intended PR branch is long-lived or stacked, do not rebase or rewrite its history unless the user explicitly asked. A simple cherry-pick is safest.

3. Validate on the intended branch before pushing:

```bash
git diff --check HEAD~1..HEAD
# run the repo's relevant targeted tests / lint / build
git push origin INTENDED_HEAD_BRANCH
```

4. Close the accidental PR and reset the accidental remote branch only if the commit was not meant to remain there:

```bash
gh pr close WRONG_PR --comment "Closing because this change was moved to PR #INTENDED_PR."
git checkout WRONG_HEAD_BRANCH
git reset --hard CLEAN_PREVIOUS_SHA
git push origin WRONG_HEAD_BRANCH --force-with-lease
```

Use `--force-with-lease`, not blind `--force`. Preserve any unrelated unstaged local edits in the wrong worktree; do not clean them unless the user explicitly asks.

5. Final verification should inspect GitHub's view, not just local git:

```bash
gh pr view INTENDED_PR --json number,url,state,headRefName,baseRefName,commits
gh pr view WRONG_PR --json number,url,state,headRefName
```

Report the intended PR URL, the moved commit SHA, the closed duplicate PR URL, and the validation commands that actually passed.

## Useful PR Commands Reference

| Action | gh | git + curl |
|--------|-----|-----------|
| List my PRs | `gh pr list --author @me` | `curl -s -H "Authorization: token $GITHUB_TOKEN" "https://api.github.com/repos/$OWNER/$REPO/pulls?state=open"` |
| View PR diff | `gh pr diff` | `git diff main...HEAD` (local) or `curl -H "Accept: application/vnd.github.diff" ...` |
| Add comment | `gh pr comment N --body "..."` | `curl -X POST .../issues/N/comments -d '{"body":"..."}'` |
| Request review | `gh pr edit N --add-reviewer user` | `curl -X POST .../pulls/N/requested_reviewers -d '{"reviewers":["user"]}'` |
| Close PR | `gh pr close N` | `curl -X PATCH .../pulls/N -d '{"state":"closed"}'` |
| Check out someone's PR | `gh pr checkout N` | `git fetch origin pull/N/head:pr-N && git checkout pr-N` |
