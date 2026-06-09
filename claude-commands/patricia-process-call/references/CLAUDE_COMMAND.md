# Command: process-call

Manually process a customer call through the full Patricia pipeline.

## Usage
/process-call [meeting title] | [paste transcript here]

## Steps

1. Parse $ARGUMENTS — split on the first `|` to get the meeting title and transcript
2. Extract every concrete action item from the transcript. For each, determine:
   - A short imperative title (≤10 words)
   - A 2–4 sentence description with context from the call
   - Type: "code" (requires codebase changes) | "ops" | "sales" | "recruiting" | "other"
   - Priority: 1 (urgent) | 2 (high) | 3 (medium) | 4 (low)
   - Due date if explicitly mentioned

3. Use the Linear MCP to create one issue per action item:
   - Team: Pathway AI (id: c7caa2cd-a90e-488f-b21d-55ebb3c4c04b)
   - Assign every issue to the user named "Claude automation"
   - For "code" type issues: also apply the label "claude-code-ready"
   - Include the meeting title in the issue description
   - Do not create duplicate issues if any already exist for this meeting

4. After all tickets are created, print a summary:
   - One-line summary of the call
   - Bulleted list of every ticket created with identifier, title, and URL
   - Code tickets marked with 🤖
