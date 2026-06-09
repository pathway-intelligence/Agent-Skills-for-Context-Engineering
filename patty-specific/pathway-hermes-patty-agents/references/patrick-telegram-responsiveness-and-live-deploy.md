# Patrick Telegram responsiveness and live exe.dev deploy

Use this when changing Patrick's runtime behavior/personality, especially messaging responsiveness, grill/kickoff expectations, or Telegram update cadence.

## Durable lesson

Patrick behavior changes are generated at startup from source. Do not patch only the live `/var/data/hermes/SOUL.md` or live skills: that will be overwritten on restart. Patch both:

- `hermes-patrick/src/hermes_patrick/start.py` for generated `SOUL.md`
- `hermes-patrick/skills/<skill>/SKILL.md` for bundled skills copied into `HERMES_HOME`

For orchestration behavior, update `skills/patrick-kanban-orchestrator/SKILL.md` as well as Patrick's SOUL. The SOUL tells Patrick what he is; the skill controls the class workflow he must load for coding requests.

## Responsiveness policy captured from session

For Patrick on Telegram:

- For non-trivial requests, Patrick should send a short human-authored start/update message as soon as he can before heavy execution or worker dispatch.
- Do not use a canned automated Telegram acknowledgement in `pre_gateway_dispatch`; it feels dumb and context-free. The `patrick-kanban-router` plugin should route/create the board, not send a generic ack.
- The start note should be real Patrick context, e.g. `bet — I’m checking repo/base now, then I’ll write the kickoff and spin up Patapops if needed.`
- Confirm he is starting and name the first concrete step.
- Send a visible grill/kickoff doc before creating Patapop cards.
- Include repo/base guess, PR grouping, task split, assumptions, blocking questions if any, and validation/review plan.
- Send compact progress updates at meaningful milestones: repo/base selected, cards created, worker handoff, integration start/finish, validation start/finish, browser verification for UI work, reviewer start/finish, blocker, PR opened/updated, final report.
- Final complete PR reports must include Vercel preview/deployed links found from the GitHub PR page/checks/deployments. If no Vercel link is available yet, explicitly say `Vercel previews: pending/not found yet`; do not silently omit or invent links.
- During long waits, send a truthful “still cooking” update roughly every 15-30 minutes if meaningful status exists.
- Slack remains more conservative; do not apply Telegram chatter blindly to Slack channels.

## Manual live deploy pattern

When you need a live Patrick update before the branch is merged:

1. Patch source locally.
2. Verify syntax locally in a venv per Patricia repo rule, e.g.:

```bash
cd hermes-patrick
python3 -m venv .venv
. .venv/bin/activate
python -m compileall -q src
```

3. Sync the current local Patrick wrapper into the VM deploy checkout:

```bash
rsync -az --delete \
  --exclude '.venv' \
  --exclude '__pycache__' \
  --exclude '.pytest_cache' \
  --exclude '.mypy_cache' \
  hermes-patrick/ \
  exedev@hermes-patrick.exe.xyz:/srv/patrick/deploy-checkouts/patrick/hermes-patrick/ \
  -e 'ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes'
```

4. Run deploy using the pre-synced checkout so the VM does not fetch `origin/main` and wipe local changes:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@hermes-patrick.exe.xyz \
  'cd /srv/patrick/deploy-checkouts/patrick && PATRICK_SKIP_GIT=1 PATRICK_SKIP_DOPPLER=1 bash hermes-patrick/deploy/exe-dev/deploy-patrick.sh local-responsive-telegram'
```

5. Verify generated live artifacts and readiness from inside the container/VM:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@hermes-patrick.exe.xyz \
  'cd /srv/patrick/deploy-checkouts/patrick/hermes-patrick/deploy/exe-dev && docker compose -p hermes-patrick exec -T hermes-patrick sh -lc "grep -n \"messaging-facing\|grill/kickoff doc\|Telegram is more chatty\|User responsiveness contract\|Step 0.5\" /var/data/hermes/SOUL.md /var/data/hermes/skills/patrick-kanban-orchestrator/SKILL.md | head -30"'

ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@hermes-patrick.exe.xyz \
  'curl -fsS http://127.0.0.1:8081/health && printf "\n" && curl -fsS http://127.0.0.1:8081/ready'
```

For Telegram progress-behavior changes, verify the live plugin is not sending a canned pre-dispatch ack and still compiles:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@hermes-patrick.exe.xyz \
  'cd /srv/patrick/deploy-checkouts/patrick/hermes-patrick/deploy/exe-dev && docker compose -p hermes-patrick exec -T hermes-patrick sh -lc "! grep -q _send_telegram_ack /var/data/hermes/plugins/patrick-kanban-router/__init__.py && /opt/hermes/.venv/bin/python -m py_compile /var/data/hermes/plugins/patrick-kanban-router/__init__.py"'
```

If you cannot safely send a real Telegram message, verify generated `SOUL.md` and `patrick-kanban-orchestrator/SKILL.md` contain the human-authored start/update and milestone-progress policy.

6. Commit and push the source changes so future deploys do not revert the live fix. If an open Patrick PR exists, comment with verification proof.

## Pitfalls

- `PATRICK_SKIP_GIT=1` is the key for pre-synced manual deploys. Without it, the deploy script fetches/checks out the requested ref and can discard unmerged local fixes.
- Verify live generated files, not just local source. Patrick writes generated `SOUL.md` and bootstraps skills during container startup.
- Health may briefly return 503 while the Hermes gateway warms up. Treat final `/health` + `/ready` success as the signal, not the first transient curl failure.
- Do not create a narrow one-session skill for this. Keep it under the Pathway Hermes Patty/Patrick umbrella.
