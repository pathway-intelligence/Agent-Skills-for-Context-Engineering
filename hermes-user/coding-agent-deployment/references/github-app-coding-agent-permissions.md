# GitHub App permissions for a coding agent

Use this reference when creating a GitHub App for a coding worker that must clone, commit, push, open PRs, review PRs, read/respond to PR comments, and inspect CI.

## Repository permissions

Required:

- **Metadata**: Read-only (mandatory)
- **Contents**: Read and write
  - clone/fetch repository contents
  - create branches
  - push commits
- **Pull requests**: Read and write
  - open PRs
  - edit PR descriptions/titles
  - submit reviews/comments
  - approve/request changes if allowed by repo policy
- **Issues**: Read and write
  - PR conversation comments often use the Issues API
  - lets the bot read/respond to PR comments and issue links

Useful:

- **Checks**: Read-only
  - inspect check runs and CI status
- **Commit statuses**: Read-only
  - inspect older/status-context CI signals
- **Actions**: Read-only
  - inspect workflow runs and CI failures

Optional:

- **Code scanning alerts**: Read-only if the bot should understand code scanning findings.
- **Dependabot alerts**: Read-only if the bot should inspect dependency/security alert PRs.

Usually no access:

- **Workflows**: No access if there is no read-only option. Give write only if explicitly allowing the bot to edit `.github/workflows/*`.
- **Deployments**: No access unless the bot manages deploy status.
- **Discussions**: No access unless GitHub Discussions are part of workflow.
- **Merge queues**: No access unless the bot manages merge queues.
- **Packages**: No access unless the repo requires package registry operations.

Never grant for normal coding work:

- Administration
- Secrets
- Environments
- Deployments write
- Webhooks write
- Codespaces permissions
- Codespaces secrets
- Agent secrets
- Agent tasks
- Agent variables
- Copilot agent settings
- Dependabot secrets
- Organization/account administration

## Webhooks and events

For a Slack/manual-driven agent, set webhooks off and subscribe to no events.

Only enable GitHub webhooks if the agent should proactively react to GitHub events. Useful future events:

- Pull request
- Pull request review
- Pull request review comment
- Issue comment
- Check run
- Check suite

GitHub webhooks do not trigger Linear-ticket work. Use Linear polling/webhooks for Linear assignments.

## App vs personal account installation

For organization-owned repos, the clean setup is an org-installed GitHub App with selected repositories. If the user is not an org owner and cannot install the app on the org, use a fine-grained PAT temporarily or ask an org owner to install the app.

Personal-account GitHub App installs generally cover personal repos, not clean selected access to org repos.

## Values needed by the agent runtime

For GitHub App installation-token auth:

```env
GITHUB_APP_ID=...
GITHUB_APP_INSTALLATION_ID=...
GITHUB_APP_PRIVATE_KEY_PATH=/srv/<agent>/env/<agent>-github-app.pem
```

Do not use Client ID/Client Secret for this path. Those are for user OAuth flows.

The runtime should mint a short-lived installation token and expose it as:

```env
GITHUB_TOKEN=<installation-token>
GH_TOKEN=<installation-token>
```

Use HTTPS remotes with these tokens, not SSH remotes.
