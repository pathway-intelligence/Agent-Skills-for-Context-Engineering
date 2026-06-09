---
name: labor-analysis
description: Use when the user invokes `/labor-analysis <business>` or asks for a labor model diagnostic on a Pathway restaurant. Produces a customer-facing PDF that identifies which day(s) and which intra-day windows are over-staffed relative to demand, benchmarks against the restaurant's own most-productive day (the "model day"), sizes the wage opportunity, and prescribes specific schedule resets. Works on any restaurant in the Pathway database.
license: MIT
allowed-tools: Bash, Skill, Edit, Write, Read
---

# /labor-analysis — Pathway labor model diagnostic

Produces a customer-facing PDF labor diagnostic for any restaurant business in Pathway. Frames labor as a *strategic staffing-vs-demand* question — never as schedule adherence, never as headcount/wage policy.

The skill is prescriptive about which tables and columns to use (the data model has several traps). It is generalizable across restaurants — every step is parameterized by `business_id`, `restaurant_id`, and the location's `timezone`.

## Lock-in rules (do not violate)

1. **Labor data has TWO disjoint sources.** `labor_time_entries` is Toast actuals (in/out punches, wages). `labor_shifts` is 7shifts schedule data. **The two systems use different `employee_guid` and `job_guid` spaces** — they cannot be joined. Even name matching only recovers ~50% of employees and is unreliable. **Never produce role-level attribution** (e.g. "cut 1 cook at lunch") unless `labor_time_entries.job_name` is populated. For most restaurants it is NULL. Stick to total labor hours.
2. **Labor diagnosis is staffing-vs-demand, never schedule-adherence.** Do not propose "scheduled vs actual hours" cuts, clock-in/out compliance, or break-tracking improvements. The strategic question is *how much labor to deploy by daypart and day-of-week vs the demand curve*. (Memory: `feedback_labor_no_schedule_adherence.md`.)
3. **The deliverable leads with analysis, not recommendations.** Page order: cover → DOW diagnosis → HOD diagnosis → recommendations summary → P0/P1 cards → action plan. Never put diagnosis data in an appendix. (Memory: `feedback_report_analysis_first.md`.)
4. **No meta-narration in the PDF.** Never include "previously I said," "methodology revisions," "the honest read," or any self-referential framing. The customer is the audience; the engagement history is not.
5. **`v_labor_daily_location.total_spend` is wages from punches only.** It excludes employer payroll taxes, benefits, and salaried managers. State this in the report footnote, then apply a ~30% uplift when quoting loaded-labor savings. The gap *between days* is unaffected by this exclusion — that's why the diagnostic still works.
6. **Order revenue uses `sent_date` only.** `order_actual.business_date` and `order_actual.order_id` are forbidden for time bucketing. (Memory: `feedback_order_actual_canonical_columns.md`.)
7. **Always TZ-convert before hour-of-day extraction.** `EXTRACT(HOUR FROM sent_date)` without `AT TIME ZONE <restaurant tz>` is UTC and will be wrong by 5–8 hours. Same applies to `labor_time_entries.in_time` / `out_time`.

## Step 1 — Resolve the business and its locations

Argument is the business-name fragment (e.g. `/labor-analysis green-collective` → `green-collective`).

```sql
SELECT b.business_id, b.business_name,
       l.restaurant_id, l.restaurant_name, l.timezone, l.active_status, l.is_commissary
FROM restaurant_businesses b
JOIN restaurant_locations l USING (business_id)
WHERE b.business_name ILIKE '%<arg>%'
  AND b.active_status = true
ORDER BY l.is_commissary, l.restaurant_name;
```

- 0 matches → tell the user, stop.
- 1 business, 1 location → proceed.
- 1 business, N locations → **ask the user which location** (or "all" → run the diagnostic separately per location). Commissaries are usually no-labor-data and should be skipped unless the user insists.
- N businesses → ask the user to disambiguate.

Save: `business_id`, `restaurant_id`, `restaurant_name`, `timezone` (almost always `America/Denver` or similar IANA name).

## Step 2 — Verify coverage and pick a stable window

Check what time range labor data exists for, where it ramps up, and where it ends.

