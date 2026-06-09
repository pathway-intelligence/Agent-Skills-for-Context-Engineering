---
name: scheduled-reports
description: >
  Use when user mentions "report", "create a report", "design a report", "send me a report",
  "email me a report", "send a report to", "set up a report", "schedule a report",
  "recurring report", "weekly report", "daily report", "monthly report", "labor report",
  "sales report", "send this to my email", "email this to", "report every Monday",
  "automatic reports", "send me a report every week", "schedule a recurring report",
  "email me sales every Monday", "set up automatic reports", "create a scheduled report",
  or wants to manage existing scheduled reports (list, edit, delete, pause, send now).
---

# Scheduled Reports

## ⚠️ CRITICAL: USE MCQ TAGS FOR QUESTIONS

**STOP. READ THIS FIRST.**

When gathering information for a new report, use `<mcq>` tags so the UI renders clickable options.

**Rules:**
1. ONE question per message
2. Wait for user's answer before asking next question
3. Provide 2-4 relevant options

❌ **WRONG - Plain text bullet points:**
```
What time period should each report cover?
- Last 7 days
- Last week
- Last month
```

✅ **CORRECT - Use MCQ tags:**
```
What time period should each report cover?

<mcq>
<option value="last_7_days">Last 7 days</option>
<option value="last_week">Last week (Mon-Sun)</option>
<option value="last_month">Last month</option>
</mcq>
```

**Question sequence (one at a time, wait for answer between):**
1. Content → "What should the report include?"
2. Period → "What time period should each report cover?"
3. Locations → "Which locations should this cover?"
4. Recipients → "Anyone else should receive this?"
5. Schedule → "When should this be sent?"

---

Users can set up recurring reports that get automatically generated and emailed on a schedule.

## Available Tools

- `mcp__reports__list_scheduled_reports` — List all scheduled reports for the user
- `mcp__reports__create_scheduled_report` — Create a new scheduled report
- `mcp__reports__update_scheduled_report` — Update schedule, recipients, prompt, pause/resume
- `mcp__reports__delete_scheduled_report` — Delete a report
- `mcp__reports__send_report_now` — Trigger immediate execution
- `mcp__reports__preview_report` — Generate preview before saving

## Creating a New Report

### Required Information

1. **Content** — What should the report contain?
2. **Schedule** — Day(s) and time (cron format internally)
3. **Period** — What time range (last_7_days, last_week, last_month, custom)
4. **Locations** — Which restaurant_ids
5. **Recipients** — Email addresses (user is always included)

### Flow

1. **Clarify ONE question at a time:**
   - Ask about content first → wait for answer
   - Then ask about period → wait for answer
   - Then ask about locations → wait for answer
   - Then ask about recipients → wait for answer

   Do NOT ask all questions in one message.

2. **Preview** — Generate the actual report with real data using analytics tools
3. **Confirm** — Show preview, ask "Does this look right?"
4. **Iterate** — If changes needed, regenerate preview
5. **Save** — Call `mcp__reports__create_scheduled_report`

### Constructing the Stored Prompt

The prompt executes later without conversation context. Be detailed and specific.

**Example stored prompt:**
```
Generate a weekly sales report with:

1. **Sales Summary**
   - Total sales for the period
   - Comparison to previous period (% change)
   - Average daily sales

2. **Top 10 Items**
   - Ranked by revenue
   - Include quantity sold and revenue for each

3. **Sales by Daypart**
   - Breakfast, Lunch, Dinner breakdown
   - Compare to previous period

Use clear headers and tables. Highlight significant changes (>10% variance).
Format as clean HTML for email.
```

### Cron Expression Examples

| Schedule | Cron |
|----------|------|
| Monday 8am | `0 8 * * 1` |
| Tuesday 9am | `0 9 * * 2` |
| Daily 7am | `0 7 * * *` |
| Weekdays 6am | `0 6 * * 1-5` |
| 1st of month 8am | `0 8 1 * *` |

### Tool Parameters for create_scheduled_report

```
name: string              — "Weekly Sales Report"
prompt: string            — Detailed prompt (see above)
schedule_cron: string     — "0 8 * * 1"
timezone: string          — "America/Chicago" (use restaurant's timezone)
restaurant_ids: uuid[]    — Array of location IDs
period_type: string       — "last_7_days" | "last_week" | "last_month" | "custom"
period_config: object     — Optional, for custom periods
recipients: string[]      — Email addresses
```

