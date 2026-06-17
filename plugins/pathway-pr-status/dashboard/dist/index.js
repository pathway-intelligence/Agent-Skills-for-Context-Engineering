(function () {
  "use strict";
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;
  const React = SDK.React;
  const h = React.createElement;

  function api(path, options) {
    return SDK.fetchJSON("/api/plugins/pathway-pr-status" + path, options);
  }

  function statusTone(pr) {
    const checks = pr.checks || {};
    if (pr.isDraft) return "draft";
    if ((checks.failure || 0) > 0 || pr.mergeStateStatus === "DIRTY" || pr.mergeStateStatus === "BLOCKED") return "bad";
    if ((checks.pending || 0) > 0) return "warn";
    if (pr.reviewDecision === "APPROVED" || pr.mergeStateStatus === "CLEAN") return "good";
    return "neutral";
  }

  function ownerTone(pr) {
    return pr.category === "patrick" ? "patrick" : pr.category === "local" ? "akash" : "other";
  }

  function ownerLabel(pr) {
    return pr.category === "patrick" ? "Patrick" : pr.category === "local" ? "Akash" : "Other";
  }

  function deployLinks(pr) {
    const links = pr.deployment_links || {};
    const out = [];
    if (links.web) out.push({ label: "Web", url: links.web });
    if (links.staging) out.push({ label: "Staging", url: links.staging });
    return out;
  }

  function DeployButtons({ pr }) {
    const links = deployLinks(pr);
    if (!links.length) return null;
    return h("div", { className: "prs-deploys" }, links.map(function (link) {
      return h("button", {
        key: link.label,
        className: "prs-deploy-button prs-deploy-" + link.label.toLowerCase(),
        onClick: function () { window.open(link.url, "_blank", "noopener,noreferrer"); }
      }, link.label);
    }));
  }

  function statusText(pr) {
    const checks = pr.checks || {};
    const parts = [];
    if (pr.isDraft) parts.push("draft");
    if (pr.mergeStateStatus) parts.push(pr.mergeStateStatus.toLowerCase());
    if (pr.reviewDecision) parts.push(pr.reviewDecision.toLowerCase().replace(/_/g, " "));
    if ((checks.failure || 0) > 0) parts.push(checks.failure + " failing");
    else if ((checks.pending || 0) > 0) parts.push(checks.pending + " pending");
    else if ((checks.success || 0) > 0) parts.push(checks.success + " checks ok");
    return parts.join(" · ") || "open";
  }

  function timeAgo(value) {
    if (!value) return "unknown";
    const ms = Date.now() - new Date(value).getTime();
    if (!isFinite(ms)) return value;
    const mins = Math.max(1, Math.round(ms / 60000));
    if (mins < 60) return mins + "m ago";
    const hours = Math.round(mins / 60);
    if (hours < 48) return hours + "h ago";
    return Math.round(hours / 24) + "d ago";
  }

  function PRCard({ pr, compact }) {
    const tone = statusTone(pr);
    const owner = ownerTone(pr);
    function open() { if (pr.url) window.open(pr.url, "_blank", "noopener,noreferrer"); }
    return h("article", { className: "prs-card prs-owner-" + owner + " prs-tone-" + tone + (compact ? " prs-card-compact" : "") },
      h("div", { className: "prs-card-top" },
        h("span", { className: "prs-owner-pill" }, ownerLabel(pr)),
        h("div", { className: "prs-card-actions" },
          h(DeployButtons, { pr: pr }),
          h("button", { className: "prs-open", onClick: open, disabled: !pr.url }, "#" + pr.number)
        )
      ),
      h("h3", null, pr.title),
      h("div", { className: "prs-meta" },
        h("span", null, pr.author),
        h("span", null, pr.head + " → " + pr.base),
        h("span", null, "updated " + timeAgo(pr.updatedAt))
      ),
      h("div", { className: "prs-status" },
        h("span", { className: "prs-dot" }),
        h("span", null, statusText(pr))
      )
    );
  }

  function StackWaterfall({ stack }) {
    const prs = stack.prs || [];
    return h("div", { className: "prs-waterfall" },
      h("div", { className: "prs-waterfall-head" },
        h("span", null, "Stacked branch waterfall"),
        h("strong", null, (stack.base || "base") + " + " + prs.length + " PRs")
      ),
      h("div", { className: "prs-waterfall-lanes" }, prs.map(function (pr, index) {
        const depth = Number(pr.stack_depth || index || 0);
        return h("div", {
          className: "prs-waterfall-row",
          key: pr.repo + "#" + pr.number,
          style: { "--stack-depth": depth }
        },
          h("div", { className: "prs-waterfall-step" }, String(depth + 1)),
          h(PRCard, { pr: pr, compact: true })
        );
      }))
    );
  }

  function RepoSection({ group }) {
    const stacks = group.stacks || [];
    const singles = group.singles || group.prs || [];
    const items = group.prs || [];
    return h("section", { className: "prs-section" },
      h("div", { className: "prs-section-head" },
        h("div", null,
          h("div", { className: "prs-kicker" }, group.repo || "unconfigured"),
          h("h2", null, group.name || group.repo || "Unknown repo")
        ),
        h("div", { className: "prs-repo-counts" },
          h("strong", null, String(items.length)),
          stacks.length ? h("span", null, stacks.length + " waterfall" + (stacks.length === 1 ? "" : "s")) : null,
          group.other ? h("span", null, group.other + " other ignored") : null,
          group.ok === false ? h("span", { className: "prs-repo-error" }, "error") : null
        )
      ),
      group.ok === false ? h("div", { className: "prs-error" }, group.error || "Repo check failed") : null,
      stacks.length ? h("div", { className: "prs-waterfalls" }, stacks.map(function (stack) {
        return h(StackWaterfall, { key: stack.id, stack: stack });
      })) : null,
      singles.length ? h("div", { className: "prs-grid" }, singles.map(function (pr) {
        return h(PRCard, { key: pr.repo + "#" + pr.number, pr: pr });
      })) : (!stacks.length ? h("div", { className: "prs-empty" }, "No Akash or Patrick PRs open in this repo.") : null)
    );
  }

  function Skeleton() {
    return h("div", { className: "prs-grid" }, [0, 1, 2, 3].map(function (i) {
      return h("div", { className: "prs-card prs-skeleton", key: i },
        h("div", { className: "prs-skel wide" }),
        h("div", { className: "prs-skel" }),
        h("div", { className: "prs-skel short" })
      );
    }));
  }

  function Page() {
    const [data, setData] = React.useState(null);
    const [loading, setLoading] = React.useState(true);
    const [error, setError] = React.useState(null);

    function load(refresh) {
      setLoading(true);
      api(refresh ? "/prs?refresh=1" : "/prs").then(function (payload) {
        setData(payload);
        setError(null);
      }).catch(function (err) {
        setError(String(err && err.message || err));
      }).finally(function () { setLoading(false); });
    }

    React.useEffect(function () {
      load(false);
    }, []);

    const summary = (data && data.summary) || { local: 0, patrick: 0, other: 0, repos: 0, errors: 0 };
    const groups = (data && data.repo_groups) || [];
    const waterfallCount = groups.reduce(function (sum, group) { return sum + ((group.stacks || []).length); }, 0);

    return h("main", { className: "prs-shell" },
      h("section", { className: "prs-hero" },
        h("div", null,
          h("div", { className: "prs-eyebrow" }, "PATHWAY GITHUB"),
          h("h1", null, "Open PR Board"),
          h("p", null, "Grouped by repo. Stacked branches become waterfall charts. Green is Akash; red is Patrick.")
        ),
        h("div", { className: "prs-scoreboard" },
          h("div", { className: "prs-score prs-score-akash" }, h("strong", null, summary.local), h("span", null, "Akash")),
          h("div", { className: "prs-score prs-score-patrick" }, h("strong", null, summary.patrick), h("span", null, "Patrick")),
          h("div", { className: "prs-score" }, h("strong", null, waterfallCount), h("span", null, "stacks"))
        )
      ),
      h("div", { className: "prs-toolbar" },
        h("button", { className: "prs-button", onClick: function () { load(true); }, disabled: loading }, loading ? "Checking..." : "Refresh"),
        h("span", null, "Manual refresh only · " + ((data && data.from_cache) ? "cached" : "fresh") + " · age: " + ((data && data.cache_age_seconds != null) ? Math.round(data.cache_age_seconds / 60) + "m" : "n/a") + " · Local login: " + ((data && data.local_login) || "unknown") + " · repos: " + summary.repos + " · other ignored: " + summary.other + " · errors: " + summary.errors + ((data && data.refresh_cooldown_seconds) ? " · refresh cooldown " + data.refresh_cooldown_seconds + "s" : ""))
      ),
      error ? h("div", { className: "prs-error" }, "Plugin API is raw: " + error) : null,
      data && data.stale_error ? h("div", { className: "prs-error" }, "Showing cached board because GitHub refresh failed/rate-limited.") : null,
      loading && !data ? h(Skeleton) : null,
      data ? h(React.Fragment, null,
        groups.map(function (group) { return h(RepoSection, { key: group.repo || group.name, group: group }); })
      ) : null,
      h("footer", { className: "prs-footer" }, "Manual refresh only · cached up to 60m · force-refresh cooldown 120s · stack detection: PR base branch equals another open PR head branch")
    );
  }

  window.__HERMES_PLUGINS__.register("pathway-pr-status", Page);
})();
