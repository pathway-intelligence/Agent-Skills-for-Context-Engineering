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

  function AgentCard({ agent, onInspect }) {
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
        h("button", { className: "pa-button", onClick: function () { onInspect(agent); } }, "Skills & tools"),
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

  function CapabilityPanel({ agents, selectedAgentId, onSelect }) {
    const [capabilities, setCapabilities] = React.useState(null);
    const [error, setError] = React.useState(null);
    const [loading, setLoading] = React.useState(false);
    const selectedAgent = agents.find(function (agent) { return (agent.id || agent.name) === selectedAgentId; }) || agents[0];
    const agentId = selectedAgent && (selectedAgent.id || selectedAgent.name);

    function load() {
      if (!agentId) return;
      setLoading(true);
      setError(null);
      api("/agents/" + encodeURIComponent(agentId) + "/capabilities").then(function (payload) {
        setCapabilities(payload);
      }).catch(function (err) {
        setError(String(err && err.message || err));
      }).finally(function () {
        setLoading(false);
      });
    }

    React.useEffect(function () {
      load();
    }, [agentId]);

    const skills = (capabilities && capabilities.skills && capabilities.skills.items) || [];
    const toolsets = (capabilities && capabilities.toolsets && capabilities.toolsets.items) || [];
    const skillsError = capabilities && capabilities.skills && capabilities.skills.error;
    const toolsError = capabilities && capabilities.toolsets && capabilities.toolsets.error;

    return h("section", { className: "pa-capabilities" },
      h("div", { className: "pa-cap-header" },
        h("div", null,
          h("div", { className: "pa-eyebrow" }, "CAPABILITIES"),
          h("h2", null, "Skills & tools"),
          h("p", null, "Inspect what each Hermes agent exposes through its dashboard API. Auth-gated agents may need their tunnel and dashboard session active. No fairy dust, just the actual endpoints.")
        ),
        h("div", { className: "pa-cap-controls" },
          h("select", { className: "pa-select", value: agentId || "", onChange: function (event) { onSelect(event.target.value); } },
            agents.map(function (agent) {
              const id = agent.id || agent.name;
              return h("option", { key: id, value: id }, agent.name || id);
            })
          ),
          h("button", { className: "pa-button pa-button-hot", onClick: load, disabled: loading || !agentId }, loading ? "Loading..." : "Refresh")
        )
      ),
      error ? h("div", { className: "pa-error" }, "Capability API is shouting: " + error) : null,
      capabilities ? h("div", { className: "pa-cap-summary" },
        h("div", { className: "pa-score" }, h("strong", null, capabilities.skills ? capabilities.skills.count : 0), h("span", null, "skills")),
        h("div", { className: "pa-score" }, h("strong", null, capabilities.toolsets ? capabilities.toolsets.enabled_count : 0), h("span", null, "enabled sets")),
        h("div", { className: "pa-score" }, h("strong", null, capabilities.toolsets ? capabilities.toolsets.tool_count : 0), h("span", null, "tools"))
      ) : null,
      h("div", { className: "pa-cap-grid" },
        h("article", { className: "pa-cap-card" },
          h("div", { className: "pa-cap-card-head" }, h("h3", null, "Skills"), skillsError ? h("span", { className: "pa-badge-warn" }, "Blocked") : h("span", { className: "pa-badge-ok" }, skills.length + " loaded")),
          skillsError ? h("p", { className: "pa-cap-note" }, skillsError) : null,
          loading && !skills.length ? h("p", { className: "pa-cap-note" }, "Fetching skills...") : null,
          !loading && !skillsError && !skills.length ? h("p", { className: "pa-cap-note" }, "No skills returned by this agent.") : null,
          h("div", { className: "pa-list" }, skills.slice(0, 160).map(function (skill) {
            return h("div", { key: skill.name || skill.path || JSON.stringify(skill).slice(0, 80), className: "pa-list-row" },
              h("div", null,
                h("strong", null, skill.name || "Unnamed skill"),
                h("span", null, skill.description || skill.category || skill.path || "No description")
              ),
              skill.enabled === false ? h("em", null, "disabled") : null
            );
          }))
        ),
        h("article", { className: "pa-cap-card" },
          h("div", { className: "pa-cap-card-head" }, h("h3", null, "Toolsets"), toolsError ? h("span", { className: "pa-badge-warn" }, "Blocked") : h("span", { className: "pa-badge-ok" }, toolsets.length + " loaded")),
          toolsError ? h("p", { className: "pa-cap-note" }, toolsError) : null,
          loading && !toolsets.length ? h("p", { className: "pa-cap-note" }, "Fetching toolsets...") : null,
          !loading && !toolsError && !toolsets.length ? h("p", { className: "pa-cap-note" }, "No toolsets returned by this agent.") : null,
          h("div", { className: "pa-list" }, toolsets.map(function (toolset) {
            const tools = toolset.tools || [];
            return h("div", { key: toolset.name || toolset.label, className: "pa-toolset-row" },
              h("div", { className: "pa-toolset-top" },
                h("strong", null, toolset.label || toolset.name || "Unnamed toolset"),
                h("span", { className: toolset.enabled ? "pa-badge-ok" : "pa-badge-muted" }, toolset.enabled ? "enabled" : "off")
              ),
              h("p", null, toolset.description || "No description"),
              tools.length ? h("div", { className: "pa-tool-chips" }, tools.slice(0, 32).map(function (tool) { return h("span", { key: tool }, tool); })) : h("span", { className: "pa-cap-note" }, "No tools listed")
            );
          }))
        )
      )
    );
  }

  function PathwayAgentsPage() {
    const [data, setData] = React.useState(null);
    const [error, setError] = React.useState(null);
    const [loading, setLoading] = React.useState(true);
    const [activeTab, setActiveTab] = React.useState("fleet");
    const [selectedAgentId, setSelectedAgentId] = React.useState("");

    function load() {
      setLoading(true);
      api("/agents").then(function (payload) {
        setData(payload);
        setError(null);
        const first = payload && payload.agents && payload.agents[0];
        if (first) setSelectedAgentId(function (current) { return current || first.id || first.name || ""; });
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

    function inspectAgent(agent) {
      setSelectedAgentId(agent.id || agent.name || "");
      setActiveTab("capabilities");
    }

    return h("main", { className: "pa-shell" },
      h("section", { className: "pa-hero" },
        h("div", { className: "pa-hero-copy" },
          h("div", { className: "pa-eyebrow" }, "PATHWAY"),
          h("h1", null, "Agent Fleet"),
          h("p", null, "A compact fleet view for Patrick, Patricia, Patty, and the rest. Live status probes, direct dashboard links, and a capabilities tab for skills and tools."),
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
      h("nav", { className: "pa-tabs", "aria-label": "Pathway agents sections" },
        h("button", { className: activeTab === "fleet" ? "pa-tab pa-tab-active" : "pa-tab", onClick: function () { setActiveTab("fleet"); } }, "Fleet status"),
        h("button", { className: activeTab === "capabilities" ? "pa-tab pa-tab-active" : "pa-tab", onClick: function () { setActiveTab("capabilities"); } }, "Skills & tools")
      ),
      error ? h("div", { className: "pa-error" }, "Plugin API is shouting: " + error) : null,
      activeTab === "fleet" ? (loading && !data ? h(Skeleton) : h("section", { className: "pa-grid" }, agents.map(function (agent) {
        return h(AgentCard, { key: agent.id || agent.name, agent: agent, onInspect: inspectAgent });
      }))) : h(CapabilityPanel, { agents: agents, selectedAgentId: selectedAgentId, onSelect: setSelectedAgentId }),
      h("footer", { className: "pa-footer" },
        "Agent list: plugins/pathway-agents/agents.json"
      )
    );
  }

  window.__HERMES_PLUGINS__.register("pathway-agents", PathwayAgentsPage);
})();
