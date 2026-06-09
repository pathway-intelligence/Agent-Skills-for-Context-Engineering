---
name: debate
description: Stress-test a proposal, plan, recommendation, or argument by having Claude and Codex (via the running Codex app-server) argue opposing positions in a structured back-and-forth until one side concedes or the positions converge. Use when the user wants a rigorous second opinion from a different AI rather than from Claude alone, or asks Claude to "debate codex", "argue with codex", "have codex push back on", or similar.
license: MIT
allowed-tools: Bash
---

# /debate — Claude vs Codex structured argumentation

This skill lets Claude run a multi-turn debate against the Codex app-server. Claude defends a position; Codex (with an adversary role pre-loaded) attacks it. They keep going until one side concedes verbatim, or both sides converge on a substantive resolution.

## When to use this skill

- The user has a non-trivial proposal, plan, or analysis they want stress-tested by an opposing intelligence, not by Claude alone.
- The user asks to "debate codex," "have codex argue back," "play devil's advocate via codex," "stress-test this with codex."
- You want a genuine second opinion on a contested call where Claude could be wrong.

**Do NOT use this skill for:**
- Quick yes/no questions — just answer.
- Tasks where Codex needs to *do* work (read files, write code, etc.). Use the Codex app-server's normal flow for that.
- Anything where the user hasn't asked for adversarial framing.

## Prerequisites

1. **Codex app-server running with WebSocket transport.** Check / start:
   ```bash
   pgrep -f "codex app-server.*--listen ws" >/dev/null || \
     echo "Codex app-server not running on WebSocket. Ask the user to start it with: codex app-server --listen ws://127.0.0.1:4500"
   ```
   Default URL is `ws://127.0.0.1:4500`. Override with `CODEX_WS_URL` env var.

2. **Python with `websockets`.** Verify: `python3 -c 'import websockets'`. Install if missing: `pip3 install websockets`.

## How to call Codex (protocol)

The skill's helper `debate.py` handles all of this — you don't write the JSON-RPC by hand. But understand the shape so you can debug if something breaks.

**Transport:** WebSocket, one JSON-RPC 2.0 message per text frame.

**Handshake (once per connection):**
```json
→ {"jsonrpc":"2.0","method":"initialize","id":1,"params":{"clientInfo":{"name":"claude-debate","title":"Claude /debate","version":"0.1.0"}}}
← {"id":1,"result":{...}}
→ {"jsonrpc":"2.0","method":"initialized","params":{}}
```

**Thread management:**
- `thread/start` with `{"model":"gpt-5.4-mini"}` returns a thread object with an `id`. Persist it.
- `thread/resume` with `{"threadId":"<id>"}` rejoins an existing conversation so codex keeps prior turns in context.

**Sending a turn:**
```json
→ {"jsonrpc":"2.0","method":"turn/start","id":3,
    "params":{"threadId":"<id>","input":[{"type":"text","text":"<message>"}]}}
```
`input` accepts `text`, `image`, `localImage`, `skill`, `mention`. Do NOT use `input_text` — it will fail with an `Invalid request` error.

**Receiving a streamed reply:**
- Token chunks: `method == "item/agentMessage/delta"`, body in `params.delta`.
- Reasoning items, tool calls, etc. arrive as `item/started` / `item/completed` events with various `item.type` values — ignore for plain chat.
- End of turn: `method == "turn/completed"`.
- Errors come back on the response with the original `id` and an `error` field.

