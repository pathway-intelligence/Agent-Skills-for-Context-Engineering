---
name: exe-dev-deployment-verification
description: Use when checking whether a GitHub PR, branch, or commit is already deployed on an exe.dev VM without necessarily redeploying it.
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [exe-dev, deploy, verification, github, docker-compose, staging]
---

# exe-dev deployment verification

Use this when the user asks whether a PR, branch, or commit is deployed on an exe.dev VM. The goal is proof, not vibes, and not an accidental redeploy.

## Workflow

1. Resolve the target revision.
   - Use `gh pr view <PR> --json headRefName,headRefOid,baseRefName,state,url` for PRs.
   - Fetch the PR head locally with `git fetch origin pull/<PR>/head:refs/remotes/origin/pr-<PR> --force`.
   - Record the exact head SHA.

2. Identify what should be compared.
   - List PR changes with `git diff --name-only <base>...refs/remotes/origin/pr-<PR>`.
   - Prioritize runtime-relevant files: deploy scripts, compose files, prompts, skills, app source, package manifests, and generated runtime config templates.

3. Inspect the VM without changing it.
   - SSH to the expected exe.dev host.
   - Check hostname and deploy checkout path.
   - If the checkout has `.git`, compare `git rev-parse HEAD` to the PR SHA.
   - If the checkout was tar-streamed without `.git`, treat that as expected and compare file hashes instead.

4. Compare deterministic content.
   - Local PR file hash: `git show <pr-ref>:<path> | shasum -a 256`.
   - VM checkout hash: `sha256sum /srv/<app>/deploy-checkouts/<name>/<path>`.
   - Every changed runtime-relevant file should match before calling the PR deployed.

5. Verify the running runtime, not just the checkout.
   - Run VM-local `/health` and `/ready` on the service's bound localhost port.
   - Run `docker compose ps` for the service.
   - If a changed file is baked into the container image or mounted into runtime, hash the running container copy with `docker compose exec -T <service> sh -lc 'sha256sum <runtime-path>'`.
   - For Patricia skills, `/app/hermes-patricia/skills/<file>` is a useful runtime path.

6. Report concisely.
   - Answer yes/no first.
   - Include PR SHA, VM host, health/ready status, container status, and the matching or differing hashes.
   - Mention `.git` absence as a streamed-checkout caveat, not a failure.

## Pitfalls

- Do not redeploy just to answer whether something is deployed.
- Do not rely on public exe.dev HTTPS health endpoints; they may redirect to login. VM-local health is authoritative.
- Do not claim deployment from a matching checkout alone when the changed file must be present inside the running container. Verify the runtime path too.
- Do not call `NO_GIT` a failure for tar-streamed checkouts. Use hashes.
- Keep the report short and evidence-backed: failing path/log first if something is not deployed; direct proof first if it is.

## Patricia staging example

For `patricia-staging.exe.xyz`, historical shape:

- host: `exedev@patricia-staging.exe.xyz`
- checkout: `/srv/patricia/deploy-checkouts/patricia`
- compose dir: `/srv/patricia/deploy-checkouts/patricia/hermes-patricia/deploy/exe-dev`
- compose project: `hermes-patricia`
- service: `hermes-patricia`
- health port: `127.0.0.1:8080`
- Patricia skill runtime path example: `/app/hermes-patricia/skills/customer-task-management.md`
