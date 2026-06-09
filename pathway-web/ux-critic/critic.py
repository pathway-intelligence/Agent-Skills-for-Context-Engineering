#!/usr/bin/env python3
"""
critic.py — single-turn helper for the /ux-critic skill.

Talks to a running `codex app-server` over WebSocket JSON-RPC, persists the
thread id on disk so successive calls continue the same conversation, streams
codex's reply to stdout, and appends to a transcript. Supports attaching one
or more screenshots so Codex can actually SEE the page it is critiquing.

Subcommands
-----------
  critic.py reset                          Forget the saved thread (next message starts fresh)
  critic.py role "<text>"                  Set codex's UX-critic role (first turn of new thread)
  critic.py [--image PATH ...] "<message>" Send one turn (optionally with screenshots); stream reply

Environment
-----------
  CODEX_WS_URL    ws://host:port of codex app-server. Default ws://127.0.0.1:4500.
                  Shares /debate's server fine — each skill keeps its own thread
                  (separate state dir), so both can run at once without colliding.
  CODEX_MODEL     Model id. Default gpt-5.4 (vision-capable; override for speed/quality).
  CRITIC_STATE_DIR  Where to keep thread id + transcript. Default /tmp/claude-ux-critic.

The script does NOT decide when the critique is done. Claude reads each reply
and decides whether Codex has signed off.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

try:
    import websockets
except ImportError:
    sys.stderr.write("critic.py: missing dependency `websockets`. Install with: pip3 install websockets\n")
    sys.exit(2)

WS_URL = os.environ.get("CODEX_WS_URL", "ws://127.0.0.1:4500")
MODEL = os.environ.get("CODEX_MODEL", "gpt-5.4")
STATE_DIR = Path(os.environ.get("CRITIC_STATE_DIR", "/tmp/claude-ux-critic"))
STATE_DIR.mkdir(parents=True, exist_ok=True)
THREAD_FILE = STATE_DIR / "thread-id"
LOG_FILE = STATE_DIR / "transcript.md"


def usage_and_exit():
    sys.stderr.write(__doc__)
    sys.exit(2)


def build_input(message: str, image_paths):
    """Build the JSON-RPC `input` array: text first, then any local screenshots."""
    items = [{"type": "text", "text": message}]
    for p in image_paths:
        ap = str(Path(p).expanduser().resolve())
        if not Path(ap).exists():
            sys.stderr.write(f"critic.py: image not found, skipping: {ap}\n")
            continue
        # codex app-server accepts local image attachments via the `localImage` item.
        items.append({"type": "localImage", "path": ap})
    return items


async def send_turn(message: str, image_paths) -> str:
    """Send one turn (text + optional screenshots), stream the reply, return it."""
    async with websockets.connect(WS_URL, open_timeout=5, max_size=None) as ws:
        async def send(m):
            await ws.send(json.dumps(m))

        # 1. Handshake
        await send({
            "jsonrpc": "2.0", "method": "initialize", "id": 1,
            "params": {"clientInfo": {
                "name": "claude-ux-critic", "title": "Claude /ux-critic", "version": "0.1.0"
            }},
        })
        await asyncio.wait_for(ws.recv(), 3)
        await send({"jsonrpc": "2.0", "method": "initialized", "params": {}})

        # 2. Resume saved thread if any, else start fresh.
        tid = None
        if THREAD_FILE.exists():
            tid = THREAD_FILE.read_text().strip() or None

        if tid:
            await send({
                "jsonrpc": "2.0", "method": "thread/resume", "id": 2,
                "params": {"threadId": tid},
            })
            end = asyncio.get_event_loop().time() + 4
            while asyncio.get_event_loop().time() < end:
                try:
                    raw = await asyncio.wait_for(ws.recv(), 0.4)
                except asyncio.TimeoutError:
                    continue
                m = json.loads(raw)
                if m.get("id") == 2:
                    if "error" in m:
                        tid = None  # thread vanished; start fresh below
                    break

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
            sys.stderr.write("critic.py: failed to start or resume a thread\n")
            sys.exit(1)

        # 3. Send the turn and stream the reply.
        await send({
            "jsonrpc": "2.0", "method": "turn/start", "id": 3,
            "params": {"threadId": tid, "input": build_input(message, image_paths)},
        })

        out_chunks = []
        while True:
            try:
                raw = await asyncio.wait_for(ws.recv(), 180)
            except asyncio.TimeoutError:
                sys.stderr.write("\ncritic.py: codex went silent (timeout)\n")
                break
            m = json.loads(raw)
            if "error" in m:
                sys.stderr.write(f"\ncritic.py error: {m['error']}\n")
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


def parse_turn_args(argv):
    """Split [--image PATH ...] <message> ; returns (message, [paths])."""
    images, rest = [], []
    i = 0
    while i < len(argv):
        if argv[i] in ("--image", "-i") and i + 1 < len(argv):
            images.append(argv[i + 1])
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    if len(rest) != 1:
        usage_and_exit()
    return rest[0], images


def main():
    if len(sys.argv) < 2:
        usage_and_exit()

    cmd = sys.argv[1]

    if cmd == "reset":
        if THREAD_FILE.exists():
            THREAD_FILE.unlink()
        if LOG_FILE.exists():
            LOG_FILE.unlink()
        print("ux-critic state reset", file=sys.stderr)
        return

    if cmd == "role":
        if len(sys.argv) < 3:
            usage_and_exit()
        role_text = sys.argv[2]
        if THREAD_FILE.exists():
            THREAD_FILE.unlink()  # role always starts a fresh thread
        append_log("ROLE (Claude → Codex)", role_text)
        reply = asyncio.run(send_turn(role_text, []))
        append_log("Codex acknowledgement", reply)
        return

    # Default: one critique turn, optionally with screenshots.
    message, images = parse_turn_args(sys.argv[1:])
    append_log("Claude" + (f" (+{len(images)} screenshot)" if images else ""), message)
    reply = asyncio.run(send_turn(message, images))
    append_log("Codex", reply)


if __name__ == "__main__":
    main()