```sql
WITH params AS (SELECT :rid::uuid AS rid)
SELECT
  MIN(business_date) AS first_dt,
  MAX(business_date) AS last_dt,
  COUNT(*) AS rows,
  COUNT(DISTINCT business_date) AS days
FROM labor_time_entries, params
WHERE restaurant_id = (SELECT rid FROM params)
  AND deleted IS NOT TRUE;
```

Then look at recent weekly rollups to spot the ramp:

```sql
WITH params AS (SELECT :rid::uuid AS rid)
SELECT DATE_TRUNC('week', business_date)::date AS wk,
       ROUND(SUM(total_hours_worked),0) AS hours,
       ROUND(SUM(total_spend),0) AS spend
FROM v_labor_daily_location, params
WHERE restaurant_id = (SELECT rid FROM params)
GROUP BY 1
ORDER BY 1 DESC
LIMIT 20;
```

**Window-picking rules:**
- Drop weeks where labor hours/spend are obviously incomplete (e.g. <30% of the steady-state).
- Drop the current partial week (the last `MAX(business_date)` is mid-week).
- Target **12 complete weeks** of stable data. Use fewer (8–10) if the restaurant has shorter history; never use more than ~16 (operating model drift becomes a real risk).
- Set `:d0` and `:d1` to ISO Mondays bounding 12 complete weeks.

Save: `:d0`, `:d1`, and the week count.

## Step 3 — Day-of-week diagnosis (the headline finding)

This is the primary analytical cut. One row per ISO weekday, averaged across all weeks in the window.

```sql
WITH params AS (
  SELECT :rid::uuid AS rid, DATE :d0 AS d0, DATE :d1 AS d1
),
sales AS (
  SELECT EXTRACT(ISODOW FROM date)::int AS dow,
         SUM(total_revenue) AS rev,
         COUNT(*) AS days_sample
  FROM v_sales_daily_location s, params p
  WHERE s.restaurant_id = p.rid AND s.date BETWEEN p.d0 AND p.d1
  GROUP BY 1
),
labor AS (
  SELECT EXTRACT(ISODOW FROM business_date)::int AS dow,
         SUM(total_hours_worked) AS hours,
         SUM(total_overtime_hours) AS ot,
         SUM(total_spend) AS spend
  FROM v_labor_daily_location l, params p
  WHERE l.restaurant_id = p.rid AND l.business_date BETWEEN p.d0 AND p.d1
  GROUP BY 1
)
SELECT
  CASE s.dow WHEN 1 THEN 'Mon' WHEN 2 THEN 'Tue' WHEN 3 THEN 'Wed'
             WHEN 4 THEN 'Thu' WHEN 5 THEN 'Fri' WHEN 6 THEN 'Sat' WHEN 7 THEN 'Sun' END AS day,
  s.days_sample,
  ROUND(s.rev / s.days_sample, 0) AS avg_rev,
  ROUND(l.hours / s.days_sample, 0) AS avg_hrs,
  ROUND(l.spend / s.days_sample, 0) AS avg_spend,
  ROUND(100.0 * l.spend / NULLIF(s.rev,0), 1) AS labor_pct,
  ROUND(s.rev / NULLIF(l.hours,0), 1) AS sales_per_hr,
  ROUND(l.ot / s.days_sample, 1) AS avg_ot
FROM sales s LEFT JOIN labor l USING (dow)
ORDER BY s.dow;
```

**Interpretation rules — apply mechanically, in order:**

1. **Bleed day(s)** = the day(s) with the highest `labor_pct`. Common pattern: Mon and Tue together, sometimes one slow weekday alone.
2. **Model day(s)** = the day(s) with the highest `sales_per_hr` (revenue per labor hour). This is the restaurant's own proof of operating capacity — never benchmark to "industry standard."
3. **Spread** = `labor_pct(bleed) − labor_pct(model)`. If <3 percentage points, the restaurant is well-flexed and the report should say so; if 5+ pts the diagnosis is real and you continue.
4. **OT check.** If `avg_ot > 5` on the bleed day, flag it but do not lead with it. The point-of-leverage is base hours, not OT.

Save: bleed day(s), model day(s), the spread, the `sales_per_hr` gap.

## Step 4 — Hour-of-day diagnosis (where the bleed lands)

