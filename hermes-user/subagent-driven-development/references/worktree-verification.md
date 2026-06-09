# Subagent Worktree Verification

Use when delegating implementation in repos with multiple worktrees or moved branches.

## Failure mode

A subagent can report success while writing to a different worktree than the intended one, especially when:
- the conversation references an old path from compacted context,
- a worktree was moved/removed mid-session,
- multiple sibling worktrees share the same repository name,
- tasks are launched in parallel with absolute paths in long context blocks.

## Controller pattern

After every implementation subagent returns:

```bash
git -C /intended/worktree status --short --branch
git -C /intended/worktree diff --name-only
git -C /intended/worktree ls-files --others --exclude-standard
```

If the intended worktree is clean when changes were expected, inspect likely sibling worktrees before summarizing success:

```bash
git worktree list --porcelain
for wt in /likely/worktree/one /likely/worktree/two; do
  git -C "$wt" status --short --branch
  git -C "$wt" diff --name-only
  git -C "$wt" ls-files --others --exclude-standard
 done
```

If changes landed in the wrong worktree, transfer only the intended diff into the correct worktree with a patch or selective file copy, then verify build/lint there. Do not reset or clean the wrong worktree without explicit user permission.

## Reporting

Report:
- intended worktree path,
- any wrong worktree that was dirtied,
- what was transferred,
- validation run in the intended worktree.

Do not claim implementation is done until the intended worktree contains the verified changes.
