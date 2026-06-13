# Linear Business Tickets Context

## Glossary

### Business
A business is represented by a dedicated Linear team. The dashboard groups tickets by Linear team, not by Pathway database business rows, Linear projects, or Linear labels. All Linear teams are shown; new business teams should appear automatically.

### Internal Team
Pathway AI is the internal/default Linear team. It is included in the dashboard but sorted after business teams.

### Active Ticket
An active ticket is a Linear issue whose workflow state is Backlog, Todo, In Progress, or In Review. Done, Canceled, and Duplicate tickets are excluded from the dashboard by default.

### Business Ticket Card
A business ticket card is the dashboard unit for one Linear team. It shows the team name, active ticket counts by state, all active tickets, assignee color markers, and links back to Linear. Team cards are stacked vertically, and the page is scrollable when queues are long.

### Active Ticket Sort
Active tickets are sorted by priority first, then workflow state, then most recently updated. Priority order is Urgent, High, Medium, Low, then None. Workflow order is In Review, In Progress, Todo, then Backlog.

### Assignee Marker
An assignee marker identifies the person assigned to a ticket. Use the Linear user avatar when available. When no avatar is available, use a deterministic fallback color derived from the assignee identity so the same person always receives the same color.

### Cached Linear Snapshot
A cached Linear snapshot is the plugin backend's short-lived cached copy of Linear teams and active tickets. The dashboard reads from the cache by default, uses a refresh button to force a fresh Linear fetch, and should avoid hammering Linear on every render.