**Interrupt a running turn** (use when codex starts doing something you don't want, e.g. tries to write code on a stray `/goal`):
```json
{"jsonrpc":"2.0","method":"turn/interrupt","id":N,"params":{"threadId":"<id>","turnId":"<id>"}}
```
You need the `turnId` from the `turn/started` event.

## How to debate (methodology)

The protocol is mechanical. The methodology is what makes the debate useful instead of two AIs vibing at each other.

### 1. Get a sharp proposition

Before invoking debate.py, write the proposition you'll defend in **one declarative sentence**. Bad: "We should think about pricing." Good: "Green Collective should raise the price of Morning Boost from $10.75 to $11.50 starting May 18, 2026, with a pre-registered rollback rule."

If you can't write the proposition in one sentence, the debate has no fixed point and will sprawl.

### 2. Set the adversary role on a fresh thread

Run once at the start:
```bash
~/.claude/skills/debate/debate.py reset
~/.claude/skills/debate/debate.py role "<adversary briefing>"
```

The adversary briefing should specify:
- That Codex takes the **adversarial side** (must attack, not balance).
- The proposition Claude is defending (so Codex knows what to attack).
- **One concise argument per turn** (3–5 sentences). Long replies make the thread unreadable and let bad arguments hide in volume.
- The concession word: `"I concede."` (exact string, so detection is unambiguous).
- That Codex must engage with what Claude actually said in the previous turn, not generic objections.
- A reminder that "find the truth, not be polite."

Use the briefing template at the end of this file. Tweak the proposition.

### 3. Open with your single strongest argument

Don't lead with the weakest premise or with throat-clearing. Your first turn should state the proposition and present **the one piece of evidence that most strongly supports it.** Codex will attack the strongest claim — that's the point.

### 4. Per-turn loop

For each round:
```bash
~/.claude/skills/debate/debate.py "<your argument>"
```
The reply streams to stdout. Read it carefully before composing the next turn.

**Each Claude turn must:**
- Engage with the specific objection Codex just raised, not pivot to a different topic.
- Acknowledge any point Codex made that's actually correct — this is intellectual honesty, not weakness. Then explain why it doesn't kill the proposition.
- Add one new piece of evidence or one tightening of the position.
- End with a question or challenge that forces Codex to commit further.

**Watch for these moves from Codex (and from yourself):**
- **Goalpost-shifting:** When a critique gets rebutted, the critic invents a new objection. If Codex does this 2+ rounds in a row, name it explicitly and demand falsification criteria.
- **Motte-and-bailey:** Strong claim, then retreat to a softer claim when challenged, then back to strong. Pin the position down.
- **Unfalsifiable position:** Critic rejects all possible evidence. If Codex won't name a single observation that would make it accept the proposition, that's a meta-concession.
- **Substantive convergence:** Both sides have made real concessions and the residual disagreement is about labeling/methodology rather than the underlying call. That's also a resolution.

### 5. Stopping conditions

Stop when **any** of these holds:
- Codex types `"I concede."` verbatim (the chosen signal).
- Codex's position narrows to something operationally indistinguishable from Claude's — that's substantive concession.
- Codex refuses to name any falsifying observation, after being directly asked.
- 10 rounds have elapsed without movement. Two AIs can argue forever; cap the cost.
- You realize Codex is right. Concede on Claude's side with `"I concede"` and adopt Codex's position. Intellectual honesty wins over winning.

### 6. Report back to the user

When the debate ends, tell the user:
- **Outcome** (Claude won / Codex won / convergence / impasse).
- **What changed in the proposition** between Claude's opening and final position — concessions made on each side.
- **Final agreed position** if there is one, or the residual disagreement.
- **Transcript file path** so they can audit (`/tmp/claude-debate/transcript.md` by default).

## Helper invocation cheatsheet

```bash
# Fresh debate
~/.claude/skills/debate/debate.py reset

# Brief Codex as adversary
~/.claude/skills/debate/debate.py role "$(cat <<'EOF'
<adversary briefing here>
EOF
)"

# Each round
~/.claude/skills/debate/debate.py "<your argument>"

# Override model (default gpt-5.4-mini)
CODEX_MODEL=gpt-5.4 ~/.claude/skills/debate/debate.py "<argument>"

# Override codex endpoint
CODEX_WS_URL=ws://127.0.0.1:4500 ~/.claude/skills/debate/debate.py "<argument>"

# Inspect transcript
cat /tmp/claude-debate/transcript.md
```

## Adversary briefing template

Use this as the `role` argument. Replace `{{PROPOSITION}}` with the one-sentence claim Claude will defend.

```text
You are now in a structured debate with Claude (another AI assistant). The proposition Claude is defending is:

  {{PROPOSITION}}

Your role: take the ADVERSARIAL side. Attack the proposition hard. Use every legitimate angle — internal consistency, evidence quality, alternative explanations, identification problems, cost/benefit framing, edge cases, risks. Find the strongest single objection per round and press it.

Rules:
- One concise argument per turn (3–5 sentences max).
- Engage directly with what Claude said in the prior turn — do not pivot to generic critiques.
- Do NOT concede unless Claude makes you genuinely unable to defend your position. If you concede, say exactly: "I concede."
- Otherwise keep pushing back. The goal is to find the truth, not to be polite.
- If you think Claude has conceded, accept it and stop.

Acknowledge in one short sentence and wait for Claude's opening argument.
```

## Failure modes

| Symptom | Likely cause | Fix |
|---|---|---|
| `Connection refused` | Codex app-server not running on ws | Ask user to start: `codex app-server --listen ws://127.0.0.1:4500` |
| `Invalid request: unknown variant input_text` | Wrong input schema | Helper already uses `type:"text"` — if you hand-craft a request, do the same |
| `missing field threadId` on `turn/start` | Lost thread id | `debate.py reset` to start fresh |
| `missing field turnId` on `turn/interrupt` | Need both ids | Capture `turn.id` from `turn/started` notification when sending interrupts |
| Codex starts running tools / writing code on a `/goal`-style message | `/goal` in turn text is interpreted as a real codex goal | Either avoid `/goal` syntax in messages, or interrupt immediately with `turn/interrupt` |
| Empty / no response | Codex used non-default event types | Helper handles `item/agentMessage/delta` + `turn/completed`; other event types are silently ignored |
| Two AIs agreeing too fast | Adversary briefing not strong enough | Add: "Do NOT be polite. Find the weakest link in Claude's argument and attack it." |
| Debate sprawls past 10 rounds with no movement | Both sides stuck | Cap and report the impasse — don't burn unbounded turns |

## What this skill does NOT do

- It does not pick the proposition for you — you write the one-sentence claim.
- It does not auto-detect concession — Claude reads each reply and decides.
- It does not run on stdio transport — Codex must be on WebSocket. If only stdio is available, ask the user to relaunch with `--listen ws://127.0.0.1:<port>`.
- It does not arbitrate which side won — that's Claude's call, reported to the user.
