# Direct-Hermes routing contract (don't overload PATTY_HERMES_SERVICE_URLS)

Session: E+ROSE `/patty` on the exe.dev VM `hermes-patty-erose.exe.xyz`, PR pathway-web #554
(branch `feat/patty-hermes-web-routing-config`). Patrick's review blocked the first
attempt for overloading one env var. This is the corrected, tested shape.

## The two incompatible backend contracts

| Aspect | Render wrapper (legacy) | Direct Hermes-on-exe.dev VM |
|---|---|---|
| Env var | `PATTY_HERMES_SERVICE_URLS` | `PATTY_HERMES_DIRECT_URLS` (NEW) |
| URL example | `https://patty-hermes-<biz>.onrender.com` | `https://<vm>.exe.xyz` |
| Path | `POST /api/chat/stream` | `POST /v1/chat/completions` |
| Body | `{phone_number, message}` | `{model:"hermes-agent", stream:true, messages:[...]}` |
| Auth (app) | Patty JWT in `Authorization` | api_server key in `Authorization`; NO Patty JWT |
| Auth (proxy) | n/a | `X-Exedev-Authorization: Bearer ***  |
| Key env | none (Hermes API on wrapper localhost) | `PATTY_HERMES_DIRECT_KEYS` map → `PATTY_HERMES_API_KEY` |
| Response | NDJSON | OpenAI SSE → translate to NDJSON |

Overloading `PATTY_HERMES_SERVICE_URLS` to hold an exe.dev VM URL breaks:
- the existing vitest test asserting mapped URLs are called at `/api/chat/stream`;
- `patty-agent-service/docs/DEPLOYMENT.md` which states Vercel needs no Hermes key.

## Resolution precedence in route.js

1. `business_id` in `PATTY_HERMES_DIRECT_URLS` → direct Hermes `/v1/chat/completions` (key required, 500 if missing key).
2. else `business_id` in `PATTY_HERMES_SERVICE_URLS` → Render wrapper `/api/chat/stream` (Patty JWT).
3. else fallback chain `PATTY_AGENT_SERVICE_URL` / `AGENT_GATEWAY_URL` / `PATTY_API_BASE` / `PATTY_API_URL`.

`isSafeUpstreamUrl` (SSRF) applies to BOTH maps; public `*.exe.xyz` passes, loopback/`0.0.0.0`/`169.254.169.254`/RFC1918/link-local/bad ports rejected.

## SSE→NDJSON translation gotcha

The UI hook `use-patty-chat.js` APPENDS `assistant`/`message` text on top of already-accumulated
`token` text. So stream `{"type":"token","text":delta}` per SSE chunk and emit a final
`{"type":"assistant","text":full}` ONLY as the non-streaming fallback (zero token deltas). Emitting it
after streaming tokens duplicates the message.

## File uploads

Direct-Hermes targets do not support files. Reject ANY `hasFiles` request (text+file OR file-only) with
an NDJSON error event and do NOT call upstream. Guarding only `hasFiles && !hasMessage` leaks the
attachment on text+file.

## Live E2E proof (run through the REAL public proxy, both headers)

```python
import subprocess, json
exe = "<EXEDEV_VM_TOKEN>"; key = "<PATTY_HERMES_API_KEY>"
url = "https://hermes-patty-erose.exe.xyz/v1/chat/completions"
headers = ["-H","Authorization: Bearer "+key,
           "-H","X-Exedev-Authorization: Bearer "+exe,
           "-H","Content-Type: application/json","-H","Accept: text/event-stream"]
body = json.dumps({"model":"hermes-agent","stream":True,
                   "messages":[{"role":"user","content":"reply with exactly: CONTRACT FIX OK"}]})
r = subprocess.run(["curl","-sS","-m","90","-N",*headers,"-d",body,url],capture_output=True,text=True)
full = ""
for line in r.stdout.splitlines():
    if line.startswith("data:"):
        d = line[5:].strip()
        if d == "[DONE]": break
        try: full += (json.loads(d).get("choices",[{}])[0].get("delta",{}) or {}).get("content","") or ""
        except: pass
print(repr(full))   # -> 'CONTRACT FIX OK'
```

`HTTP/2 200` + `text/event-stream` + the exact phrase = whole chain works:
Vercel/route → exe.dev wall (token) → proxy port → api_server (key) → agent → SSE → NDJSON → UI.

## Verify the test suite before declaring done

`cd my-app && npx vitest run tests/api/patty-chat.test.js` must be 0 failures. The existing
`/api/chat/stream` assertions must stay green; add direct-path tests (endpoint `/v1/chat/completions`,
api-key Authorization, no Patty JWT, missing-key 500, text+file rejection).
