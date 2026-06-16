# Mobile Patty branch-baseline checklist

Use this when the user asks whether a mobile Patty worktree has the latest changes, or before patching mobile chat/session/auth behavior.

## Commands

From the pathway-web worktree:

```bash
git fetch origin main <current-branch>
git status --short --branch
git rev-list --left-right --count HEAD...origin/main
git log --oneline HEAD..origin/main -- mobile-app my-app/src/app/api/patty my-app/src/lib/patty my-app/src/utils/patty-hermes.js my-app/src/middleware.js
git diff --stat HEAD..origin/main -- mobile-app my-app/src/app/api/patty my-app/src/lib/patty my-app/src/utils/patty-hermes.js my-app/src/middleware.js
```

## Interpret it

- `0 0` against the tracking branch only means the branch matches its remote; it does not mean it includes `main`.
- If `git merge-base HEAD origin/main` equals `HEAD`, the branch is behind main and contains no extra local commits relative to main.
- Review missing commits by path, not just total commit count. Most unrelated app redesign or labor/demo work may not matter for a Patty mobile bug.

## Changes that usually matter for mobile Patty debugging

Care about missing commits touching:

- `mobile-app/src/lib/pattyStream.ts`
- `mobile-app/src/components/chat/*`
- `mobile-app/src/lib/imageAttachments*`
- `my-app/src/app/api/patty/mobile/chat/route.js`
- `my-app/src/app/api/patty/sessions*`
- `my-app/src/lib/patty/*`
- `my-app/src/utils/patty-hermes.js`
- `my-app/src/middleware.js`
- `my-app/src/utils/user-context.js`

For identity/session bugs, a branch missing recent Patty session-history or auth/middleware changes is a bad baseline. Merge/rebase `origin/main`, or explicitly cherry-pick the relevant commits, before making the identity fix.

## Reporting shape

Keep the answer short and operational:

- current branch and HEAD
- origin/main HEAD
- ahead/behind vs main
- specific missing commits/files that matter
- whether to merge main or ignore the missing changes