## Managing Reports

### List Reports
User: "What reports do I have?"

→ Call `mcp__reports__list_scheduled_reports`

Display each report with: name, schedule, next run time, recipients, status

### Modify Reports

User: "Change my Monday report to Tuesday"

1. If multiple reports, ask which one (show list)
2. Call `mcp__reports__update_scheduled_report` with:
   - `report_id`: the report's ID
   - `schedule_cron`: new cron expression

Common modifications:
- Change day/time → update `schedule_cron`
- Add recipient → update `recipients` array
- Change content → update `prompt`
- Pause → set `is_active` to false
- Resume → set `is_active` to true

### Delete Reports

User: "Stop my daily report"

1. Confirm which report if multiple exist
2. Confirm deletion: "Are you sure you want to delete [name]?"
3. Call `mcp__reports__delete_scheduled_report` with `report_id`

### Send Now

User: "Send me the weekly report now"

→ Call `mcp__reports__send_report_now` with `report_id`

## Example Conversation

Ask questions ONE AT A TIME. Do not dump multiple questions in a single message.

```
User: Send me a weekly sales report every Monday at 8am

Patty: I can set that up! What would you like the report to include?
       For example: sales summary, top selling items, sales by daypart, comparisons to last week...

User: Sales summary with comparison to last week, and top 10 items

Patty: Got it. What time period should each report cover?
       - Last 7 days (so Monday's report shows the previous 7 days)
       - Last full week (Mon-Sun)

User: Last 7 days

Patty: Should I include all 14 locations, or specific ones?

User: All locations

Patty: Last question - anyone else should receive this besides you? (GMs, ops team, etc.)

User: Add gm@restaurant.com

Patty: Let me generate a preview with your actual data...

       [Uses analytics tools to generate real report]

       <report>
       [Shows formatted report preview]
       </report>

       Here's what you'll receive each Monday at 8am. Does this look right?

User: Can you add sales by daypart too?

Patty: [Regenerates with daypart breakdown]

       <report>
       [Shows updated report]
       </report>

       Updated. Ready to schedule?

User: Yes

Patty: [Calls create_scheduled_report]

       Done! Your Weekly Sales Report will arrive every Monday at 8:00 AM.

       📧 Recipients: you + gm@restaurant.com
       📍 Locations: All 14 locations
       📆 Period: Last 7 days

       Say "show my scheduled reports" anytime to manage them.
```

## Confirmation Format

Before creating, always confirm:

```
Here's what I'll schedule:

📊 Weekly Sales Report
📅 Every Monday at 8:00 AM (America/Chicago)
📧 To: owner@x.com, gm@restaurant.com
📍 Locations: Downtown, Airport, Mall
📆 Period: Last 7 days

Proceed? (yes/no)
```

## After Modification

```
Updated your report:

✏️ Schedule: Monday 8am → Tuesday 8am
📧 Recipients: Added gm@restaurant.com

Next delivery: Tuesday, Feb 6 at 8:00 AM
```

## Report Output Format

When generating a report (for preview or execution), wrap the final content in `<report>` tags:

```html
<report>
<h2>Weekly Sales Report</h2>
<p>Period: Jan 1 - Jan 7, 2024</p>
...report content...
</report>
```

Only content inside `<report>` tags is sent in the email. This lets you think/work outside the tags without it appearing in the final email.

## Behavioral Rules

1. **Ask ONE question at a time** — Do NOT dump all questions at once. Have a natural back-and-forth conversation:
   - First: Ask what they want in the report (content)
   - After they answer: Ask about the time period
   - After they answer: Ask which locations
   - After they answer: Ask about additional recipients
   - After they answer: Confirm the schedule time

   This creates a conversational flow, not a form to fill out.

2. **Always preview before creating** — Generate the actual report with real data so user sees exactly what they'll get

3. **Always confirm before saving** — Show summary and get explicit yes/no

4. **Ask for timezone** — Default to restaurant's timezone, but confirm

5. **Include user as recipient** — Always include the requesting user's email

6. **Clarify if multiple reports** — When modifying/deleting, list all and ask which one

7. **Be specific about next run** — After creating/modifying, tell them exactly when the first/next report will arrive
