# Command: codex_spec_review

Send a product spec to OpenAI Codex (via `codex app-server`) for a principal product engineer review, then act on what it flags.

$ARGUMENT is the path to the spec file to review. If empty, look for the most recently modified file in `docs/specs/`.

## Instructions

### 1. Determine what to review

```
If $ARGUMENT is provided:
  spec_file = $ARGUMENT
Else:
  spec_file = most recently modified file in docs/specs/
```

Read the full contents of the spec file. You'll send it to Codex.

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

Send the full spec contents to Codex with this prompt:

```
You are a principal product engineer and former GM at a multi-unit restaurant group. You've built and shipped products for operators. You know what matters and what's noise.

Review this product spec for a restaurant intelligence platform called Pathway. Pathway gives restaurant owners and GMs visibility into performance, identifies cost-reduction opportunities, and provides operational tools.

Spec file: <spec_file_path>

<full spec contents>

Focus on:
1. **Problem clarity** — Is the problem well-defined? Would a PM and engineer both understand exactly what pain this solves?
2. **Scope discipline** — Is this the smallest thing that delivers value? Any feature creep or "just in case" additions?
3. **User flow gaps** — Are there missing steps, unclear interactions, or assumptions about user behavior?
4. **Data model sanity** — Do the proposed schema changes make sense? Missing fields, wrong relationships, normalization issues?
5. **Edge cases** — What failure modes or boundary conditions are missing?
6. **Operator lens** — Would a real restaurant GM/owner actually use this? Does the workflow match how they think?
7. **Technical feasibility** — Any red flags in the proposed approach? Things that sound simple but aren't?

Be direct and specific. For each issue, state:
- Severity: critical / warning / minor
- Section of the spec
- What's wrong and why it matters
- Concrete suggestion
```

### 4. Collect the response

Listen for `item/agentMessage/delta` events and concatenate the `delta` fields. The review is complete when `turn/completed` arrives.

### 5. Present and act on the review

Show Codex's full review to the user under a `## Codex Spec Review` header.

Then for each **critical** and **warning** item:
1. Evaluate whether the feedback is valid — do not blindly apply suggestions
2. If valid, update the spec file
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