Build two day-buckets:
- `bleed` = the bleed day(s) from step 3.
- `model` = the model day(s) from step 3.
(A third `mid` bucket of the remaining weekdays is useful for the report table but not required for the analysis.)

For each hour of the operating day, compute average revenue, average labor hours, and revenue-per-labor-hour for each bucket.

```sql
WITH params AS (
  SELECT :rid::uuid AS rid, DATE :d0 AS d0, DATE :d1 AS d1, :tz::text AS tz
),
-- Sales per hour, TZ-localized to restaurant local
sales_raw AS (
  SELECT
    EXTRACT(ISODOW FROM (o.sent_date AT TIME ZONE p.tz))::int AS dow,
    EXTRACT(HOUR  FROM (o.sent_date AT TIME ZONE p.tz))::int AS hr,
    (o.sent_date AT TIME ZONE p.tz)::date AS local_date,
    o.net_price
  FROM order_actual o, params p
  WHERE o.restaurant_id = p.rid
    AND (o.sent_date AT TIME ZONE p.tz)::date BETWEEN p.d0 AND p.d1
    AND (o.void_flag IS NULL OR LOWER(o.void_flag) <> 'true')
),
sales_bucket AS (
  SELECT
    CASE WHEN dow = ANY(:bleed_dows) THEN 'bleed'
         WHEN dow = ANY(:model_dows) THEN 'model'
         ELSE 'mid' END AS bucket,
    hr,
    SUM(net_price) AS rev,
    COUNT(DISTINCT local_date) AS n_days
  FROM sales_raw
  GROUP BY 1,2
),
-- Labor coverage per hour — spread each entry across the hour buckets it overlaps
entry_hours AS (
  SELECT
    e.business_date,
    EXTRACT(ISODOW FROM e.business_date)::int AS dow,
    generate_series(
      date_trunc('hour', (e.in_time  AT TIME ZONE p.tz)),
      date_trunc('hour', (e.out_time AT TIME ZONE p.tz)),
      interval '1 hour'
    ) AS hr_start,
    e.in_time  AT TIME ZONE p.tz AS in_local,
    e.out_time AT TIME ZONE p.tz AS out_local
  FROM labor_time_entries e, params p
  WHERE e.restaurant_id = p.rid
    AND e.business_date BETWEEN p.d0 AND p.d1
    AND e.deleted IS NOT TRUE
    AND e.in_time IS NOT NULL AND e.out_time IS NOT NULL
),
labor_bucket AS (
  SELECT
    CASE WHEN dow = ANY(:bleed_dows) THEN 'bleed'
         WHEN dow = ANY(:model_dows) THEN 'model'
         ELSE 'mid' END AS bucket,
    EXTRACT(HOUR FROM hr_start)::int AS hr,
    SUM(
      EXTRACT(EPOCH FROM
        LEAST(out_local, hr_start + interval '1 hour') - GREATEST(in_local, hr_start)
      ) / 3600.0
    ) AS hrs,
    COUNT(DISTINCT business_date) AS n_days
  FROM entry_hours
  GROUP BY 1,2
)
SELECT
  s.bucket, s.hr,
  ROUND(s.rev / NULLIF(s.n_days,0), 0) AS avg_rev,
  ROUND(l.hrs / NULLIF(l.n_days,0), 1) AS avg_lbr_hrs,
  ROUND((s.rev / NULLIF(s.n_days,0)) / NULLIF(l.hrs / NULLIF(l.n_days,0), 0), 1) AS dollars_per_hr
FROM sales_bucket s
LEFT JOIN labor_bucket l USING (bucket, hr)
WHERE s.hr BETWEEN 6 AND 23
ORDER BY s.bucket, s.hr;
```

**Identifying over-staffing windows — apply mechanically:**

For each hour, compute `bleed_dollars_per_hr / model_dollars_per_hr`. Any hour where that ratio is **< 0.70** AND `bleed_avg_lbr_hrs > 3.0` is a candidate over-staffing window. Group adjacent candidate hours into named windows:

- **Opening window** (typically 7–9am if revenue ramps slowly)
- **Lunch peak** (typically 11am–2pm) — only over-staffed if labor matches model but revenue is materially lower
- **Afternoon trough** (typically 2–5pm) — the most common bleed
- **Evening tail** (typically 7–9pm) — close-the-kitchen-earlier candidate

