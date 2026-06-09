(function () {
  "use strict";
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;

  const React = SDK.React;
  const h = React.createElement;

  function api(path, options) {
    return SDK.fetchJSON("/api/plugins/pathway-agents" + path, options);
  }

  function statusLabel(status) {
    if (status === "online") return "Online";
    if (status === "offline") return "Offline";
    if (status === "degraded") return "Degraded";
    return "Needs URL";
  }

  function Pill(props) {
    return h("span", { className: "pa-pill" }, props.children);
  }

  function AgentCard({ agent }) {
    const status = agent.status || "unconfigured";
    const primaryUrl = agent.dashboard_url || agent.service_url || "";
    const hasLink = !!primaryUrl;
    const accent = agent.accent || "#fb923c";
    const probe = agent.probe || {};
    const detail = probe.detail || (status === "unconfigured" ? "No dashboard wired yet" : "No probe detail");

    function openDashboard() {
      if (hasLink) window.open(primaryUrl, "_blank", "noopener,noreferrer");
    }

    return h("article", { className: "pa-card pa-status-" + status, style: { "--pa-accent": accent } },
      h("div", { className: "pa-card-glow" }),
      h("div", { className: "pa-card-top" },
        h("div", { className: "pa-avatar" }, (agent.name || "?").split(/\s+/).map(function (p) { return p[0]; }).join("").slice(0, 2).toUpperCase()),
        h("div", { className: "pa-title-block" },
          h("div", { className: "pa-kicker" }, agent.kind || "Agent"),
          h("h2", null, agent.name || "Unnamed agent"),
          h("p", null, agent.subtitle || "Pathway agent")
        ),
        h("div", { className: "pa-status" },
          h("span", { className: "pa-dot" }),
          h("span", null, statusLabel(status))
        )
      ),
      h("div", { className: "pa-meta" },
        h(Pill, null, agent.env || "env unknown"),
        (agent.tags || []).slice(0, 4).map(function (tag) { return h(Pill, { key: tag }, tag); })
      ),
      h("div", { className: "pa-probe" },
        h("span", { className: "pa-probe-label" }, "Probe"),
        h("span", { className: "pa-probe-detail" }, detail),
        typeof probe.latency_ms === "number" ? h("span", { className: "pa-latency" }, probe.latency_ms + "ms") : null
      ),
      h("div", { className: "pa-actions" },
        h("button", { className: "pa-button", disabled: !hasLink, onClick: openDashboard }, hasLink ? (agent.dashboard_url ? "Open dashboard" : "Open service") : "Wire URL"),
        hasLink ? h("code", { className: "pa-url", title: primaryUrl }, primaryUrl.replace(/^https?:\/\//, "")) : h("code", { className: "pa-url pa-muted" }, "agents.json dashboard_url/service_url")
      )
    );
  }

  function Skeleton() {
    return h("div", { className: "pa-grid" }, [0, 1, 2, 3, 4].map(function (i) {
      return h("div", { key: i, className: "pa-card pa-skeleton" },
        h("div", { className: "pa-skel-line wide" }),
        h("div", { className: "pa-skel-line" }),
        h("div", { className: "pa-skel-line short" })
      );
    }));
  }

  function PathwayAgentsPage() {
    const [data, setData] = React.useState(null);
    const [error, setError] = React.useState(null);
    const [loading, setLoading] = React.useState(true);

    function load() {
      setLoading(true);
      api("/agents").then(function (payload) {
        setData(payload);
        setError(null);
      }).catch(function (err) {
        setError(String(err && err.message || err));
      }).finally(function () {
        setLoading(false);
      });
    }

    React.useEffect(function () {
      load();
      const id = setInterval(load, 15000);
      return function () { clearInterval(id); };
    }, []);

    const summary = (data && data.summary) || { total: 0, online: 0, configured: 0, offline: 0, unconfigured: 0 };
    const agents = (data && data.agents) || [];

    return h("main", { className: "pa-shell" },
      h("section", { className: "pa-hero" },
        h("div", { className: "pa-hero-copy" },
          h("div", { className: "pa-eyebrow" }, "PATHWAY"),
          h("h1", null, "Agent Fleet"),
          h("p", null, "A compact fleet view for Patrick, Patricia, Patty, and the rest. Live status probes with direct dashboard links."),
          h("div", { className: "pa-hero-actions" },
            h("button", { className: "pa-button pa-button-hot", onClick: load, disabled: loading }, loading ? "Checking..." : "Refresh status"),
            h("span", { className: "pa-refresh-note" }, "Auto-refreshes every 15s")
          )
        ),
        h("div", { className: "pa-scoreboard" },
          h("div", { className: "pa-score" }, h("strong", null, summary.online), h("span", null, "online")),
          h("div", { className: "pa-score" }, h("strong", null, summary.configured), h("span", null, "wired")),
          h("div", { className: "pa-score" }, h("strong", null, summary.total), h("span", null, "total"))
        )
      ),
      error ? h("div", { className: "pa-error" }, "Plugin API is shouting: " + error) : null,
      loading && !data ? h(Skeleton) : h("section", { className: "pa-grid" }, agents.map(function (agent) {
        return h(AgentCard, { key: agent.id || agent.name, agent: agent });
      })),
      h("footer", { className: "pa-footer" },
        "Agent list: plugins/pathway-agents/agents.json"
      )
    );
  }

  window.__HERMES_PLUGINS__.register("pathway-agents", PathwayAgentsPage);
})();
