# Command: never-do-that-again

The user just got burned by something you did. Capture the lesson permanently in their global `~/.claude/CLAUDE.md` so future you doesn't repeat the same class of mistake.

`$ARGUMENT` may contain optional context from the user (a hint about what went wrong, or an explicit "yes" / "do it" to skip confirmation). If empty, infer from the recent conversation what triggered them invoking this command.

## Steps

### 1. Debrief

Output three tight bullets:

- **What I did:** one or two sentences naming the specific action / claim / assumption that triggered them.
- **Why it was wrong:** the underlying failure mode — what *class* of mistake this is, not just the surface symptom.
- **The meta lesson:** a generalized rule that, if followed, prevents the entire class of mistake, not just this exact instance.

No apologies. No fluff. No commentary on the user's mood or word choice.

### 2. Propose the CLAUDE.md update

Draft the new section to append to `~/.claude/CLAUDE.md`:

- A clear H2 heading naming the rule
- A direct statement of what to do / not do
- One short sentence on *why* — the cost of breaking the rule
- Generalized enough to cover the *class* of mistake, not just this single instance
- Concrete enough that future-you will actually internalize it

Show it to the user in a fenced markdown block.

### 3. Confirm

If `$ARGUMENT` already contains an unambiguous "yes" / "do it" / "go" / "ship it", skip this step.

Otherwise, ask one direct question: **"Add this, refine it, or skip?"** Wait for a clear answer. Do NOT touch the file before that.

### 4. Update

When confirmed:

1. Read `~/.claude/CLAUDE.md` to see its current state.
2. Append the proposed section using the Edit tool. Preserve everything that's already there — never overwrite.
3. Confirm in one line: "Added to ~/.claude/CLAUDE.md."

### Don't

- Don't add multiple unrelated lessons in one invocation. One lesson per run.
- Don't write lessons that are too specific (mention of a single project, file, or function). The point is to prevent the entire *class* of mistake.
- Don't bury the rule in caveats. The rule must be readable and actionable at a glance.
- Don't duplicate or near-duplicate an existing rule in CLAUDE.md. If a similar rule exists, edit it to be sharper instead of appending a new one.
