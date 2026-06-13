# Command: tests

Create a structured test plan (unit tests + e2e tests) for code changes or a specific file, validated by Codex.

$ARGUMENT specifies what to analyze. This is **required** — if empty, ask the user what they want to test (e.g., a file path or diff target).

## Instructions

### 1. Determine what to analyze

```
If $ARGUMENT is empty:
  STOP. Ask the user: "What should I create a test plan for? Provide a file path or a diff target (e.g., HEAD~3, branch name)."

If $ARGUMENT looks like a file path (contains / or .):
  mode = "file"
  target = $ARGUMENT

Else:
  mode = "diff"
  target = $ARGUMENT
```

### 2. Gather context

#### File mode

1. Read the target file
2. Trace ALL imports and dependencies recursively:
   - Components it renders or uses
   - Utility functions it calls
   - Hooks it uses
   - API routes it hits (look for fetch/axios calls and trace to the route handler)
   - Supabase queries and table interactions
3. Read each dependency file to understand the full dependency graph
4. Note the file's role: Is it a UI component, API route, utility, hook, or page?

#### Diff mode

1. Run `git diff --stat <target>` (or `git show --stat <target>` for commits) to get changed files
2. Run `git diff <target>` (or `git show <target>`) to get the actual changes
3. Read each changed file in full
4. For each changed file, trace its imports and dependencies (same as file mode step 2)

### 3. Understand existing test patterns

Read these files to understand the project's testing conventions:
- `my-app/vitest.config.mjs` — test configuration
- `my-app/tests/helpers/mock-supabase.js` — how Supabase is mocked
- `my-app/tests/helpers/requests.js` — how API requests are built in tests
- Find 1-2 existing test files most similar to what you're planning (e.g., if analyzing an API route, read an existing API route test)

### 4. Create the initial test plan

Produce a structured test plan with two sections:

#### Unit Tests
For each file that needs unit tests, list:
- **File to test**: the source file path
- **Test file**: where the test should live (follow `my-app/tests/{api,utils}/` convention)
- **Test cases**: specific `describe`/`it` blocks with:
  - Description of what's being tested
  - Key assertions (what to expect)
  - Edge cases and error scenarios
  - What needs mocking (Supabase, fetch, env vars, etc.)

#### E2E Tests
For each user-facing flow affected:
- **Flow**: what the user does
- **Steps**: concrete sequence of actions
- **Assertions**: what to verify at each step
- **Setup**: what data/state is needed

For both sections, prioritize:
1. Happy path coverage
2. Error handling and validation
3. Edge cases that could break in production
4. Auth/permission boundaries

### 5. Send to Codex for opinion

Connect to Codex app-server and ask for its opinion on the test plan.

Use a Node.js script via the Bash tool. The protocol is JSON-RPC 2.0 **with the `jsonrpc` field omitted**.

