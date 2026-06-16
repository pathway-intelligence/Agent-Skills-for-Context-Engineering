# Patrick Slack Automation Intake Channels

Session learning from implementing an always-on Patrick automation intake lane.

## Durable pattern

Patrick's Hermes Slack gateway supports the routing primitive via `free_response_channels`.

Recommended environment shape:

```bash
SLACK_ALLOWED_CHANNELS=<automation_channel_id>
SLACK_FREE_RESPONSE_CHANNELS=<automation_channel_id>
SLACK_REQUIRE_MENTION=true
```

The Slack app must still be invited to the target channel.

## Runtime behavior to encode

For free-response channels, Patrick should treat every normal human channel message as an automation idea/request intake:

1. Decide whether the message contains a concrete automatable engineering/product workflow.
2. If it is casual chat, thanks, status chatter, or too vague to implement safely, reply briefly that there is no concrete automation to build yet; ask only for missing trigger/outcome if that would make it actionable.
3. If it is automatable, immediately run Patrick triage: infer repo/base, choose direct Patrick vs Patapop dispatch, create branches/cards as appropriate, validate, and raise a PR for human review.
4. Never merge PRs.

## Patricia/hermes-patrick implementation notes

Useful files:

- `hermes-patrick/src/hermes_patrick/start.py` — generated SOUL and rendered Slack config.
- `hermes-patrick/src/hermes_patrick/config.py` — env parsing/defaults.
- `hermes-patrick/.env.example` — operator env template.
- `hermes-patrick/README.md` — Slack setup docs.
- `hermes-patrick/tests/test_config_max_turns.py` — config/SOUL regression coverage.

## Validation recipe

For Patricia Python work, use a venv:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r hermes-patrick/requirements.txt pytest
pytest hermes-patrick/tests/test_config_max_turns.py hermes-patrick/tests/test_patrick_kanban_router.py
```

Test assertions worth keeping:

- rendered config includes `slack.require_mention: true`;
- rendered config includes the expected `slack.allowed_channels`;
- rendered config includes the expected `slack.free_response_channels`;
- built Patrick SOUL includes automation-intake behavior and PR-for-human-review language.

## Pitfalls

- Do not set `SLACK_REQUIRE_MENTION=false` globally just to make one channel always-on.
- Do not claim the channel is live until env vars are deployed and Patrick is invited to the Slack channel.
- If connected messaging tools can only list/send to existing targets, they cannot create/admin Slack channels; report the remaining manual/admin step precisely.
