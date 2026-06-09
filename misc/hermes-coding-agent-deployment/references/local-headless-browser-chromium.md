# Local headless Chromium for Dockerized Hermes coding agents

Use this when a deployed Hermes wrapper has the `browser` toolset or Playwright MCP enabled but needs local headless browser execution inside the container, not Browserbase/cloud-only behavior.

## Durable pattern

Install a system Chromium binary in the image layer that builds the Hermes wrapper, not in a one-off deploy script or live container shell. For Patrick-style wrappers, that means `hermes-<agent>/Dockerfile`.

Minimal Dockerfile pattern:

```Dockerfile
ENV DEBIAN_FRONTEND=noninteractive \
    CHROME_BIN=/usr/bin/chromium \
    CHROMIUM_PATH=/usr/bin/chromium \
    PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates gnupg chromium \
    ... \
    && rm -rf /var/lib/apt/lists/*
```

Keep existing package installs in the same `apt-get update` layer when practical so the image has one clear system-dependency pantry. `PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1` avoids extra browser downloads when using the system binary.

## Verification

Build the same Dockerfile/context the deploy uses. If local Compose is unavailable, plain Docker is fine:

```bash
docker build -f hermes-<agent>/Dockerfile -t pathway/hermes-<agent>:chromium-check .
docker run --rm --entrypoint /bin/sh pathway/hermes-<agent>:chromium-check -lc '
  echo CHROME_BIN=$CHROME_BIN
  command -v chromium
  chromium --version
  chromium --headless --no-sandbox --disable-gpu \
    --dump-dom data:text/html,"<p>CHROMIUM_OK</p>" 2>/dev/null | grep CHROMIUM_OK
'
```

DBus warnings during the headless Chromium smoke are normal in slim containers if the DOM dump succeeds. Do not treat those warnings as failure.

## Pitfalls

- Do not encode this as a live-container hotfix; redeploy/recreate will lose it.
- Do not put it in a download/deploy script unless that script actually builds the image. The durable source is the Dockerfile.
- Do not claim browser verification is available until the image build and a headless launch smoke pass.
- Avoid installing Playwright-downloaded browsers unless the project explicitly needs them; system Chromium is smaller and more deterministic for basic local headless use.