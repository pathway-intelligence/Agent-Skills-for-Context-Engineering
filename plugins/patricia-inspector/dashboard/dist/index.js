(function () {
  "use strict";

  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;

  const React = SDK.React;
  const h = React.createElement;
  const hooks = SDK.hooks || React;
  const useState = hooks.useState;
  const useEffect = hooks.useEffect;
  const useMemo = hooks.useMemo;
  const C = SDK.components || {};
  const Card = C.Card || function (p) { return h("div", p, p.children); };
  const CardContent = C.CardContent || function (p) { return h("div", p, p.children); };
  const Button = C.Button || function (p) { return h("button", p, p.children); };
  const Input = C.Input || function (p) { return h("input", p); };
  const Badge = C.Badge || function (p) { return h("span", p, p.children); };

  function api(path, options) {
    return SDK.fetchJSON("/api/plugins/patricia-inspector" + path, options);
  }

  function fmtTime(ts) {
    if (!ts) return "—";
    try { return new Date(ts * 1000).toLocaleString(); } catch (_) { return String(ts); }
  }

  function truncate(s, n) {
    s = String(s || "");
    return s.length > n ? s.slice(0, n - 1) + "…" : s;
  }

  function cls(parts) { return parts.filter(Boolean).join(" "); }

  function Section(props) {
    return h(Card, { className: cls(["pi-card", props.className]) },
      h(CardContent, { className: "pi-card-content" },
        h("div", { className: "pi-section-head" },
          h("div", null,
            h("div", { className: "pi-kicker" }, props.kicker || "Patricia"),
            h("h2", null, props.title)
          ),
          props.right || null
        ),
        props.children
      )
    );
  }

  function Stat(props) {
    return h(Card, { className: "pi-stat" },
      h(CardContent, { className: "pi-stat-content" },
        h("div", { className: "pi-stat-label" }, props.label),
        h("div", { className: "pi-stat-value" }, props.value),
        h("div", { className: "pi-stat-hint" }, props.hint || "")
      )
    );
  }

  function Pill(props) {
    return h("button", {
      className: props.active ? "pi-pill active" : "pi-pill",
      onClick: props.onClick,
      type: "button"
    }, props.children);
  }

  function QualityPanel({ rows }) {
    return h("div", { className: "pi-quality-grid" }, (rows || []).map(function (row, i) {
      return h("div", { className: "pi-quality-row", key: i },
        h("div", { className: "pi-quality-label" }, row.label),
        h("div", { className: "pi-quality-value" }, row.value || "—"),
        h("div", { className: "pi-quality-detail" }, row.detail || "")
      );
    }));
  }

  function DocumentsPanel({ docs }) {
    const [selected, setSelected] = useState(null);
    const [query, setQuery] = useState("");
    const filtered = useMemo(function () {
      const q = query.trim().toLowerCase();
      return (docs || []).filter(function (d) {
        if (!q) return true;
        return [d.name, d.kind, d.profile, d.path, d.content].join(" ").toLowerCase().includes(q);
      });
    }, [docs, query]);
    const current = selected && filtered.find(function (d) { return d.path === selected; }) || filtered[0];

    return h("div", { className: "pi-docs" },
      h("div", { className: "pi-doc-toolbar" },
        h(Input, { value: query, placeholder: "Search prompts / markdown context…", onChange: function (e) { setQuery(e.target.value); }, className: "pi-input" }),
        h("span", { className: "pi-muted" }, filtered.length + " files")
      ),
      h("div", { className: "pi-doc-grid" },
        h("div", { className: "pi-doc-list" }, filtered.map(function (d) {
          return h("button", {
            key: d.path,
            type: "button",
            className: current && current.path === d.path ? "pi-doc-item active" : "pi-doc-item",
            onClick: function () { setSelected(d.path); }
          },
            h("div", { className: "pi-doc-name" }, d.name),
            h("div", { className: "pi-doc-meta" }, [d.kind, d.profile || "runtime", (d.lines || 0) + " lines"].join(" · ")),
            h("div", { className: "pi-doc-path" }, d.path)
          );
        })),
        h("div", { className: "pi-doc-view" }, current ? [
          h("div", { className: "pi-doc-view-head", key: "head" },
            h("div", null,
              h("strong", null, current.name),
              h("div", { className: "pi-muted" }, current.path)
            ),
            h(Badge, { className: "pi-badge" }, fmtTime(current.mtime))
          ),
          h("pre", { key: "pre", className: "pi-pre" }, current.content || "")
        ] : h("div", { className: "pi-empty" }, "No markdown files found."))
      )
    );
  }

  function ToolsetsPanel({ toolsets }) {
    const rows = (toolsets && toolsets.all) || [];
    const enabled = new Set((toolsets && toolsets.enabled) || []);
    return h("div", { className: "pi-tools" },
      h("div", { className: "pi-callout" },
        h("strong", null, "Enabled tool budget"),
        h("span", null, (toolsets && toolsets.enabled_tool_count || 0) + " resolved tools across " + enabled.size + " enabled toolsets")
      ),
      h("div", { className: "pi-tool-grid" }, rows.map(function (row) {
        return h("div", { className: enabled.has(row.name) ? "pi-toolset enabled" : "pi-toolset", key: row.name },
          h("div", { className: "pi-toolset-head" },
            h("strong", null, row.name),
            h(Badge, { className: "pi-badge" }, row.tool_count + " tools")
          ),
          h("p", null, row.description || "No description."),
          row.includes && row.includes.length ? h("div", { className: "pi-muted" }, "includes: " + row.includes.join(", ")) : null,
          h("div", { className: "pi-chip-row" }, (row.tools || []).slice(0, 16).map(function (t) {
            return h("span", { className: "pi-chip", key: row.name + t }, t);
          }))
        );
      }))
    );
  }

  function SkillsPanel({ skills }) {
    const [query, setQuery] = useState("");
    const items = (skills && skills.items) || [];
    const filtered = useMemo(function () {
      const q = query.trim().toLowerCase();
      return items.filter(function (s) {
        if (!q) return true;
        return [s.name, s.description, s.relative_path, (s.tags || []).join(" ")].join(" ").toLowerCase().includes(q);
      });
    }, [items, query]);
    return h("div", null,
      h("div", { className: "pi-doc-toolbar" },
        h(Input, { value: query, placeholder: "Search skills…", onChange: function (e) { setQuery(e.target.value); }, className: "pi-input" }),
        h("span", { className: "pi-muted" }, filtered.length + " / " + items.length)
      ),
      h("div", { className: "pi-skill-grid" }, filtered.map(function (s) {
        return h("div", { className: "pi-skill", key: s.path },
          h("div", { className: "pi-skill-name" }, s.name),
          h("div", { className: "pi-muted" }, s.relative_path),
          h("p", null, s.description || "No description."),
          h("div", { className: "pi-chip-row" }, (s.tags || []).map(function (t) { return h("span", { className: "pi-chip", key: s.path + t }, t); }))
        );
      }))
    );
  }

  function ConfigPanel({ config }) {
    return h("pre", { className: "pi-pre pi-config" }, JSON.stringify(config || {}, null, 2));
  }

  function ProfileChooser({ profiles, selected, onSelect }) {
    return h(Card, { className: "pi-card" },
      h(CardContent, { className: "pi-card-content" },
        h("div", { className: "pi-section-head" },
          h("div", null,
            h("div", { className: "pi-kicker" }, "Profiles"),
            h("h2", null, "Runtime profile lens")
          ),
          h("div", { className: "pi-muted" }, (profiles || []).length + " profiles")
        ),
        h("div", { className: "pi-profile-grid" }, (profiles || []).map(function (p) {
          return h("button", {
            key: p.name,
            type: "button",
            className: p.name === selected ? "pi-profile active" : "pi-profile",
            onClick: function () { onSelect(p.name); }
          },
            h("div", { className: "pi-profile-name" }, p.name),
            h("div", { className: "pi-muted" }, truncate(p.description || p.path || "", 130)),
            h("div", { className: "pi-profile-metrics" },
              h("span", null, (p.doc_count || 0) + " docs"),
              h("span", null, ((p.skills && p.skills.count) || 0) + " skills"),
              h("span", null, ((p.toolsets && p.toolsets.enabled_tool_count) || 0) + " tools")
            )
          );
        }))
      )
    );
  }

  function PatriciaInspectorPage() {
    const [snapshot, setSnapshot] = useState(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(true);
    const [tab, setTab] = useState("docs");
    const [selectedProfile, setSelectedProfile] = useState("default");

    function load() {
      setLoading(true);
      setError(null);
      api("/snapshot").then(function (data) {
        setSnapshot(data);
      }).catch(function (err) {
        setError(err && err.message ? err.message : String(err));
      }).finally(function () {
        setLoading(false);
      });
    }

    useEffect(function () { load(); }, []);

    const profileSummaries = (snapshot && snapshot.profile_summaries) || [];
    const currentProfile = profileSummaries.find(function (p) { return p.name === selectedProfile; }) || profileSummaries[0] || null;
    const docs = currentProfile ? (currentProfile.docs || []) : ((snapshot && snapshot.documents) || []);
    const skills = currentProfile ? currentProfile.skills : (snapshot && snapshot.skills);
    const toolsets = currentProfile ? currentProfile.toolsets : (snapshot && snapshot.toolsets);
    const quality = currentProfile ? (currentProfile.quality || []) : ((snapshot && snapshot.quality) || []);
    const config = currentProfile ? currentProfile.config : (snapshot && snapshot.config);

    return h("div", { className: "pi-page" },
      h("div", { className: "pi-hero" },
        h("div", null,
          h("div", { className: "pi-kicker" }, "Pathway Patricia runtime"),
          h("h1", null, "Patricia Inspector"),
          h("p", null, "One place to see the bloody ingredients affecting Patricia: prompts, markdown context, skills, toolsets, model/config, and runtime wiring. No secrets. No guessing.")
        ),
        h(Button, { onClick: load, disabled: loading, className: "pi-refresh" }, loading ? "Refreshing…" : "Refresh")
      ),
      error ? h("div", { className: "pi-error" }, "Inspector API failed: " + error) : null,
      h("div", { className: "pi-stats" },
        h(Stat, { label: "Profile", value: currentProfile ? currentProfile.name : "—", hint: currentProfile ? currentProfile.path : "Select a profile" }),
        h(Stat, { label: "Profile files", value: docs.length, hint: "SOUL/config/memory/docs for selected profile" }),
        h(Stat, { label: "Skills", value: skills ? skills.count : "—", hint: "Selected profile skill corpus" }),
        h(Stat, { label: "Enabled tools", value: toolsets ? toolsets.enabled_tool_count : "—", hint: toolsets ? (toolsets.enabled || []).join(", ") : "Toolsets" })
      ),
      h(ProfileChooser, { profiles: profileSummaries, selected: currentProfile ? currentProfile.name : selectedProfile, onSelect: setSelectedProfile }),
      Section({ title: "Quality levers", kicker: "Model / config / plugins for " + (currentProfile ? currentProfile.name : "selected profile"), children: h(QualityPanel, { rows: quality }) }),
      h("div", { className: "pi-tabs" },
        h(Pill, { active: tab === "docs", onClick: function () { setTab("docs"); } }, "Prompts & markdown"),
        h(Pill, { active: tab === "tools", onClick: function () { setTab("tools"); } }, "Tools"),
        h(Pill, { active: tab === "skills", onClick: function () { setTab("skills"); } }, "Skills"),
        h(Pill, { active: tab === "config", onClick: function () { setTab("config"); } }, "Sanitized config")
      ),
      tab === "docs" ? Section({ title: "Prompts and markdown context", kicker: "What " + (currentProfile ? currentProfile.name : "the profile") + " is reading", children: h(DocumentsPanel, { docs: docs }) }) : null,
      tab === "tools" ? Section({ title: "Toolsets", kicker: "What " + (currentProfile ? currentProfile.name : "the profile") + " can call", children: h(ToolsetsPanel, { toolsets: toolsets }) }) : null,
      tab === "skills" ? Section({ title: "Skills", kicker: "Procedural memory for " + (currentProfile ? currentProfile.name : "selected profile"), children: h(SkillsPanel, { skills: skills }) }) : null,
      tab === "config" ? Section({ title: "Sanitized config.yaml", kicker: "No secret values for " + (currentProfile ? currentProfile.name : "selected profile"), children: h(ConfigPanel, { config: config }) }) : null,
      h("div", { className: "pi-footer" }, snapshot ? "Snapshot generated " + fmtTime(snapshot.generated_at) + " from " + snapshot.config_path : "Loading…")
    );
  }

  window.__HERMES_PLUGINS__.register("patricia-inspector", PatriciaInspectorPage);
})();