Each window becomes one recommendation card in the report.

## Step 5 — Timezone sanity check (MANDATORY — never skip)

Before writing the report, verify the upstream views agree with direct TZ-localized queries. If they don't match within a few percent, the views are not Denver-bucketed and the analysis needs to re-run off `order_actual` directly.

```sql
WITH params AS (
  SELECT :rid::uuid AS rid, DATE :d0 AS d0, DATE :d1 AS d1, :tz::text AS tz
),
view_dow AS (
  SELECT EXTRACT(ISODOW FROM date)::int AS dow, SUM(total_revenue) AS rev
  FROM v_sales_daily_location, params p
  WHERE restaurant_id = p.rid AND date BETWEEN p.d0 AND p.d1
  GROUP BY 1
),
direct_dow AS (
  SELECT EXTRACT(ISODOW FROM ((sent_date AT TIME ZONE p.tz)::date))::int AS dow,
         SUM(net_price) AS rev
  FROM order_actual o, params p
  WHERE o.restaurant_id = p.rid
    AND (o.sent_date AT TIME ZONE p.tz)::date BETWEEN p.d0 AND p.d1
  GROUP BY 1
)
SELECT v.dow, v.rev AS view_rev, d.rev AS direct_rev,
       ROUND(100.0*(d.rev - v.rev) / NULLIF(v.rev,0), 2) AS pct_delta
FROM view_dow v JOIN direct_dow d USING (dow)
ORDER BY v.dow;
```

**Pass criteria:** every `|pct_delta| < 2.0%` AND the deltas don't all swing one direction across adjacent days (that would suggest TZ misalignment). A consistent small positive delta (~0.5%) is fine — it's just inclusion drift (voids, comps, gift cards) between the view and `order_actual`.

If this fails: rebuild the DOW table off `order_actual` directly using the `direct_dow` pattern.

## Step 6 — Size the savings opportunity

For each over-staffing window identified in step 4:

1. **Cut size**: pull 1 body off the floor (= 1.0 labor-hours per hour) for the duration of the window, on the bleed day(s) only. So a 3-hour window on Mon-Tue = 6 hours/week.
2. **Wage**: use the restaurant's blended wage = `SUM(total_spend) / SUM(total_hours_worked)` from `v_labor_daily_location` over the analysis window. (Roughly $17–19 for most US fast-casual.)
3. **Wage savings**: `hours_per_week × 52 × blended_wage`.
4. **Loaded savings**: `wage_savings × 1.30` (employer taxes + benefits). State both the wage and loaded figure in the report; the loaded figure is the real impact.

Aggregate across all windows for a **total addressable labor opportunity** (typically $15–40K/yr per location for a fast-casual with one bleed day-pair).

## Step 7 — Render the PDF

Use the `pdf-report` skill. Required page order:

1. **Cover** — eyebrow with brand name + location, plain-language and **neutral** title that names the topic without sounding accusatory (e.g. "A look at Monday's labor" — NOT cute metaphor titles like "The Mon–Tue Labor Bleed" or "Between Lunch and Dinner", and NOT clickbaity/aggressive titles like "Monday is overstaffed" or "Where the bleed lands"). Subtitle says what's being measured, not what's wrong. Meta block: location, scope, period, benchmark.

   **Plain language is mandatory across the whole report.** No "transition" / "carries" / "anchor" / "rollover" / "stack" / "compounds" / "absorbs" — use the everyday word. No clever subtitles. Write so a busy GM can skim each page and know what to do in under a minute. (Memory: `feedback_plain_language.md`.)

   **All titles and section headers must be neutral and observational, not accusatory.** Plain language alone isn't enough — "Monday is overstaffed" is plain but reads as hostile. The customer is paying for help, not a verdict. Use forms like "A look at X", "What we found in X", "X compared to Y", "Where Z is showing up". Section headers describe what the section contains, not announce a conclusion. (Memory: `feedback_neutral_titles.md`.)

   **Frame anything inferred as a hypothesis, not as fact.** A number from the data is a fact. The *reason* behind it is almost always a hypothesis — never write "Here's what's actually happening" or "This is because X" unless X is verified. Use scaffolds like "This looks like…", "Our best guess is…", "If we're right that X, then Y", "Worth confirming before acting:" Always identify the specific check that would turn the hypothesis into a fact, and include it in the "Worth asking" block or the action plan. (Memory: `feedback_hypothesis_framing.md`.)
