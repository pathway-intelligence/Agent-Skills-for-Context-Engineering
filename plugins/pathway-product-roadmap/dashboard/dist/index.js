(function () {
  "use strict";
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;
  const React = SDK.React;
  const h = React.createElement;

  function api(path) {
    return SDK.fetchJSON("/api/plugins/pathway-product-roadmap" + path);
  }

  function timeLabel(epoch) {
    if (!epoch) return "never";
    return new Date(epoch * 1000).toLocaleString();
  }

  function openUrl(url) {
    if (url) window.open(url, "_blank", "noopener,noreferrer");
  }

  function countPillar(node) {
    const branches = node.children || [];
    return branches.reduce(function (acc, b) {
      acc.docs += (b.docs || []).length;
      acc.prs += (b.prs || []).length;
      acc.branches += 1;
      return acc;
    }, { docs: 0, prs: 0, branches: 0 });
  }

  function branchHeat(branch) {
    const prs = (branch.prs || []).length;
    const docs = (branch.docs || []).length;
    if (prs >= 6) return "hot";
    if (prs >= 2) return "warm";
    if (docs >= 10) return "mapped";
    return "quiet";
  }

  function metric(label, value) {
    return h("div", { className: "ppr-score" }, h("strong", null, value || 0), h("span", null, label));
  }

  function PrNode({ pr }) {
    if (pr.type === "pr-error") {
      return h("div", { className: "ppr-detail-node ppr-detail-pr ppr-error-card" },
        h("div", { className: "ppr-node-kicker" }, pr.repo || "PR source"),
        h("div", { className: "ppr-node-title" }, "Could not load PRs"),
        h("p", null, pr.error || "Unknown gh error")
      );
    }
    return h("button", { className: "ppr-detail-node ppr-detail-pr", onClick: function () { openUrl(pr.url); } },
      h("div", { className: "ppr-node-kicker" }, (pr.repo || "repo") + " #" + (pr.number || "?")),
      h("div", { className: "ppr-node-title" }, pr.title || "Untitled PR"),
      h("div", { className: "ppr-meta" },
        pr.isDraft ? h("span", { className: "ppr-pill draft" }, "draft") : h("span", { className: "ppr-pill live" }, "open"),
        pr.author ? h("span", null, "@" + pr.author) : null,
        pr.branch ? h("span", null, pr.branch) : null
      )
    );
  }

  function DocNode({ doc, onOpenDoc }) {
    return h("button", { className: "ppr-detail-node ppr-detail-doc", onClick: function () { onOpenDoc(doc); } },
      h("div", { className: "ppr-node-kicker" }, doc.path || "doc"),
      h("div", { className: "ppr-node-title" }, doc.title || "Untitled doc"),
      doc.excerpt ? h("p", null, doc.excerpt) : null,
      h("div", { className: "ppr-doc-foot" },
        h("span", null, (doc.lineCount || "?") + " lines"),
        h("span", null, "open readable modal")
      )
    );
  }

  function BranchNode({ branch, selected, onSelect }) {
    const prs = (branch.prs || []).length;
    const docs = (branch.docs || []).length;
    return h("button", {
      className: "ppr-flow-branch ppr-heat-" + branchHeat(branch) + (selected ? " is-selected" : ""),
      onClick: onSelect,
    },
      h("span", { className: "ppr-flow-dot" }),
      h("span", { className: "ppr-flow-title" }, branch.title),
      h("span", { className: "ppr-flow-counts" }, prs + " PR · " + docs + " doc" + (docs === 1 ? "" : "s"))
    );
  }

  function PillarColumn({ node, selectedKey, onSelect }) {
    const counts = countPillar(node);
    const branches = node.children || [];
    const pillarId = String(node.id || "").toLowerCase();
    return h("section", { className: "ppr-flow-pillar ppr-flow-pillar-" + pillarId },
      h("div", { className: "ppr-flow-pillar-head" },
        h("div", { className: "ppr-eyebrow" }, "SYSTEM LAYER"),
        h("h2", null, node.title),
        h("p", null, node.summary),
        h("div", { className: "ppr-mini-stats" },
          h("span", null, counts.branches + " branches"),
          h("span", null, counts.prs + " PRs"),
          h("span", null, counts.docs + " docs")
        )
      ),
      h("div", { className: "ppr-flow-branches" }, branches.map(function (branch) {
        const key = node.id + "::" + branch.title;
        return h(BranchNode, {
          key: key,
          branch: branch,
          selected: selectedKey === key,
          onSelect: function () { onSelect(node, branch); },
        });
      }))
    );
  }

  function SelectedBranchPanel({ selected, onOpenDoc }) {
    if (!selected) {
      return h("aside", { className: "ppr-detail-panel" },
        h("div", { className: "ppr-eyebrow" }, "INSPECTOR"),
        h("h2", null, "Pick a branch"),
        h("p", null, "Click any flowchart node to inspect the active PRs and source docs mapped to it.")
      );
    }
    const branch = selected.branch;
    const prs = branch.prs || [];
    const docs = branch.docs || [];
    return h("aside", { className: "ppr-detail-panel" },
      h("div", { className: "ppr-eyebrow" }, selected.pillar.title + " FLOW NODE"),
      h("h2", null, branch.title),
      h("p", null, branch.summary || "Concept node in the Pathway Intelligence model."),
      h("div", { className: "ppr-zoom-hint" }, "Mental path: Pathway Intelligence → " + selected.pillar.title + " → " + branch.title + " · Evidence: " + (branch.evidenceSummary || (docs.length + " docs · " + prs.length + " PRs"))),
      h("div", { className: "ppr-detail-flow" },
        h("div", { className: "ppr-detail-lane" },
          h("div", { className: "ppr-lane-label" }, "Build evidence / active PRs"),
          prs.length ? prs.slice(0, 12).map(function (pr, idx) { return h(PrNode, { key: (pr.url || pr.repo || "pr") + idx, pr: pr }); }) : h("div", { className: "ppr-empty" }, "No active PRs mapped here.")
        ),
        h("div", { className: "ppr-detail-arrow", "aria-hidden": "true" }, "→"),
        h("div", { className: "ppr-detail-lane" },
          h("div", { className: "ppr-lane-label" }, "Readable docs / concept evidence"),
          docs.length ? docs.slice(0, 14).map(function (doc) { return h(DocNode, { key: doc.path, doc: doc, onOpenDoc: onOpenDoc }); }) : h("div", { className: "ppr-empty" }, "No docs mapped here yet."),
          docs.length > 14 ? h("div", { className: "ppr-more" }, "+" + (docs.length - 14) + " more docs in snapshot") : null
        )
      )
    );
  }

  function DocModal({ doc, selected, onClose }) {
    React.useEffect(function () {
      function onKey(event) {
        if (event.key === "Escape") onClose();
      }
      window.addEventListener("keydown", onKey);
      return function () { window.removeEventListener("keydown", onKey); };
    }, [onClose]);

    if (!doc) return null;
    const headings = doc.headings || [];
    const content = doc.content || doc.excerpt || "No readable content stored for this doc yet. Regenerate the roadmap snapshot.";
    const path = doc.path || "unknown path";
    return h("div", { className: "ppr-modal-backdrop", onMouseDown: onClose },
      h("section", { className: "ppr-doc-modal", onMouseDown: function (event) { event.stopPropagation(); } },
        h("header", { className: "ppr-doc-modal-head" },
          h("div", null,
            h("div", { className: "ppr-eyebrow" }, selected ? selected.pillar.title + " → " + selected.branch.title : "ROADMAP DOC"),
            h("h2", null, doc.title || "Untitled doc"),
            h("p", null, path)
          ),
          h("button", { className: "ppr-modal-close", onClick: onClose, title: "Close" }, "×")
        ),
        headings.length ? h("nav", { className: "ppr-doc-headings" },
          headings.slice(0, 10).map(function (heading, idx) {
            return h("span", { key: heading + idx }, heading);
          })
        ) : null,
        h("article", { className: "ppr-doc-reader" },
          h("pre", null, content)
        ),
        h("footer", { className: "ppr-doc-modal-foot" },
          h("span", null, (doc.lineCount || "?") + " lines captured"),
          h("span", null, "Source: " + path)
        )
      )
    );
  }

  function ContextPanel({ contextPath, context }) {
    const [open, setOpen] = React.useState(false);
    return h("section", { className: "ppr-context" },
      h("button", { className: "ppr-context-toggle", onClick: function () { setOpen(!open); } },
        open ? "Hide CONTEXT.md" : "Show CONTEXT.md correction layer"
      ),
      h("div", { className: "ppr-context-path" }, contextPath || "CONTEXT.md"),
      open ? h("pre", null, context || "No context loaded") : null
    );
  }

  function findInitialSelection(pillars) {
    for (const pillar of pillars || []) {
      for (const branch of pillar.children || []) {
        if ((branch.prs || []).length) return { pillar: pillar, branch: branch };
      }
    }
    const firstPillar = (pillars || [])[0];
    const firstBranch = firstPillar && (firstPillar.children || [])[0];
    return firstPillar && firstBranch ? { pillar: firstPillar, branch: firstBranch } : null;
  }

  function RoadmapPage() {
    const [data, setData] = React.useState(null);
    const [context, setContext] = React.useState(null);
    const [error, setError] = React.useState(null);
    const [loading, setLoading] = React.useState(true);
    const [refreshing, setRefreshing] = React.useState(false);
    const [selected, setSelected] = React.useState(null);
    const [docModal, setDocModal] = React.useState(null);

    function load(force) {
      if (force) setRefreshing(true); else setLoading(true);
      api("/roadmap" + (force ? "?refresh=true" : "")).then(function (payload) {
        const pillars = ((payload.roadmap || {}).children) || [];
        setData(payload);
        setError(payload.ok === false && payload.error ? payload.error : null);
        setSelected(function (prev) {
          if (!prev) return findInitialSelection(pillars);
          for (const pillar of pillars) {
            if (pillar.id !== prev.pillar.id) continue;
            for (const branch of pillar.children || []) {
              if (branch.title === prev.branch.title) return { pillar: pillar, branch: branch };
            }
          }
          return findInitialSelection(pillars);
        });
      }).catch(function (err) {
        setError(String((err && err.message) || err));
      }).finally(function () {
        setLoading(false);
        setRefreshing(false);
      });
    }

    React.useEffect(function () {
      load(false);
      api("/context").then(setContext).catch(function () {});
    }, []);

    const summary = (data && data.summary) || { docs: 0, prs: 0, repos: 0, pr_errors: 0 };
    const roadmap = data && data.roadmap;
    const pillars = (roadmap && roadmap.children) || [];
    const selectedKey = selected ? selected.pillar.id + "::" + selected.branch.title : "";

    return h("main", { className: "ppr-shell" },
      h("section", { className: "ppr-hero" },
        h("div", { className: "ppr-hero-copy" },
          h("div", { className: "ppr-eyebrow" }, "PATHWAY INTELLIGENCE MODEL"),
          h("h1", null, "Mental Model"),
          h("p", null, "Concept-first map of what Pathway Intelligence is. PRs and docs are attached as evidence under each concept — not the point of the map.")
        ),
        h("div", { className: "ppr-actions" },
          h("button", { className: "ppr-button", onClick: function () { load(true); }, disabled: refreshing }, refreshing ? "Regenerating..." : "Regenerate now"),
          h("span", { className: "ppr-cache" }, "generated " + timeLabel(data && data.generated_at))
        ),
        h("div", { className: "ppr-scoreboard" },
          metric("active PRs", summary.prs),
          metric("docs", summary.docs),
          metric("repos", summary.repos),
          metric("PR errors", summary.pr_errors)
        )
      ),
      error ? h("div", { className: "ppr-error" }, "Roadmap generator is yelling: " + error) : null,
      loading && !data ? h("div", { className: "ppr-loading" }, "Loading flowchart...") : h("section", { className: "ppr-flow-wrap" },
        h("div", { className: "ppr-flow-canvas" },
          h("div", { className: "ppr-root-node" },
            h("div", { className: "ppr-eyebrow" }, "ROOT MODEL"),
            h("h2", null, (roadmap && roadmap.title) || "Pathway Intelligence"),
            h("p", null, roadmap ? roadmap.summary : "Restaurant reality becomes data foundation, RMS workflows, Patty reasoning, execution loops, and agent platform capabilities.")
          ),
          h("div", { className: "ppr-root-connector", "aria-hidden": "true" }),
          h("div", { className: "ppr-flow-columns" }, pillars.map(function (pillar) {
            return h(PillarColumn, {
              key: pillar.id,
              node: pillar,
              selectedKey: selectedKey,
              onSelect: function (p, b) { setSelected({ pillar: p, branch: b }); },
            });
          }))
        ),
        h(SelectedBranchPanel, { selected: selected, onOpenDoc: setDocModal })
      ),
      h(ContextPanel, { contextPath: data && data.context_path, context: context && context.content }),
      h(DocModal, { doc: docModal, selected: selected, onClose: function () { setDocModal(null); } })
    );
  }

  window.__HERMES_PLUGINS__.register("pathway-product-roadmap", RoadmapPage);
})();
