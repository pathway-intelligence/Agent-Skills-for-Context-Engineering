# Command: codex_review

Send your current changes to OpenAI Codex (via `codex app-server`) for a principal engineer review, then fix what it flags.

$ARGUMENT optionally specifies a diff target (e.g., `HEAD~3`, a branch name). If empty, review the last commit.

## Instructions

### 1. Determine what to review

```
If $ARGUMENT is provided:
  review_target = $ARGUMENT
Else if there are uncommitted changes (git status shows modified/staged files):
  review_target = uncommitted changes
Else:
  review_target = HEAD (last commit)
```

Run `git diff --stat` (or `git show --stat` for commits) to get the list of changed files. You'll pass this to Codex so it knows what to look at.

### 2. Connect to Codex app-server

Use a Node.js script via the Bash tool. The protocol is JSON-RPC 2.0 **with the `jsonrpc` field omitted**.

**Try WebSocket first** (ws://127.0.0.1:9876), then **fall back to stdio** if WebSocket fails.

#### Connection protocol

1. Send `initialize` with `id: 0`
2. Wait for response, then send `initialized` notification (no id)
3. Send `thread/start` with `cwd` set to the repo root and `approvalPolicy: "never"`
4. Send `turn/start` with the review prompt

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

### 3. The review prompt

Do NOT paste the full diff. Codex has full access to the repo and can run git commands itself. Tell it what to look at:

```
You are a principal engineer reviewing code changes on this repo.

Review target: <review_target, e.g. "HEAD", "HEAD~3..HEAD", "uncommitted changes">
Changed files: <file list from git diff --stat or git show --stat>

Run `git show HEAD` or `git diff` yourself to inspect the actual changes. Read the full files for context where needed.

Focus on:
1. Bugs, race conditions, edge cases that will break in production
2. Backward compatibility — are there breaking API changes?
3. Security concerns (injection, auth bypass, data leaks)
4. Error handling gaps (missing validation, silent failures)
5. Performance issues
6. Code quality (redundancy, unclear naming, dead code)

Be direct and specific. For each issue, state:
- Severity: critical / warning / minor
- File and location
- What's wrong and why it matters
- Concrete fix suggestion
```

### 4. Collect the response

Listen for `item/agentMessage/delta` events and concatenate the `delta` fields. The review is complete when `turn/completed` arrives.

### 5. Present and act on the review

Show Codex's full review to the user under a `## Codex Review` header.

Then for each **critical** and **warning** item:
1. Evaluate whether the feedback is valid — do not blindly apply suggestions
2. If valid, make the fix
3. If you disagree with a point, explain why to the user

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
