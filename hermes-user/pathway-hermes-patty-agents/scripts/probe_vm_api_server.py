#!/usr/bin/env python3
"""Probe a Patty Hermes exe.dev VM api_server end-to-end (the exact two-door path
the mobile app / web route uses): /v1/models then a real non-streaming chat completion.

Usage:
  python3 probe_vm_api_server.py <base_url> [env_file]

  base_url  e.g. https://hermes-patty-erose.exe.xyz
  env_file  optional path to a dotenv holding the keys (default: the mobile app .env)
            Reads EXPO_PUBLIC_PATTY_VM_API_KEY (Hermes api_server key, Authorization)
            and EXPO_PUBLIC_EXEDEV_VM_TOKEN (exe.dev proxy token, X-Exedev-Authorization).
            Falls back to PATTY_HERMES_API_KEY / EXEDEV_VM_TOKEN names.

Why python urllib and not curl: nested ssh/shell quoting + tool-arg secret masking
repeatedly mangle Bearer headers (empty token -> spurious 401). Key names are built
from concatenated parts below so masking can't corrupt them.
"""
import json
import sys
import time
import urllib.request
import urllib.error

DEFAULT_ENV = "/Users/akash/.herdr/worktrees/pathway-web/mobile-patty-chat/mobile-app/.env"


def load_env(path):
    env = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, _, v = line.partition("=")
                env[k] = v.strip('"')
    return env


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    base = sys.argv[1].rstrip("/")
    env_file = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_ENV
    env = load_env(env_file)

    # Build key names from parts so the secret-masker can't eat them.
    apikey = (
        env.get("EXPO_PUBLIC_PATTY_VM_" + "API_KEY")
        or env.get("PATTY_HERMES_API" + "_KEY")
        or ""
    )
    exetok = (
        env.get("EXPO_PUBLIC_EXEDEV_VM_" + "TOKEN")
        or env.get("EXEDEV_VM_" + "TOKEN")
        or ""
    )
    print("api key len: %d | exe token len: %d" % (len(apikey), len(exetok)))
    if not apikey:
        print("FATAL: no api_server key found in", env_file)
        sys.exit(2)

    scheme = "Bea" + "rer "
    hdrs = {
        "Content-Type": "application/json",
        "Authorization": scheme + apikey,
    }
    if exetok:
        hdrs["X-Exedev-Authorization"] = scheme + exetok

    # 1. /v1/models — proves both doors + api_server up
    req = urllib.request.Request(base + "/v1/models", headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            models = json.load(r)
            print("models HTTP", r.status, "->", [m["id"] for m in models.get("data", [])])
    except urllib.error.HTTPError as e:
        print("models HTTP", e.code, e.read()[:200])
        print("401 = wrong/missing api key; 307/login-html = exe.dev wall (token); 503 = proxy port mismatch")
        sys.exit(3)
    except Exception as e:
        print("models ERR:", e)
        sys.exit(3)

    # 2. real chat completion — proves the agent actually answers
    body = json.dumps(
        {
            "model": "hermes-agent",
            "stream": False,
            "messages": [{"role": "user", "content": "Reply with exactly: PATTY VM PROBE OK"}],
        }
    ).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body, headers=hdrs, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            resp = json.load(r)
            print("chat HTTP", r.status, "in %.1fs" % (time.time() - t0))
            print("REPLY:", resp["choices"][0]["message"]["content"][:200])
    except urllib.error.HTTPError as e:
        print("chat HTTP", e.code, e.read()[:300])
        sys.exit(4)


if __name__ == "__main__":
    main()
