#!/usr/bin/env python3
"""
debate.py — single-turn helper for the /debate skill.

Talks to a running `codex app-server` over WebSocket JSON-RPC, persists the
thread id on disk so successive calls continue the same conversation, streams
codex's reply to stdout, and appends to a transcript.

Subcommands
-----------
  debate.py reset                  Forget the saved thread id (next message starts fresh)
  debate.py role "<text>"          Set codex's adversary role (first turn of new thread)
  debate.py "<your message>"       Send one debate turn; stream reply to stdout

Environment
-----------
  CODEX_WS_URL                     ws://host:port of codex app-server.
                                   Defaults to ws://127.0.0.1:4500.
  CODEX_MODEL                      Model id (e.g. gpt-5.4-mini, gpt-5.4, gpt-5.5).
                                   Defaults to gpt-5.4-mini for speed.
  DEBATE_STATE_DIR                 Where to keep thread id + transcript.
                                   Defaults to /tmp/claude-debate.

The script does NOT decide when the debate ends. Claude reads each reply and
chooses whether to send another turn or stop.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

try:
    import websockets
except ImportError:
    sys.stderr.write("debate.py: missing dependency `websockets`. Install with: pip3 install websockets\n")
    sys.exit(2)

WS_URL = os.environ.get("CODEX_WS_URL", "ws://127.0.0.1:4500")
MODEL = os.environ.get("CODEX_MODEL", "gpt-5.4-mini")
STATE_DIR = Path(os.environ.get("DEBATE_STATE_DIR", "/tmp/claude-debate"))
STATE_DIR.mkdir(parents=True, exist_ok=True)
THREAD_FILE = STATE_DIR / "thread-id"
LOG_FILE = STATE_DIR / "transcript.md"


def usage_and_exit():
    sys.stderr.write(__doc__)
    sys.exit(2)


async def send_turn(message: str) -> str:
    """Send one debate turn, stream the reply to stdout, return the full reply."""
    async with websockets.connect(WS_URL, open_timeout=5, max_size=None) as ws:
        async def send(m):
            await ws.send(json.dumps(m))

        # 1. Handshake
        await send({
            "jsonrpc": "2.0", "method": "initialize", "id": 1,
            "params": {"clientInfo": {
                "name": "claude-debate", "title": "Claude /debate", "version": "0.1.0"
            }},
        })
        await asyncio.wait_for(ws.recv(), 3)
        await send({"jsonrpc": "2.0", "method": "initialized", "params": {}})

        # 2. Resume thread if known, otherwise start a fresh one.
        tid = None
        if THREAD_FILE.exists():
            tid = THREAD_FILE.read_text().strip() or None

        if tid:
            await send({
                "jsonrpc": "2.0", "method": "thread/resume", "id": 2,
                "params": {"threadId": tid},
            })
            end = asyncio.get_event_loop().time() + 4
            resumed = False
            while asyncio.get_event_loop().time() < end:
                try:
                    raw = await asyncio.wait_for(ws.recv(), 0.4)
                except asyncio.TimeoutError:
                    continue
                m = json.loads(raw)
                if m.get("id") == 2:
                    if "error" in m:
                        tid = None  # thread vanished, fall through to start
                    else:
                        resumed = True
                    break
            if not resumed and tid is None:
                pass  # start fresh below

        if not tid:
            await send({
                "jsonrpc": "2.0", "method": "thread/start", "id": 2,
                "params": {"model": MODEL},
            })
            end = asyncio.get_event_loop().time() + 5
            while asyncio.get_event_loop().time() < end:
                try:
                    raw = await asyncio.wait_for(ws.recv(), 0.4)
                except asyncio.TimeoutError:
                    continue
                m = json.loads(raw)
                if m.get("id") == 2 and "result" in m:
                    tid = m["result"]["thread"]["id"]
                    THREAD_FILE.write_text(tid)
                    break

        if not tid:
            sys.stderr.write("debate.py: failed to start or resume a thread\n")
            sys.exit(1)

        # 3. Send the turn and stream the reply.
        await send({
            "jsonrpc": "2.0", "method": "turn/start", "id": 3,
            "params": {
                "threadId": tid,
                "input": [{"type": "text", "text": message}],
            },
        })

        out_chunks = []
        while True:
            try:
                raw = await asyncio.wait_for(ws.recv(), 120)
            except asyncio.TimeoutError:
                sys.stderr.write("\ndebate.py: codex went silent (timeout)\n")
                break
            m = json.loads(raw)
            if "error" in m:
                sys.stderr.write(f"\ndebate.py error: {m['error']}\n")
                break
            method = m.get("method", "")
            params = m.get("params", {}) or {}
            if method == "item/agentMessage/delta":
                delta = params.get("delta", "")
                out_chunks.append(delta)
                sys.stdout.write(delta)
                sys.stdout.flush()
            elif method == "turn/completed":
                sys.stdout.write("\n")
                sys.stdout.flush()
                break

        return "".join(out_chunks)


def append_log(label: str, body: str):
    with LOG_FILE.open("a") as f:
        f.write(f"\n## {label}\n\n{body}\n")


def main():
    if len(sys.argv) < 2:
        usage_and_exit()

    cmd = sys.argv[1]

    if cmd == "reset":
        if THREAD_FILE.exists():
            THREAD_FILE.unlink()
        if LOG_FILE.exists():
            LOG_FILE.unlink()
        print("debate state reset", file=sys.stderr)
        return

    if cmd == "role":
        if len(sys.argv) < 3:
            usage_and_exit()
        role_text = sys.argv[2]
        # Always start the role on a fresh thread.
        if THREAD_FILE.exists():
            THREAD_FILE.unlink()
        append_log("ROLE (Claude → Codex)", role_text)
        reply = asyncio.run(send_turn(role_text))
        append_log("Codex acknowledgement", reply)
        return

    # Default: treat sys.argv[1] as the message body for one debate turn.
    message = sys.argv[1]
    append_log("Claude", message)
    reply = asyncio.run(send_turn(message))
    append_log("Codex", reply)


if __name__ == "__main__":
    main()
