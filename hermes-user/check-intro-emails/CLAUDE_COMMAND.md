# Command: check-intro-emails

Check Gmail threads with the "Intros" label and summarize which ones need a response from Adarsh.

## Arguments
- $ARGUMENTS: Optional. Number of days to look back. Defaults to 7.

## Steps

### 1. Fetch threads with the Intros label

Run the following command via Bash to list threads from the last N days (from $ARGUMENTS, default 7):

```
gws gmail users threads list --params '{"userId": "me", "q": "label:Intros newer_than:{N}d", "maxResults": 50}'
```

Where `{N}` is the number of days from $ARGUMENTS (default 7).

### 2. Fetch full thread details

For each thread returned, fetch the full thread to get all messages:

```
gws gmail users threads get --params '{"userId": "me", "id": "<thread_id>", "format": "full"}'
```

Extract from each message: `From`, `To`, `Cc`, `Date`, `Subject`, and `snippet`.

Use parallel Bash calls to fetch multiple threads at once for speed.

### 3. Analyze each thread

For each thread, determine:
- **Who was intro'd**: The person Adarsh is being introduced to
- **Who sent the last message**: And when
- **Is the ball in Adarsh's court?**: Did the other person ask Adarsh to respond (e.g. "let me know what time works", "would love to chat") and Adarsh hasn't replied yet?
- **Is the ball in the other person's court?**: Did Adarsh send a scheduling link or propose a time and is waiting for a reply?
- **Is it resolved?**: Is a meeting already confirmed, or is the thread clearly concluded?

Key signals:
- If the last message is FROM someone other than Adarsh/Luis and contains a question or request directed at Adarsh → **Needs response**
- If the last message is FROM Adarsh (sending cal link, proposing a time) → **Waiting on the other person**
- If a specific meeting time was confirmed (both parties agreed on a time) → **Needs calendar event** (check Google Cal first)
- If the thread is a Luis-only conversation (Adarsh not directly addressed) → **No action needed**

### 4. Check Google Calendar for confirmed meetings

For any thread where a meeting time was confirmed, check if a Google Calendar event already exists:

```
gws calendar events list --params '{"calendarId": "primary", "timeMin": "<date>T00:00:00Z", "timeMax": "<date>T23:59:59Z", "singleEvents": true, "orderBy": "startTime", "q": "{person_name}"}'
```

- If an event exists with the person's name → move to **No action needed**
- If no event exists → move to **Needs calendar event**

### 5. Present the summary

Organize threads into exactly 4 sections:

**Needs your response:**
- List each thread with the person's name, date of their last message, and what they asked. Note how many days old it is.

**Needs calendar event:**
- List each thread with the person's name, the confirmed date/time, and that no Google Cal event was found.

**Waiting on the other person:**
- List each thread with the person's name, what Adarsh last sent, and when. Note if it's been long enough to warrant a follow-up nudge (3+ days).

**No action needed from you:**
- List each thread with the person's name and a brief reason (e.g. "meeting on calendar", "Luis's thread to follow up on", "already resolved").

End with a **TL;DR** one-liner summarizing the key action items.

### 6. Create Linear tickets for action items

For each thread in the **"Needs your response"** section, create a Linear issue:

- **title**: "Respond to {person's name} intro email"
- **description**: Brief context — who intro'd them, what they asked, how many days old

For each thread in the **"Needs calendar event"** section, create a Linear issue:

- **title**: "Set up Google Cal meeting with {person's name} — {date} {time}"
- **description**: Meeting confirmed via email, the confirmed date/time, the person's email, and that no Google Cal event exists yet
- **team**: `c7caa2cd-a90e-488f-b21d-55ebb3c4c04b` (Pathway AI)
- **labels**: `["Adarsh-email-response"]`
- **state**: `Todo`
- **cycle**: current cycle number (fetch via `mcp__linear-server__list_cycles` with teamId `c7caa2cd-a90e-488f-b21d-55ebb3c4c04b` and type `current`)
- **assignee**: `me`

Do NOT set a project.

Before creating a ticket, check for existing open tickets with the `Adarsh-email-response` label (using `mcp__linear-server__list_issues`) to avoid duplicates. Match by person's name in the title.

After creating, mention the Linear ticket identifier (e.g. PAT-XXX) next to each item in the "Needs your response" and "Needs calendar event" sections.

## Important Notes
- Adarsh's email is adarsh@workwithpathway.com. Luis's email is luis@workwithpathway.com. Both are cofounders at Pathway.
- Intros are typically Luis or an investor introducing Adarsh to someone (a candidate, advisor, investor, etc.).
- The goal is to make sure no intro falls through the cracks.
- Do NOT draft replies. Just identify what needs a response.
- Skip calendar event notifications (accepted/declined) — only analyze actual email conversations.
- Keep the output concise and scannable.
