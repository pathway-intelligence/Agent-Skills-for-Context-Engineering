# Mobile routing env verification for per-business Patty VMs

Use when wiring a business's mobile Patty chat to a dedicated Hermes Patty VM through pathway-web.

## Flow

1. Verify the VM name and share port:

```bash
ssh exe.dev ls
ssh exe.dev share show <vm-name>
```

For mobile/direct Hermes routing, the share port should point to the Hermes api_server port, commonly `8000`, not the dashboard port.

2. Verify the VM itself is healthy:

```bash
ssh exedev@<vm>.exe.xyz 'curl -fsS http://127.0.0.1:8080/health && curl -fsS http://127.0.0.1:8080/ready'
```

3. Verify pathway-web env maps are present for the business id:

- `PATTY_HERMES_DIRECT_URLS`
- `PATTY_HERMES_DIRECT_KEYS`
- `EXEDEV_VM_TOKENS`

These are JSON maps keyed by `business_id`. Preview may already be wired while Production is missing.

4. If Production is missing entries, copy the business entry from Preview only when you have confirmed the Preview URL/key/token are the intended production VM values. Update all three Production env vars, then redeploy pathway-web.

5. Redeploy with the correct scope/team:

```bash
vercel redeploy <current-production-deployment-url> --target production --scope pathway-intelligence
```

6. Probe route liveness:

```bash
curl -sS -o - -w '\n%{http_code}\n' https://www.workwithpathway.com/api/patty/mobile/chat
```

Expected without a mobile Bearer token: `401 {"error":"Authentication required"}`. That means the route is alive; it is not an end-to-end authenticated mobile chat test.

## Pitfalls

- `vercel env pull --environment=production` can show missing/empty encrypted sensitive values even after `vercel env ls` shows the Production keys were created. Use `vercel env ls`, redeploy, and runtime probes rather than assuming the pull output is authoritative.
- Updating Vercel env vars is not enough. Existing serverless functions keep their old env until redeployed.
- `vercel redeploy` without the team scope can search a personal context and fail to find the deployment.
- Do not claim mobile end-to-end success unless you tested with a real authenticated mobile Bearer token. An unauthenticated 401 only proves route liveness.
