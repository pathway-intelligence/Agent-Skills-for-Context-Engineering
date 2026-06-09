# Command: respond-intro-emails

Check open Linear tickets labeled "Adarsh-email-response", draft replies for each, and send only after explicit user approval.

## Steps

### 1. Fetch open Linear tickets

Use `mcp__linear-server__list_issues` to find open issues with the `Adarsh-email-response` label on team `c7caa2cd-a90e-488f-b21d-55ebb3c4c04b` (Pathway AI) that are not in a completed/cancelled state.

For each ticket, extract the person's name and email from the ticket description.

### 2. Find and read the corresponding Gmail thread

For each ticket, search Gmail for the thread:

```
gws gmail users threads list --params '{"userId": "me", "q": "label:Intros {person_name}", "maxResults": 5}'
```

Then fetch the full thread:

```
gws gmail users threads get --params '{"userId": "me", "id": "<thread_id>", "format": "full"}'
```

Extract all messages with `From`, `To`, `Cc`, `Date`, `Subject`, and body/snippet. Identify the person's email address from the thread.

### 3. Determine the response type

Analyze the thread to decide which type of response is needed:

**Type A — Standard intro (most common):**
The other person said something like "let me know what time works" or "would love to chat." No specific time was proposed. Use the cal.com scheduling template.

**Type B — Time was proposed:**
The other person suggested a specific time (e.g. "How about Tuesday at 2pm?"). Check Adarsh's Google Calendar for conflicts using the `gws-calendar` skill:

```
gws calendar events list --params '{"calendarId": "primary", "timeMin": "<start>", "timeMax": "<end>", "singleEvents": true, "orderBy": "startTime"}'
```

If the proposed time is free, draft a confirmation and prepare to create a Google Calendar event.
If the proposed time conflicts, suggest 2-3 alternative times that are free.

**Type C — Meeting needs to be scheduled (no cal.com link appropriate):**
The conversation has progressed beyond initial intro and a specific meeting needs to be set up. Check Google Calendar for availability and suggest times.

### 4. Draft the responses

For each email, draft the response and present it to the user clearly:

Format each draft as:

```
---
**To:** {person's name} ({email})
**Subject:** Re: {thread subject}
**Linear ticket:** {PAT-XXX}
**Response type:** {A/B/C}

{draft body}
---
```

**Type A template (default):**

```
Hey {first_name} - great to meet you! Would love to find some time to chat and get to know each other this week.

I usually use cal.com to make scheduling easy - https://cal.com/adarsh-nagesh-x8du5l/30min

Let me know if these times don't work for you.

Looking forward to it!

Best,
Adarsh
```

Adapt the template slightly based on context (e.g. if it's been a while since their message, add "Sorry for the delayed response." after the greeting). Do NOT over-customize — keep it simple and warm.

For Type B/C, draft a contextually appropriate response with specific times or a confirmation.

### 5. Get user approval

After presenting ALL drafts, use the `AskUserQuestion` tool to ask the user what to do. Provide these options:
- "Approve all" — send all emails and create all calendar events
- "Approve [number]" — handle specific drafts only
- "Edit [number]" — modify a draft before sending
- "Skip [number]" — skip specific drafts

**CRITICAL: Do NOT send any email or create any calendar event without explicit user approval via AskUserQuestion. This is a hard requirement.**

### 6. Execute approved actions

For each approved item:

**Email drafts (Type A/B):**
- Send the email as a reply to the existing thread (use the thread ID and reply headers)
- Encode the email as base64 using python3 and send via `gws gmail users messages send`

**Calendar events (Type B confirmation / Type C — calendar-only tickets):**
- Create a Google Calendar event via `gws calendar events insert` with:
  - Title: "Adarsh <> {person's name}"
  - Duration: 30 minutes
  - Timezone: America/New_York
  - Attendees: the person's email
- Some tickets are calendar-only (no email needed) — e.g. when a meeting time was already confirmed via email and just needs a Google Cal event. Handle these by creating the event only.

After completing each action, update the corresponding Linear ticket to "Done" status using `mcp__linear-server__save_issue`.

## Important Notes
- Adarsh's email is adarsh@workwithpathway.com
- The cal.com link is https://cal.com/adarsh-nagesh-x8du5l/30min — always use this exact URL
- NEVER send an email without explicit approval. Present drafts first, wait for the user to approve.
- Keep the tone warm, brief, and professional — not overly formal
- If a ticket doesn't have enough info to find the Gmail thread, flag it and skip
- When checking calendar availability, look at the next 5 business days
