# Patrick-style GitHub App runtime and protected operator dashboard

Use this reference when deploying a Hermes-backed coding agent that uses a GitHub App and needs an operator-visible dashboard.

## GitHub App runtime token minting

A GitHub App setup needs more than env passthrough. At process startup, the wrapper should:

1. Read `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, and `GITHUB_APP_PRIVATE_KEY_PATH`.
2. Normalize the private-key path if the host env file uses a host path but the container sees a mounted path, e.g. `/srv/patrick/env/key.pem` -> `/run/patrick-env/key.pem`.
3. Strip accidental quotes from env-file values before converting to `Path`.
4. Sign a JWT with RS256 using the private key.
5. POST to `https://api.github.com/app/installations/{installation_id}/access_tokens` with the JWT bearer token.
6. Export the returned short-lived token as both `GITHUB_TOKEN` and `GH_TOKEN` in the child Hermes runtime env and generated `.env`.
7. Verify with `gh api /installation/repositories` and `gh repo view OWNER/REPO` from inside the live runtime.

Do not claim the GitHub App works just because App ID / Installation ID / key path are present.

## Secret mount permissions in non-root containers

If the container runs as a non-root user (Patrick used UID/GID `10000`) and a host env directory is mounted read-only:

```bash
sudo chmod 711 /srv/patrick/env
sudo chown 10000:10000 /srv/patrick/env/patrick-github-app.pem
sudo chmod 600 /srv/patrick/env/patrick-github-app.pem
```

The parent directory needs execute permission for traversal. `700` owned by the SSH user will make `Path.exists()` or `openssl -sign` fail inside the container with `PermissionError`, even when the file itself looks correct from the host.

Bake this into the deploy script after env materialization. Otherwise a successful manual fix can be undone by the next deploy.

## Protected operator dashboard pattern

For a small built-in status/log dashboard:

- Route: `/dashboard` on the existing health/status server.
- Auth: require a random `PATRICK_DASHBOARD_TOKEN`-style secret.
- Accept auth via `Authorization: Bearer <token>` for curl and via an HttpOnly cookie for browser use.
- Optional first-login convenience: `GET /dashboard?token=<token>` validates the token, sets the cookie with `HttpOnly; Secure; SameSite=Lax`, and redirects to `/dashboard` so the token is not kept in the visible URL.
- Fail closed if the token is missing from env.
- Add `/dashboard/logout` to clear the cookie.
- HTML-escape all log text and redact token-shaped strings before rendering.
- Add `X-Frame-Options: DENY` and `X-Content-Type-Options: nosniff`.
- Prefer SSH-tunneled localhost access first. For broadly shared Pathway-only access, put Cloudflare Access / Google OIDC / a real reverse proxy auth layer in front rather than hand-rolling OAuth in the tiny health server.

Verification checklist:

```bash
curl -sS http://127.0.0.1:8081/ready
curl -sS -o /tmp/unauth -w '%{http_code}\n' http://127.0.0.1:8081/dashboard  # expect 403
curl -sS -H "Authorization: Bearer $PATRICK_DASHBOARD_TOKEN" \
  -o /tmp/auth -w '%{http_code}\n' http://127.0.0.1:8081/dashboard  # expect 200
```

## Operator workflow

For first real coding tasks, keep two views open:

- Dashboard or `docker logs -f` for runtime/log visibility.
- A workspace pane watching `git status`, current branch, and recent commits.

Ask the agent to post Slack thread progress after major phases: inspect, edit, test, push, PR.