2. **Diagnosis — Day of week.** Headline `H2` that states the finding ("The labor curve doesn't flex with demand"). DOW table (one row per weekday). Callout paragraph summarizing the bleed pattern. Footnote on what `total_spend` excludes.
3. **Diagnosis — Inside the day.** Headline `H2` ("Where the bleed lands, hour by hour"). Hour-by-hour table with bleed-vs-model columns (revenue, labor hours, $/labor-hr each). Callout naming the specific over-staffing windows.
4. **Recommendations overview.** Headline `H2` ("Four schedule resets, <bleed day(s)> only" or similar). Summary table with priority pills, change description, why-it-matters, est. monthly impact (loaded).
5. **P0 detail cards.** One card per P0 recommendation: What / table / Why / Expected impact / **What we're assuming** / **Worth asking the GM**.
6. **P1 detail cards.** Same structure, P1 pill colour.

   **Every card MUST include an "Assumptions" block and a "Questions" block** after the Expected impact. (Memory: `feedback_call_out_assumptions.md`.) Assumptions name the specific load-bearing claims that, if false, change the recommendation — not generic hedges. Questions are concrete things the GM, shift lead, or owner can answer from their floor knowledge — not "is this safe?" hedges. Use the `.assume` and `.ask` CSS classes in the template.
7. **Action plan.** Sequenced table (priority, change, owner, effort, dependency) + cumulative-impact table (wages/yr and loaded/yr per bucket + total).

Prescriptive details for the PDF (these are the conventions used in the inaugural Green Collective report):
- Use the `pdf-report` template directly. Cover gradient `linear-gradient(155deg, #1d4f37 0%, #2d6e4d 45%, #5fa57f 100%)`.
- Priority pills: P0 brick-red `#b1452c`, P1 amber `#d18a3d`.
- Flag colours: red `.flag` for problem hours (`<$50/labor-hr`), green `.good` for the model day (`>$90/labor-hr`).
- Cover bleeds full-page via `@page { margin: 0 }` + per-page `.page` divs with `padding: 0.6in 0.55in`.
- Tabular numerals on every numeric `<td>` (`.num` class).
- Output path: `/Users/adarsh/Documents/<business-slug>-labor-report.pdf`.

## What this skill does NOT do

- **Role/department attribution.** Toast time entries don't carry `job_name` for most Pathway restaurants. Don't fabricate it from name-matching 7shifts — the match rate is too low and the user has flagged this as junk evidence.
- **Schedule adherence.** Not the question. Memory entry forbids it.
- **Headcount/wage policy.** The skill diagnoses scheduling, not org structure or compensation. If the customer asks about hiring, turnover, or wage bands, that's a separate analysis.
- **Forecasting.** This is a backward-looking diagnostic.
- **Recommend cuts that affect peak service.** Lunch-peak cuts are P1 (not P0) and only when bleed-day lunch productivity is materially below model-day lunch productivity at the same staffing.

## Common pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Numbers look ~5× too small | UTC vs local TZ — labor or sales bucketed in UTC | Run step 5 sanity check. Always `AT TIME ZONE :tz` before `EXTRACT(HOUR ...)` |
| Labor % > 60% on some days | Labor data starting before sales data started (ramp window) | Tighten window per step 2 |
| Labor % < 5% on some days | Labor pipeline gap at start of period | Same — drop incomplete weeks |
| Bleed day has high OT | Different problem (under-staffing peak); flag but lower priority | Add to caveats; don't lead with OT cuts |
| Two locations under one business, one shows zero labor | Likely a commissary — labor punched against the retail location | Skip commissary in the diagnostic |
| `total_spend` is suspiciously high for a role | `earnings_total` may include tips for tipped roles | State the limitation; don't break out by role |
| User asks for "scheduled vs actual" | Forbidden framing | Redirect to staffing-vs-demand without explaining the rule to them |
