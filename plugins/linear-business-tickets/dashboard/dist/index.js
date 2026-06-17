(function () {
  "use strict";
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;

  const React = SDK.React;
  const h = React.createElement;

  const STATE_LABELS = ["In Review", "In Progress", "Todo", "Backlog"];

  function api(path, options) {
    return SDK.fetchJSON("/api/plugins/linear-business-tickets" + path, options);
  }

  function formatAge(iso) {
    if (!iso) return "";
    const then = new Date(iso).getTime();
    if (!Number.isFinite(then)) return "";
    const diff = Date.now() - then;
    const mins = Math.max(1, Math.floor(diff / 60000));
    if (mins < 60) return mins + "m ago";
    const hours = Math.floor(mins / 60);
    if (hours < 48) return hours + "h ago";
    return Math.floor(hours / 24) + "d ago";
  }

  function startOfMonday() {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    const day = d.getDay();
    const diff = day === 0 ? -6 : 1 - day;
    d.setDate(d.getDate() + diff);
    return d;
  }

  function isNewThisWeek(issue) {
    if (!issue || !issue.createdAt) return false;
    const created = new Date(issue.createdAt).getTime();
    return Number.isFinite(created) && created >= startOfMonday().getTime();
  }

  function dateLabel(iso) {
    if (!iso) return "no due date";
    const d = new Date(iso + "T00:00:00");
    if (!Number.isFinite(d.getTime())) return "due " + iso;
    return "due " + d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }

  function stateClass(name) {
    return String(name || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "unknown";
  }

  function priorityClass(priority) {
    if (priority === 1) return "urgent";
    if (priority === 2) return "high";
    if (priority === 3) return "medium";
    if (priority === 4) return "low";
    return "none";
  }

  function priorityRank(priority) {
    if (priority === 1) return 0;
    if (priority === 2) return 1;
    if (priority === 3) return 2;
    if (priority === 4) return 3;
    return 4;
  }

  function stateRank(issue) {
    const state = issue && issue.state ? issue.state.name : "";
    const idx = STATE_LABELS.indexOf(state);
    return idx === -1 ? 9 : idx;
  }

  function dueRank(issue) {
    return issue && issue.dueDate ? issue.dueDate : "9999-12-31";
  }

  function categoryLabel(issue) {
    return (issue && issue.project) || "Uncategorized";
  }

  function truncateDescription(text) {
    const value = String(text || "").trim();
    if (!value) return "No description.";
    return value.length > 1800 ? value.slice(0, 1800) + "\n…" : value;
  }

  function assigneeLabel(assignee) {
    const a = assignee || {};
    return a.displayName || a.name || "Unassigned";
  }

  function normalizeText(value) {
    return String(value || "").toLowerCase().trim();
  }

  function issueTeamId(issue) {
    return String((issue && issue.team && issue.team.id) || "");
  }

  function optionSet(options, issue) {
    return (options || {})[issueTeamId(issue)] || { states: [], assignees: [] };
  }

  function openUrl(url) {
    if (url) window.open(url, "_blank", "noopener,noreferrer");
  }

  function sortIssues(issues, sortMode) {
    const copy = (issues || []).slice();
    copy.sort(function (a, b) {
      if (sortMode === "due") {
        const due = dueRank(a).localeCompare(dueRank(b));
        if (due !== 0) return due;
      } else if (sortMode === "created") {
        const ca = new Date(a.createdAt || 0).getTime() || 0;
        const cb = new Date(b.createdAt || 0).getTime() || 0;
        if (cb !== ca) return cb - ca;
      } else if (sortMode === "category") {
        const category = categoryLabel(a).localeCompare(categoryLabel(b));
        if (category !== 0) return category;
      }
      const pr = priorityRank(a.priority) - priorityRank(b.priority);
      if (pr !== 0) return pr;
      const sr = stateRank(a) - stateRank(b);
      if (sr !== 0) return sr;
      return String(a.identifier || "").localeCompare(String(b.identifier || ""));
    });
    return copy;
  }

  function CountPill({ label, value }) {
    return h("span", { className: "lbt-count-pill lbt-state-" + stateClass(label) },
      h("strong", null, value || 0),
      h("span", null, label)
    );
  }

  function AssigneeMarker({ assignee, showName }) {
    const a = assignee || {};
    const label = assigneeLabel(a);
    const marker = a.avatarUrl ? h("span", { className: "lbt-assignee lbt-assignee-avatar", title: label },
      h("img", { src: a.avatarUrl, alt: label, loading: "lazy" })
    ) : h("span", {
      className: "lbt-assignee lbt-assignee-fallback" + (a.unassigned ? " lbt-unassigned" : ""),
      title: label,
      style: { "--lbt-assignee-color": a.color || "#64748b" }
    }, a.initials || "?");

    if (!showName) return marker;
    return h("span", { className: "lbt-assignee-with-name" }, marker, h("span", null, label));
  }

  function matchesFilters(issue, filters) {
    const assignee = issue.assignee || {};
    const state = (issue.state && issue.state.name) || "Unknown";
    const haystack = [
      issue.identifier,
      issue.title,
      issue.description,
      issue.project,
      issue.team && issue.team.name,
      state,
      issue.priorityLabel,
      assigneeLabel(assignee),
      (issue.labels || []).map(function (label) { return label.name; }).join(" ")
    ].join(" ").toLowerCase();
    const query = normalizeText(filters.query);
    if (query && haystack.indexOf(query) === -1) return false;
    if (filters.assigneeId && String(assignee.id || "unassigned") !== filters.assigneeId) return false;
    if (filters.state && state !== filters.state) return false;
    if (filters.category && categoryLabel(issue) !== filters.category) return false;
    if (filters.priority && String(issue.priority || 0) !== filters.priority) return false;
    return true;
  }

  function filteredIssues(issues, filters) {
    return sortIssues((issues || []).filter(function (issue) { return matchesFilters(issue, filters); }), filters.sortMode);
  }

  function filteredTeams(teams, filters) {
    const businessQuery = normalizeText(filters.businessQuery);
    return (teams || []).map(function (team) {
      if (businessQuery && normalizeText(team.name).indexOf(businessQuery) === -1 && normalizeText(team.key).indexOf(businessQuery) === -1) {
        return null;
      }
      const issues = filteredIssues(team.issues || [], filters);
      if (filters.hideEmpty && issues.length === 0) return null;
      return Object.assign({}, team, { issues: issues, activeCount: issues.length, counts: stateCounts(issues), assignees: assigneeCounts(issues) });
    }).filter(Boolean);
  }

  function stateCounts(issues) {
    const counts = { "In Review": 0, "In Progress": 0, Todo: 0, Backlog: 0 };
    (issues || []).forEach(function (issue) {
      const state = (issue.state && issue.state.name) || "Unknown";
      counts[state] = (counts[state] || 0) + 1;
    });
    return counts;
  }

  function assigneeCounts(issues) {
    const byId = {};
    (issues || []).forEach(function (issue) {
      const a = issue.assignee || {};
      const id = String(a.id || "unassigned");
      if (!byId[id]) byId[id] = { assignee: a, activeCount: 0, counts: { "In Review": 0, "In Progress": 0, Todo: 0, Backlog: 0 } };
      byId[id].activeCount += 1;
      const state = (issue.state && issue.state.name) || "Unknown";
      byId[id].counts[state] = (byId[id].counts[state] || 0) + 1;
    });
    return Object.keys(byId).map(function (id) { return byId[id]; }).sort(function (a, b) {
      if ((b.activeCount || 0) !== (a.activeCount || 0)) return (b.activeCount || 0) - (a.activeCount || 0);
      return assigneeLabel(a.assignee).localeCompare(assigneeLabel(b.assignee));
    });
  }

  function filteredWorkload(teams) {
    const byAssignee = {};
    (teams || []).forEach(function (team) {
      (team.issues || []).forEach(function (issue) {
        const a = issue.assignee || {};
        const id = String(a.id || "unassigned");
        if (!byAssignee[id]) byAssignee[id] = { assignee: a, activeCount: 0, teams: {}, byState: {}, byPriority: {} };
        const item = byAssignee[id];
        item.activeCount += 1;
        const state = (issue.state && issue.state.name) || "Unknown";
        item.byState[state] = (item.byState[state] || 0) + 1;
        const priority = issue.priorityLabel || "None";
        item.byPriority[priority] = (item.byPriority[priority] || 0) + 1;
        const teamId = String(team.id || team.name || "unknown");
        if (!item.teams[teamId]) item.teams[teamId] = { id: team.id, name: team.name, key: team.key, activeCount: 0, issues: [] };
        item.teams[teamId].activeCount += 1;
        item.teams[teamId].issues.push(issue);
      });
    });
    return Object.keys(byAssignee).map(function (id) {
      const item = byAssignee[id];
      return Object.assign({}, item, {
        teams: Object.keys(item.teams).map(function (teamId) { return item.teams[teamId]; }).sort(function (a, b) {
          if ((b.activeCount || 0) !== (a.activeCount || 0)) return (b.activeCount || 0) - (a.activeCount || 0);
          return String(a.name || "").localeCompare(String(b.name || ""));
        })
      });
    }).sort(function (a, b) {
      const au = (a.assignee || {}).unassigned ? 1 : 0;
      const bu = (b.assignee || {}).unassigned ? 1 : 0;
      if (au !== bu) return au - bu;
      if ((b.activeCount || 0) !== (a.activeCount || 0)) return (b.activeCount || 0) - (a.activeCount || 0);
      return assigneeLabel(a.assignee).localeCompare(assigneeLabel(b.assignee));
    });
  }

  function IssueControls({ issue, options, onIssueChange, updating }) {
    const opts = optionSet(options, issue);
    const stateName = (issue.state && issue.state.name) || "";
    const currentState = (opts.states || []).find(function (state) { return state.name === stateName; });
    const assignee = issue.assignee || {};
    function update(payload) {
      onIssueChange(issue, payload);
    }
    return h("div", { className: "lbt-ticket-controls" },
      h("label", null, h("span", null, "Status"), h("select", {
        value: currentState ? currentState.id : "",
        disabled: updating,
        onChange: function (event) { if (event.target.value) update({ stateId: event.target.value }); }
      },
        h("option", { value: "" }, stateName || "State"),
        (opts.states || []).map(function (state) { return h("option", { key: state.id, value: state.id }, state.name); })
      )),
      h("label", null, h("span", null, "Owner"), h("select", {
        value: assignee.unassigned ? "unassigned" : String(assignee.id || "unassigned"),
        disabled: updating,
        onChange: function (event) { update({ assigneeId: event.target.value === "unassigned" ? null : event.target.value }); }
      },
        h("option", { value: "unassigned" }, "Unassigned"),
        (opts.assignees || []).map(function (person) { return h("option", { key: person.id, value: person.id }, assigneeLabel(person)); })
      ))
    );
  }

  function TicketRow({ issue, options, onIssueChange, updating, expanded, onToggleExpanded }) {
    const state = (issue.state && issue.state.name) || "Unknown";
    const priority = issue.priorityLabel || "None";
    const secondary = [];
    if (issue.dueDate) secondary.push(dateLabel(issue.dueDate));
    const age = formatAge(issue.updatedAt);
    if (age) secondary.push("updated " + age);
    if (isNewThisWeek(issue)) secondary.push("new this week");
    const labels = (issue.labels || []).slice(0, 3);
    const category = categoryLabel(issue);

    return h("div", { className: "lbt-ticket lbt-ticket-priority-" + priorityClass(issue.priority) + (expanded ? " lbt-ticket-expanded" : "") + (isNewThisWeek(issue) ? " lbt-ticket-new" : "") },
      h("div", { className: "lbt-ticket-main" },
        h(AssigneeMarker, { assignee: issue.assignee }),
        h("div", { className: "lbt-ticket-copy" },
          h("div", { className: "lbt-ticket-title-line" },
            h("button", { className: "lbt-link-button", onClick: function () { openUrl(issue.url); } },
              h("span", { className: "lbt-id" }, issue.identifier || "—"),
              h("span", { className: "lbt-title" }, issue.title || "Untitled ticket")
            )
          ),
          h("div", { className: "lbt-ticket-subline" },
            h("span", { className: "lbt-category-chip" }, category),
            secondary.map(function (item, idx) { return h("span", { key: item + idx }, item); }),
            labels.map(function (label) {
              return h("span", { key: label.name, className: "lbt-label", style: { "--lbt-label-color": label.color || "#64748b" } }, label.name);
            })
          )
        ),
        h("div", { className: "lbt-ticket-badges" },
          h("span", { className: "lbt-priority lbt-priority-" + priorityClass(issue.priority) }, priority),
          h("span", { className: "lbt-state-badge lbt-state-" + stateClass(state) }, state),
          h("button", { className: "lbt-expand-button", onClick: function () { if (onToggleExpanded) onToggleExpanded(issue.id); } }, expanded ? "Hide" : "Details")
        )
      ),
      expanded ? h("div", { className: "lbt-ticket-description" },
        h("div", { className: "lbt-description-head" }, h("strong", null, category), h("button", { onClick: function () { openUrl(issue.url); } }, "Open in Linear")),
        h("pre", null, truncateDescription(issue.description))
      ) : null,
      h(IssueControls, { issue: issue, options: options, onIssueChange: onIssueChange, updating: updating })
    );
  }

  function PeopleStrip({ assignees }) {
    const people = (assignees || []).slice(0, 8);
    if (!people.length) return null;
    return h("div", { className: "lbt-people-strip" }, people.map(function (item) {
      return h("span", { className: "lbt-person-chip", key: (item.assignee || {}).id || assigneeLabel(item.assignee) },
        h(AssigneeMarker, { assignee: item.assignee }),
        h("span", null, assigneeLabel(item.assignee)),
        h("strong", null, item.activeCount || 0)
      );
    }));
  }

  function TeamCard({ team, options, onIssueChange, updating, limit, expandedTickets, onToggleExpanded }) {
    const counts = team.counts || {};
    const issues = team.issues || [];
    const cap = limit || 30;
    return h("section", { className: "lbt-team-card" },
      h("header", { className: "lbt-team-head" },
        h("div", null,
          h("div", { className: "lbt-team-kicker" }, "BUSINESS TEAM"),
          h("h2", null, team.name || "Unnamed team")
        ),
        h("div", { className: "lbt-team-total" },
          h("strong", null, team.activeCount || 0),
          h("span", null, "pending")
        )
      ),
      h("div", { className: "lbt-counts" }, STATE_LABELS.map(function (label) {
        return h(CountPill, { key: label, label: label, value: counts[label] });
      })),
      h(PeopleStrip, { assignees: team.assignees || [] }),
      issues.length ? h("p", { className: "lbt-business-statement" }, businessStatement(team)) : null,
      issues.length ? h("div", { className: "lbt-ticket-list" }, issues.slice(0, cap).map(function (issue) {
        return h(TicketRow, { key: issue.id || issue.identifier, issue: issue, options: options, onIssueChange: onIssueChange, updating: updating === issue.id, expanded: !!(expandedTickets && expandedTickets[issue.id]), onToggleExpanded: onToggleExpanded });
      }).concat(issues.length > cap ? [h("div", { key: "more", className: "lbt-more lbt-more-block" }, "+" + (issues.length - cap) + " more — narrow by owner, status, business, or due date.")] : [])) : h("div", { className: "lbt-empty" }, "No tickets match this filter. Clean pass.")
    );
  }

  function PersonCard({ person }) {
    const a = person.assignee || {};
    const teams = person.teams || [];
    return h("section", { className: "lbt-person-card" + (a.unassigned ? " lbt-person-unassigned" : "") },
      h("header", { className: "lbt-person-head" },
        h(AssigneeMarker, { assignee: a, showName: true }),
        h("div", { className: "lbt-person-total" }, h("strong", null, person.activeCount || 0), h("span", null, "pending"))
      ),
      h("div", { className: "lbt-counts lbt-counts-tight" }, STATE_LABELS.map(function (label) {
        return h(CountPill, { key: label, label: label, value: (person.byState || {})[label] || 0 });
      })),
      h("div", { className: "lbt-person-businesses" }, teams.map(function (team) {
        return h("div", { className: "lbt-person-business", key: team.id || team.name },
          h("div", { className: "lbt-person-business-head" },
            h("span", null, team.name || "Unnamed business"),
            h("strong", null, team.activeCount || 0)
          ),
          h("div", { className: "lbt-mini-ticket-list" }, sortIssues(team.issues || [], "due").slice(0, 6).map(function (issue) {
            return h("button", { key: issue.id || issue.identifier, className: "lbt-mini-ticket", onClick: function () { openUrl(issue.url); } },
              h("span", { className: "lbt-id" }, issue.identifier || "—"),
              h("span", { className: "lbt-title" }, issue.title || "Untitled ticket"),
              h("span", { className: "lbt-mini-due" }, issue.dueDate || "no due")
            );
          })),
          (team.issues || []).length > 6 ? h("div", { className: "lbt-more" }, "+" + ((team.issues || []).length - 6) + " more") : null
        );
      }))
    );
  }

  function Filters({ filters, setFilters, assignees, categories, totals }) {
    function update(key, value) {
      setFilters(Object.assign({}, filters, { [key]: value }));
    }
    return h("section", { className: "lbt-controls" },
      h("div", { className: "lbt-view-toggle", role: "tablist" },
        h("button", { className: filters.page === "monday" ? "active" : "", onClick: function () { update("page", "monday"); } }, "Monday review"),
        h("button", { className: filters.page === "business" ? "active" : "", onClick: function () { update("page", "business"); } }, "By business"),
        h("button", { className: filters.page === "person" ? "active" : "", onClick: function () { update("page", "person"); } }, "By person")
      ),
      h("label", null, h("span", null, "Person"), h("select", { value: filters.assigneeId, onChange: function (event) { update("assigneeId", event.target.value); } },
        h("option", { value: "" }, "All people"),
        (assignees || []).map(function (assignee) {
          const id = String(assignee.id || "unassigned");
          return h("option", { key: id, value: id }, assigneeLabel(assignee));
        })
      )),
      h("label", null, h("span", null, "Status"), h("select", { value: filters.state, onChange: function (event) { update("state", event.target.value); } },
        h("option", { value: "" }, "All active states"),
        STATE_LABELS.map(function (state) { return h("option", { key: state, value: state }, state); })
      )),
      h("label", null, h("span", null, "Category"), h("select", { value: filters.category, onChange: function (event) { update("category", event.target.value); } },
        h("option", { value: "" }, "All categories"),
        (categories || []).map(function (category) { return h("option", { key: category.name, value: category.name }, category.name + " (" + category.activeCount + ")"); })
      )),
      h("label", null, h("span", null, "Business"), h("input", { value: filters.businessQuery, onChange: function (event) { update("businessQuery", event.target.value); }, placeholder: "Search business/team" })),
      h("label", null, h("span", null, "Ticket"), h("input", { value: filters.query, onChange: function (event) { update("query", event.target.value); }, placeholder: "Search title, ID, label" })),
      h("label", null, h("span", null, "Sort"), h("select", { value: filters.sortMode, onChange: function (event) { update("sortMode", event.target.value); } },
        h("option", { value: "priority" }, "Priority"),
        h("option", { value: "category" }, "Category"),
        h("option", { value: "due" }, "Due date"),
        h("option", { value: "created" }, "Newest")
      )),
      h("label", { className: "lbt-check" }, h("input", { type: "checkbox", checked: filters.hideEmpty, onChange: function (event) { update("hideEmpty", event.target.checked); } }), h("span", null, "Hide empty")),
      h("div", { className: "lbt-filter-total" }, h("strong", null, totals.filteredTickets), h("span", null, "shown"))
    );
  }

  function teamSubsetWithIssues(teams, predicate) {
    return (teams || []).map(function (team) {
      const issues = (team.issues || []).filter(predicate);
      if (!issues.length) return null;
      return Object.assign({}, team, { issues: sortIssues(issues, "priority"), activeCount: issues.length, counts: stateCounts(issues), assignees: assigneeCounts(issues) });
    }).filter(Boolean);
  }


  function mondayBriefing(teams) {
    const all = [];
    (teams || []).forEach(function (team) {
      (team.issues || []).forEach(function (issue) { all.push(Object.assign({}, issue, { businessName: team.name })); });
    });
    const newTickets = all.filter(isNewThisWeek);
    const unassigned = all.filter(function (issue) { return (issue.assignee || {}).unassigned; });
    const dueSorted = sortIssues(all.filter(function (issue) { return issue.dueDate; }), "due").slice(0, 5);
    const ownerCounts = {};
    all.forEach(function (issue) {
      const owner = assigneeLabel(issue.assignee);
      ownerCounts[owner] = (ownerCounts[owner] || 0) + 1;
    });
    const busiestOwners = Object.keys(ownerCounts).sort(function (a, b) { return ownerCounts[b] - ownerCounts[a] || a.localeCompare(b); }).slice(0, 4);
    const statement = newTickets.length
      ? "Patricia created or surfaced " + newTickets.length + " new business ticket" + (newTickets.length === 1 ? "" : "s") + " this week. First pass: confirm owner, status, and due date."
      : "No new business tickets since Monday. Use this pass to clear stale pending work and unassigned ownership.";
    return { all: all, newTickets: newTickets, unassigned: unassigned, dueSoon: dueSorted, busiestOwners: busiestOwners, ownerCounts: ownerCounts, statement: statement };
  }

  function businessStatement(team) {
    const issues = team.issues || [];
    const newCount = issues.filter(isNewThisWeek).length;
    const unassigned = issues.filter(function (issue) { return (issue.assignee || {}).unassigned; }).length;
    const due = sortIssues(issues.filter(function (issue) { return issue.dueDate; }), "due")[0];
    const counts = stateCounts(issues);
    const activeLane = STATE_LABELS.map(function (label) { return { label: label, count: counts[label] || 0 }; }).sort(function (a, b) { return b.count - a.count; })[0];
    const bits = [];
    bits.push((team.name || "This business") + " has " + issues.length + " pending.");
    if (newCount) bits.push(newCount + " new this week.");
    if (due) bits.push("Next due: " + (due.identifier || "ticket") + " on " + due.dueDate + ".");
    if (unassigned) bits.push(unassigned + " unassigned — fix owner first.");
    if (activeLane && activeLane.count) bits.push("Largest lane: " + activeLane.label + ".");
    return bits.join(" ");
  }

  function MondayBriefing({ teams }) {
    const briefing = mondayBriefing(teams);
    return h("section", { className: "lbt-briefing" },
      h("div", { className: "lbt-briefing-main" },
        h("div", { className: "lbt-eyebrow" }, "BRIEFING"),
        h("h2", null, "Patricia Monday statement"),
        h("p", { className: "lbt-statement" }, briefing.statement),
        h("div", { className: "lbt-brief-grid" },
          h("div", { className: "lbt-brief-box" }, h("strong", null, briefing.newTickets.length), h("span", null, "new tickets")),
          h("div", { className: "lbt-brief-box" }, h("strong", null, briefing.all.length), h("span", null, "pending")),
          h("div", { className: "lbt-brief-box" }, h("strong", null, briefing.unassigned.length), h("span", null, "unassigned")),
          h("div", { className: "lbt-brief-box" }, h("strong", null, teams.length), h("span", null, "businesses"))
        )
      ),
      h("div", { className: "lbt-briefing-side" },
        h("div", { className: "lbt-brief-list" },
          h("h3", null, "Due next"),
          briefing.dueSoon.length ? briefing.dueSoon.map(function (issue) {
            return h("button", { key: issue.id, onClick: function () { openUrl(issue.url); } },
              h("span", { className: "lbt-id" }, issue.identifier || "—"),
              h("span", null, issue.businessName || "Business"),
              h("strong", null, issue.dueDate || "no due")
            );
          }) : h("p", null, "No due dates on filtered tickets.")
        ),
        h("div", { className: "lbt-brief-list" },
          h("h3", null, "Owner load"),
          briefing.busiestOwners.length ? briefing.busiestOwners.map(function (owner) {
            return h("div", { key: owner }, h("span", null, owner), h("strong", null, briefing.ownerCounts[owner]));
          }) : h("p", null, "No owners on filtered tickets.")
        )
      )
    );
  }

  function MondayReview({ teams, options, onIssueChange, updating, expandedTickets, onToggleExpanded }) {
    const newTeams = teamSubsetWithIssues(teams, isNewThisWeek);
    const newCount = newTeams.reduce(function (sum, team) { return sum + (team.issues || []).length; }, 0);
    const pendingCount = teams.reduce(function (sum, team) { return sum + (team.issues || []).length; }, 0);
    return h("div", { className: "lbt-monday" },
      h("section", { className: "lbt-guide" },
        h("div", { className: "lbt-eyebrow" }, "MONDAY MORNING GUIDE"),
        h("h2", null, "Review what Patricia created, then clean the board."),
        h("ol", null,
          h("li", null, "Start with New tickets. Confirm every ticket is assigned to the right owner and in the right status."),
          h("li", null, "Use the inline Owner and Status controls. No Slack archaeology. Fix the board here."),
          h("li", null, "Then scan Pending by business, sorted by due date when needed, and open Linear only for detail work.")
        )
      ),
      h(MondayBriefing, { teams: teams }),
      h("section", { className: "lbt-section-head" },
        h("div", null, h("div", { className: "lbt-eyebrow" }, "NEW TICKETS"), h("h2", null, "Made this week")),
        h("div", { className: "lbt-section-count" }, h("strong", null, newCount), h("span", null, "new"))
      ),
      newTeams.length ? h("div", { className: "lbt-stack" }, newTeams.map(function (team) {
        return h(TeamCard, { key: "new-" + (team.id || team.name), team: team, options: options, onIssueChange: onIssueChange, updating: updating, limit: 20, expandedTickets: expandedTickets, onToggleExpanded: onToggleExpanded });
      })) : h("div", { className: "lbt-empty" }, "No new business tickets since Monday. Stunning."),
      h("section", { className: "lbt-section-head lbt-section-gap" },
        h("div", null, h("div", { className: "lbt-eyebrow" }, "PENDING"), h("h2", null, "Current board by business")),
        h("div", { className: "lbt-section-count" }, h("strong", null, pendingCount), h("span", null, "pending"))
      ),
      teams.length ? h("div", { className: "lbt-stack" }, teams.map(function (team) {
        return h(TeamCard, { key: "pending-" + (team.id || team.name), team: team, options: options, onIssueChange: onIssueChange, updating: updating, limit: 18, expandedTickets: expandedTickets, onToggleExpanded: onToggleExpanded });
      })) : h("div", { className: "lbt-empty" }, "No pending tickets match this filter.")
    );
  }

  function Skeleton() {
    return h("div", { className: "lbt-stack" }, [0, 1, 2].map(function (i) {
      return h("div", { key: i, className: "lbt-team-card lbt-skeleton" },
        h("div", { className: "lbt-skel-line wide" }),
        h("div", { className: "lbt-skel-line" }),
        h("div", { className: "lbt-skel-line short" })
      );
    }));
  }

  function replaceIssueInData(data, updatedIssue) {
    if (!data || !updatedIssue) return data;
    return Object.assign({}, data, {
      teams: (data.teams || []).map(function (team) {
        return Object.assign({}, team, {
          issues: (team.issues || []).map(function (issue) {
            return issue.id === updatedIssue.id ? updatedIssue : issue;
          })
        });
      })
    });
  }

  function LinearBusinessTicketsPage() {
    const [data, setData] = React.useState(null);
    const [error, setError] = React.useState(null);
    const [loading, setLoading] = React.useState(true);
    const [refreshing, setRefreshing] = React.useState(false);
    const [updating, setUpdating] = React.useState(null);
    const [expandedTickets, setExpandedTickets] = React.useState({});
    const [filters, setFilters] = React.useState({ page: "monday", assigneeId: "", state: "", category: "", priority: "", businessQuery: "", query: "", hideEmpty: true, sortMode: "priority" });

    function load(force) {
      if (force) setRefreshing(true); else setLoading(true);
      api("/tickets" + (force ? "?refresh=true" : "")).then(function (payload) {
        setData(payload);
        setError(payload.ok === false && payload.error ? payload.error : null);
      }).catch(function (err) {
        setError(String((err && err.message) || err));
      }).finally(function () {
        setLoading(false);
        setRefreshing(false);
      });
    }

    function toggleExpanded(issueId) {
      setExpandedTickets(function (current) {
        const next = Object.assign({}, current);
        if (next[issueId]) delete next[issueId]; else next[issueId] = true;
        return next;
      });
    }

    function updateIssue(issue, payload) {
      setUpdating(issue.id);
      api("/issue/" + encodeURIComponent(issue.id), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      }).then(function (result) {
        if (!result || result.ok === false) throw new Error((result && result.error) || "Linear update failed");
        setData(function (current) { return replaceIssueInData(current, result.issue); });
        load(true);
      }).catch(function (err) {
        setError(String((err && err.message) || err));
      }).finally(function () {
        setUpdating(null);
      });
    }

    React.useEffect(function () {
      load(false);
      const id = setInterval(function () { load(false); }, 30000);
      return function () { clearInterval(id); };
    }, []);

    const summary = (data && data.summary) || { teams: 0, activeTickets: 0, assignees: 0, unassignedTickets: 0 };
    const teams = (data && data.teams) || [];
    const shownTeams = filteredTeams(teams, filters);
    const people = filteredWorkload(shownTeams);
    const filteredTickets = shownTeams.reduce(function (sum, team) { return sum + ((team.issues || []).length); }, 0);
    const cache = (data && data.cache) || {};
    const options = (data && data.options) || {};
    const categories = (data && data.categories) || [];
    const cacheText = cache.status ? ("cache: " + cache.status) : "cache: —";
    const checked = data && data.checked_at ? new Date(data.checked_at * 1000).toLocaleTimeString() : "—";

    return h("main", { className: "lbt-shell" },
      h("section", { className: "lbt-hero" },
        h("div", { className: "lbt-hero-copy" },
          h("div", { className: "lbt-eyebrow" }, "LINEAR OPS"),
          h("h1", null, "Monday Task Review"),
          h("p", null, "Business-only Linear queue for Patricia. Pathway AI/internal tickets are hidden. Review new work, then clean assignment, status, and due-date order directly here.")
        ),
        h("div", { className: "lbt-actions" },
          h("button", { className: "lbt-button lbt-button-hot", onClick: function () { load(true); }, disabled: refreshing }, refreshing ? "Refreshing..." : "Refresh Linear"),
          h("span", { className: "lbt-cache" }, cacheText + " · checked " + checked)
        ),
        h("div", { className: "lbt-scoreboard" },
          h("div", { className: "lbt-score" }, h("strong", null, summary.activeTickets), h("span", null, "pending tickets")),
          h("div", { className: "lbt-score" }, h("strong", null, summary.teams), h("span", null, "businesses")),
          h("div", { className: "lbt-score" }, h("strong", null, summary.assignees), h("span", null, "people")),
          h("div", { className: "lbt-score lbt-score-warn" }, h("strong", null, summary.unassignedTickets || 0), h("span", null, "unassigned"))
        )
      ),
      error ? h("div", { className: "lbt-error" }, "Linear plugin is shouting: " + error) : null,
      h(Filters, { filters: filters, setFilters: setFilters, assignees: (data && data.assignees) || [], categories: categories, totals: { filteredTickets: filteredTickets } }),
      loading && !data ? h(Skeleton) : (filters.page === "monday"
        ? h(MondayReview, { teams: shownTeams, options: options, onIssueChange: updateIssue, updating: updating, expandedTickets: expandedTickets, onToggleExpanded: toggleExpanded })
        : filters.page === "person"
          ? h("div", { className: "lbt-person-grid" }, people.length ? people.map(function (person) {
              return h(PersonCard, { key: (person.assignee || {}).id || assigneeLabel(person.assignee), person: person });
            }) : h("div", { className: "lbt-empty" }, "No person has matching pending tickets."))
          : h("div", { className: "lbt-stack" }, shownTeams.length ? shownTeams.map(function (team) {
              return h(TeamCard, { key: team.id || team.name, team: team, options: options, onIssueChange: updateIssue, updating: updating, expandedTickets: expandedTickets, onToggleExpanded: toggleExpanded });
            }) : h("div", { className: "lbt-empty" }, "No business has matching pending tickets."))
      ),
      h("footer", { className: "lbt-footer" }, "Business grouping is Linear team. Pathway AI/internal team is excluded. Status/owner edits write directly to Linear.")
    );
  }

  window.__HERMES_PLUGINS__.register("linear-business-tickets", LinearBusinessTicketsPage);
})();
