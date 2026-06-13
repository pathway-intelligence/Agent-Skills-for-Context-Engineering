(function () {
  "use strict";
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;

  const React = SDK.React;
  const h = React.createElement;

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

  function openUrl(url) {
    if (url) window.open(url, "_blank", "noopener,noreferrer");
  }

  function AssigneeMarker({ assignee }) {
    const a = assignee || {};
    const label = a.displayName || a.name || "Unassigned";
    if (a.avatarUrl) {
      return h("span", { className: "lbt-assignee lbt-assignee-avatar", title: label },
        h("img", { src: a.avatarUrl, alt: label, loading: "lazy" })
      );
    }
    return h("span", {
      className: "lbt-assignee lbt-assignee-fallback" + (a.unassigned ? " lbt-unassigned" : ""),
      title: label,
      style: { "--lbt-assignee-color": a.color || "#64748b" }
    }, a.initials || "?");
  }

  function CountPill({ label, value }) {
    return h("span", { className: "lbt-count-pill lbt-state-" + stateClass(label) },
      h("strong", null, value || 0),
      h("span", null, label)
    );
  }

  function TicketRow({ issue }) {
    const state = (issue.state && issue.state.name) || "Unknown";
    const priority = issue.priorityLabel || "None";
    const secondary = [];
    if (issue.project) secondary.push(issue.project);
    if (issue.dueDate) secondary.push("due " + issue.dueDate);
    const age = formatAge(issue.updatedAt);
    if (age) secondary.push("updated " + age);
    const labels = (issue.labels || []).slice(0, 3);

    return h("button", { className: "lbt-ticket", onClick: function () { openUrl(issue.url); } },
      h("div", { className: "lbt-ticket-main" },
        h(AssigneeMarker, { assignee: issue.assignee }),
        h("div", { className: "lbt-ticket-copy" },
          h("div", { className: "lbt-ticket-title-line" },
            h("span", { className: "lbt-id" }, issue.identifier || "—"),
            h("span", { className: "lbt-title" }, issue.title || "Untitled ticket")
          ),
          h("div", { className: "lbt-ticket-subline" },
            secondary.map(function (item, idx) { return h("span", { key: item + idx }, item); }),
            labels.map(function (label) {
              return h("span", { key: label.name, className: "lbt-label", style: { "--lbt-label-color": label.color || "#64748b" } }, label.name);
            })
          )
        ),
        h("div", { className: "lbt-ticket-badges" },
          h("span", { className: "lbt-priority lbt-priority-" + priorityClass(issue.priority) }, priority),
          h("span", { className: "lbt-state-badge lbt-state-" + stateClass(state) }, state)
        )
      )
    );
  }

  function TeamCard({ team }) {
    const counts = team.counts || {};
    const issues = team.issues || [];
    return h("section", { className: "lbt-team-card" + (team.internal ? " lbt-internal" : "") },
      h("header", { className: "lbt-team-head" },
        h("div", null,
          h("div", { className: "lbt-team-kicker" }, team.internal ? "INTERNAL TEAM" : "BUSINESS TEAM"),
          h("h2", null, team.name || "Unnamed team")
        ),
        h("div", { className: "lbt-team-total" },
          h("strong", null, team.activeCount || 0),
          h("span", null, "active")
        )
      ),
      h("div", { className: "lbt-counts" },
        h(CountPill, { label: "In Review", value: counts["In Review"] }),
        h(CountPill, { label: "In Progress", value: counts["In Progress"] }),
        h(CountPill, { label: "Todo", value: counts.Todo }),
        h(CountPill, { label: "Backlog", value: counts.Backlog })
      ),
      issues.length ? h("div", { className: "lbt-ticket-list" }, issues.map(function (issue) {
        return h(TicketRow, { key: issue.id || issue.identifier, issue: issue });
      })) : h("div", { className: "lbt-empty" }, "No active tickets. Clean pass. Gorgeous.")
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

  function LinearBusinessTicketsPage() {
    const [data, setData] = React.useState(null);
    const [error, setError] = React.useState(null);
    const [loading, setLoading] = React.useState(true);
    const [refreshing, setRefreshing] = React.useState(false);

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

    React.useEffect(function () {
      load(false);
      const id = setInterval(function () { load(false); }, 30000);
      return function () { clearInterval(id); };
    }, []);

    const summary = (data && data.summary) || { teams: 0, activeTickets: 0, assignees: 0 };
    const teams = (data && data.teams) || [];
    const cache = (data && data.cache) || {};
    const cacheText = cache.status ? ("cache: " + cache.status) : "cache: —";
    const checked = data && data.checked_at ? new Date(data.checked_at * 1000).toLocaleTimeString() : "—";

    return h("main", { className: "lbt-shell" },
      h("section", { className: "lbt-hero" },
        h("div", { className: "lbt-hero-copy" },
          h("div", { className: "lbt-eyebrow" }, "LINEAR"),
          h("h1", null, "Business Tickets"),
          h("p", null, "Active Linear tickets grouped by team. Business teams first, Pathway AI at the end. Assignees use avatars with stable color fallbacks.")
        ),
        h("div", { className: "lbt-actions" },
          h("button", { className: "lbt-button lbt-button-hot", onClick: function () { load(true); }, disabled: refreshing }, refreshing ? "Refreshing..." : "Refresh Linear"),
          h("span", { className: "lbt-cache" }, cacheText + " · checked " + checked)
        ),
        h("div", { className: "lbt-scoreboard" },
          h("div", { className: "lbt-score" }, h("strong", null, summary.activeTickets), h("span", null, "active tickets")),
          h("div", { className: "lbt-score" }, h("strong", null, summary.teams), h("span", null, "teams")),
          h("div", { className: "lbt-score" }, h("strong", null, summary.assignees), h("span", null, "assignees"))
        )
      ),
      error ? h("div", { className: "lbt-error" }, "Linear plugin is shouting: " + error) : null,
      loading && !data ? h(Skeleton) : h("div", { className: "lbt-stack" }, teams.map(function (team) {
        return h(TeamCard, { key: team.id || team.name, team: team });
      })),
      h("footer", { className: "lbt-footer" }, "Active states: In Review, In Progress, Todo, Backlog. Done/Canceled/Duplicate hidden by default.")
    );
  }

  window.__HERMES_PLUGINS__.register("linear-business-tickets", LinearBusinessTicketsPage);
})();