**Try WebSocket first** (ws://127.0.0.1:9876), then **fall back to stdio** if WebSocket fails.

#### Connection protocol

1. Send `initialize` with `id: 0`
2. Wait for response, then send `initialized` notification (no id)
3. Send `thread/start` with `cwd` set to the repo root and `approvalPolicy: "never"`
4. Send `turn/start` with the Codex prompt

#### WebSocket transport

```javascript
const WebSocket = require("ws");
const ws = new WebSocket("ws://127.0.0.1:9876", { perMessageDeflate: false });
```

If WebSocket errors or closes with code 1006 within 3 seconds, fall back to stdio.

#### Stdio fallback

```javascript
const { spawn } = require("child_process");
const proc = spawn("codex", ["app-server"], { stdio: ["pipe", "pipe", "pipe"] });
```

Send newline-delimited JSON on stdin, read line-by-line from stdout.

**IMPORTANT:** The `ws` npm module must be available. If not installed, run `cd /tmp && npm install ws` first. Use `NODE_PATH=/tmp/node_modules` when running the script.

#### The Codex prompt

Do NOT paste the full file contents. Codex has full access to the repo. Tell it what to look at:

```
You are a principal engineer reviewing a test plan for this repo.

Target: <mode: "file" or "diff"> — <target path or diff range>
Files involved: <list of source files and their dependencies>

The repo uses Vitest with tests in my-app/tests/{api,utils}/. Test helpers include a mock Supabase client (tests/helpers/mock-supabase.js) and request builders (tests/helpers/requests.js).

Here is the proposed test plan:

<paste the initial test plan from step 4>

Read the source files yourself to understand the code. Then review this test plan:

1. Are there missing test cases that would catch real bugs?
2. Are any proposed tests low-value or redundant?
3. Are there edge cases or error paths not covered?
4. Is the mocking strategy correct for each test?
5. Are there integration boundaries that need e2e coverage?
6. Any security-sensitive paths that need explicit test coverage?

Be direct. For each suggestion, state:
- What to add, remove, or change
- Why it matters
- Priority: high / medium / low
```

#### Collect the response

Listen for `item/agentMessage/delta` events and concatenate the `delta` fields. The review is complete when `turn/completed` arrives.

### 6. Produce the final test plan

Merge Codex's feedback into the plan:
1. For each Codex suggestion, evaluate whether it's valid
2. If valid, incorporate it into the plan
3. If you disagree, note why

Present the final output under a `## Test Plan` header with this structure:

```
## Test Plan

### Context
- Target: <what was analyzed>
- Files analyzed: <list>

### Unit Tests

#### <test file path>
Testing: <source file>

- `describe("<component/function name>")`
  - `it("<test description>")` — <key assertions>
  - `it("<test description>")` — <key assertions>
  - ...
- Mocking: <what needs to be mocked and how>

#### <next test file>
...

### E2E Tests

#### <flow name>
- Steps: <sequence>
- Assertions: <what to verify>
- Setup: <required data/state>

### Codex Feedback Incorporated
- <summary of what was added/changed based on Codex's input>

### Codex Feedback Rejected
- <any suggestions rejected and why>
```

## Reference: Node.js script template

```javascript
// Accepts: prompt (string) as first arg
// Tries WebSocket, falls back to stdio
// Outputs: Codex's response to stdout

const prompt = process.argv[2];
const cwd = process.argv[3] || process.cwd();
const REVIEW_INPUT = [{ type: "text", text: prompt }];

async function tryWebSocket() {
  const WebSocket = require("ws");
  return new Promise((resolve, reject) => {
    const ws = new WebSocket("ws://127.0.0.1:9876", { perMessageDeflate: false });
    let idCounter = -1, threadId = null, agentText = "";
    const connTimeout = setTimeout(() => { ws.close(); reject(new Error("ws_timeout")); }, 3000);

    function send(method, params) { const id = ++idCounter; ws.send(JSON.stringify({ method, id, params })); return id; }

    ws.on("open", () => {
      clearTimeout(connTimeout);
      send("initialize", { clientInfo: { name: "claude_code", title: "Claude Code", version: "0.1.0" } });
    });
    ws.on("message", (data) => {
      let msg; try { msg = JSON.parse(data.toString()); } catch(e) { return; }
      if (msg.id === 0 && msg.result) { ws.send(JSON.stringify({ method: "initialized", params: {} })); send("thread/start", { cwd, approvalPolicy: "never" }); }
      if (msg.id === 1 && msg.result?.thread) { threadId = msg.result.thread.id; send("turn/start", { threadId, input: REVIEW_INPUT }); }
      if (msg.method === "item/agentMessage/delta" && msg.params?.delta) agentText += msg.params.delta;
      if (msg.method === "turn/completed") { ws.close(); resolve(agentText.trim()); }
    });
    ws.on("error", (err) => { clearTimeout(connTimeout); reject(err); });
    ws.on("close", (code) => { if (!agentText) reject(new Error("closed:" + code)); });
  });
}

async function tryStdio() {
  const { spawn } = require("child_process");
  const readline = require("readline");
  return new Promise((resolve, reject) => {
    const proc = spawn("codex", ["app-server"], { stdio: ["pipe", "pipe", "pipe"] });
    const rl = readline.createInterface({ input: proc.stdout });
    let idCounter = -1, threadId = null, agentText = "";

    function send(method, params) { const id = ++idCounter; proc.stdin.write(JSON.stringify({ method, id, params }) + "\n"); return id; }

    rl.on("line", (line) => {
      let msg; try { msg = JSON.parse(line); } catch(e) { return; }
      if (msg.id === 0 && msg.result) { proc.stdin.write(JSON.stringify({ method: "initialized", params: {} }) + "\n"); send("thread/start", { cwd, approvalPolicy: "never" }); }
      if (msg.id === 1 && msg.result?.thread) { threadId = msg.result.thread.id; send("turn/start", { threadId, input: REVIEW_INPUT }); }
      if (msg.method === "item/agentMessage/delta" && msg.params?.delta) agentText += msg.params.delta;
      if (msg.method === "turn/completed") { proc.kill(); resolve(agentText.trim()); }
    });
    proc.stderr.on("data", () => {});
    setTimeout(() => { proc.kill(); reject(new Error("stdio_timeout")); }, 180000);
    setTimeout(() => send("initialize", { clientInfo: { name: "claude_code", title: "Claude Code", version: "0.1.0" } }), 500);
  });
}

(async () => {
  let result;
  try { result = await tryWebSocket(); process.stderr.write("[ws]\n"); }
  catch(e) { process.stderr.write("[ws failed: " + e.message + ", stdio fallback]\n"); result = await tryStdio(); process.stderr.write("[stdio]\n"); }
  console.log(result);
})();
```
