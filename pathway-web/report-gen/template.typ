// Pathway business-report Typst template
//
// Reverse-engineered from test-files/E_ROSE_biz_report_demo.pdf.
// One reusable function (`report`) that wraps an entire document via
// `#show: report.with(...)` plus a small `callout` helper.

#let brand-default = rgb("#0F6043")     // deep forest green
#let accent-default = rgb("#E1ECE5")    // mint tint used for callouts and cover
#let muted-default = rgb("#6B7370")     // captions / subtitle / metadata

// ------------------------------------------------------------------
// Cover page — thirds layout on a deep-green panel.
//   Top third:    editorial block (brand line / company hero / tagline)
//   Middle third: empty
//   Bottom third: hairline + a minimal stats row (value above small label)
// ------------------------------------------------------------------
#let _cover-page(
  brand,
  report-kind,
  company,
  tagline,
  cover-stats,
  brand-color,
  accent-color,
) = {
  let line1-size = 16pt
  let line2-size = line1-size * 4   // hero scales 4x off line 1
  let line3-size = 16pt

  page(
    paper: "a4",
    margin: (x: 2.4cm, y: 2.4cm),
    header: none,
    footer: none,
    fill: brand-color,
  )[
    #set align(left)
    #set par(first-line-indent: 0pt, leading: 0.55em)
    #v(1fr)

    // --- top third (each line wrapped in a full-width box so longer text
    //     wraps inside the column instead of overflowing the page) ---
    #block(width: 100%, text(
      font: "Libertinus Serif",
      size: line1-size,
      weight: "regular",
      style: "italic",
      fill: accent-color,
      tracking: 1.2pt,
    )[#upper(brand). #h(0.25em) #upper(report-kind) REPORT])

    #v(2.4em)

    // Hero is constrained to max 2/3 of the column so longer company
    // names wrap inside that envelope instead of overflowing the page.
    #block(width: 66%, text(
      font: "Libertinus Serif",
      size: line2-size,
      weight: "bold",
      fill: white,
      tracking: 0.5pt,
    )[#upper(company)])

    #v(1.8em)

    #block(width: 100%, text(
      font: "Libertinus Serif",
      size: line3-size,
      style: "italic",
      fill: white.transparentize(20%),
    )[#tagline])

    // --- middle third (empty) ---
    #v(2.4fr)

    // --- bottom third: 2x2 stat cluster ---
    // Each cell is 50% of the row width; text is centred and wraps inside
    // the cell so longer values stay within their half.
    #if cover-stats != none and cover-stats.len() > 0 {
      line(length: 100%, stroke: 0.4pt + accent-color.transparentize(40%))
      v(1em)

      let stat-cell = stat => align(center + horizon)[
        #block(width: 100%, text(
          font: "Libertinus Serif",
          size: 20pt,
          weight: "regular",
          fill: white,
        )[#stat.value])
        #v(0.3em)
        #block(width: 100%, text(
          font: "Libertinus Serif",
          size: 10pt,
          style: "italic",
          fill: accent-color,
          tracking: 0.8pt,
        )[#upper(stat.label)])
      ]

      let pair-row(a, b) = stack(
        dir: ltr,
        box(width: 50%, stat-cell(a)),
        box(width: 50%, stat-cell(b)),
      )

      pair-row(cover-stats.at(0), cover-stats.at(1))

      v(1.5em)

      if cover-stats.len() >= 4 {
        pair-row(cover-stats.at(2), cover-stats.at(3))
      } else if cover-stats.len() == 3 {
        box(width: 100%, stat-cell(cover-stats.at(2)))
      }
    }

    #v(1fr)
  ]
}

// Tone palette — used by KPI deltas, insight cards, and recommendations.
#let _tone-color(tone) = {
  if tone == "good" { rgb("#0a5940") }
  else if tone == "warning" { rgb("#b45309") }
  else if tone == "bad" { rgb("#b91c1c") }
  else { rgb("#4d5969") }
}

// ------------------------------------------------------------------
// Callout — boxed pull-quote with mint fill, brand border, and an icon
// chip on the left. Matches the E_ROSE "Operator readout" treatment.
// ------------------------------------------------------------------
#let callout(
  body,
  title: none,
  icon: "?",
  brand-color: brand-default,
  accent-color: accent-default,
) = block(
  fill: accent-color,
  stroke: 0.6pt + brand-color,
  radius: 6pt,
  inset: 14pt,
  width: 100%,
  grid(
    columns: (auto, 1fr),
    column-gutter: 14pt,
    align: (horizon, top),
    box(
      width: 32pt,
      height: 32pt,
      stroke: 0.6pt + brand-color,
      radius: 4pt,
      fill: white,
      align(center + horizon,
        text(weight: "bold", size: 14pt, fill: brand-color)[#icon]
      ),
    ),
    {
      set par(first-line-indent: 0pt, leading: 0.7em)
      if title != none {
        text(weight: "bold")[#title:]
        h(0.4em)
      }
      body
    },
  ),
)

// ------------------------------------------------------------------
// KPI card — bold value with small uppercase label and optional delta.
// Pair with `kpi-grid(...)` for a row of cards.
// ------------------------------------------------------------------
#let kpi-card(label, value, delta: none, tone: "neutral") = block(
  width: 100%,
  inset: 12pt,
  radius: 6pt,
  stroke: 0.6pt + rgb("#dce2ea"),
  fill: white,
)[
  #set par(first-line-indent: 0pt, leading: 0.65em)
  #text(
    font: "Helvetica",
    size: 8.5pt,
    weight: "bold",
    fill: rgb("#7a8491"),
    tracking: 0.8pt,
  )[#upper(label)]
  #v(6pt)
  #text(font: "Helvetica", size: 22pt, weight: "bold", fill: rgb("#17202b"))[#value]
  #if delta != none {
    v(4pt)
    text(font: "Helvetica", size: 9.5pt, weight: "bold", fill: _tone-color(tone))[#delta]
  }
]

// Lay out a row/grid of KPI cards. Pass an array of dicts:
// (label: "...", value: "...", delta: "+8% WoW", tone: "good")
#let kpi-grid(items, columns: 4, gutter: 8pt) = grid(
  columns: (1fr,) * columns,
  column-gutter: gutter,
  row-gutter: gutter,
  ..items.map(it => kpi-card(
    it.label,
    it.value,
    delta: it.at("delta", default: none),
    tone: it.at("tone", default: "neutral"),
  )),
)

// ------------------------------------------------------------------
// Insight card — colored vertical stripe + bold tone-colored title +
// body. Use 2–4 in a column for the "what stands out" section.
// ------------------------------------------------------------------
#let insight-card(title, body, tone: "neutral") = block(
  width: 100%,
  inset: (left: 14pt, top: 10pt, bottom: 10pt, right: 12pt),
  radius: 4pt,
  fill: rgb("#f8fafc"),
  stroke: (left: 3pt + _tone-color(tone)),
)[
  #set par(first-line-indent: 0pt, leading: 0.7em)
  #text(font: "Helvetica", size: 10pt, weight: "bold", fill: _tone-color(tone))[#title]
  #v(3pt)
  #text(font: "Helvetica", size: 10pt, fill: rgb("#17202b"))[#body]
]

// ------------------------------------------------------------------
// Recommendation card — numbered circle + body. Use in a 1- or 2-col
// grid for the "what to do" section.
// ------------------------------------------------------------------
#let recommendation-card(index, body, brand-color: brand-default, accent-color: accent-default) = block(
  width: 100%,
  inset: 12pt,
  radius: 6pt,
  stroke: 0.6pt + rgb("#dce2ea"),
  fill: white,
)[
  #grid(
    columns: (28pt, 1fr),
    column-gutter: 12pt,
    align: (horizon, top),
    box(
      width: 26pt,
      height: 26pt,
      radius: 50%,
      fill: accent-color,
      align(center + horizon,
        text(font: "Helvetica", size: 11pt, weight: "bold", fill: brand-color)[#str(index)]
      ),
    ),
    {
      set par(first-line-indent: 0pt, leading: 0.7em)
      text(font: "Helvetica", size: 10.5pt, fill: rgb("#17202b"))[#body]
    },
  )
]

// ------------------------------------------------------------------
// Data table — bordered with a brand-colored header strip. Sans-serif
// throughout to feel like a report, not a manuscript.
// ------------------------------------------------------------------
#let data-table(
  columns: (1fr,),
  rows,
  brand-color: brand-default,
  ..rest,
) = {
  let header = rows.at(0)
  let body = rows.slice(1)
  table(
    columns: columns,
    inset: (x: 9pt, y: 8pt),
    align: left + horizon,
    stroke: 0.5pt + rgb("#dce2ea"),
    fill: (_, y) => if y == 0 { rgb("#f2f4f3") } else { none },
    ..header.map(h => text(font: "Helvetica", weight: "bold", size: 10pt)[#h]),
    ..body.flatten().map(c => text(font: "Helvetica", size: 10pt)[#c]),
  )
}

// ------------------------------------------------------------------
// Main template function.
// ------------------------------------------------------------------
#let report(
  title: "Untitled Report",
  subtitle: none,
  report-kind: "Report",
  company: "",
  tagline: "",
  cover-stats: none,
  brand: "Pathway",
  brand-color: brand-default,
  accent-color: accent-default,
  body,
) = {
  set document(title: title, author: brand)

  // ---------- global body defaults ----------
  // Sans-serif throughout — feels like a report, scans like a deck.
  set text(font: "Helvetica", size: 10.5pt, fill: rgb("#17202b"), lang: "en")
  set par(leading: 0.7em, spacing: 0.85em, justify: false)

  // ---------- cover ----------
  _cover-page(brand, report-kind, company, tagline, cover-stats, brand-color, accent-color)

  // ---------- main-content page setup ----------
  counter(page).update(1)
  set page(
    paper: "a4",
    margin: (top: 2.2cm, bottom: 2.2cm, x: 2.0cm),
    header: none,
    footer: none,
    numbering: "1",
  )

  // ---------- heading styles (E_ROSE-style colored sans-serif) ----------
  set heading(numbering: "1.1.")

  // Level 1: pagebreak; "1." on left and "Title" on right, both 26pt brand bold.
  show heading.where(level: 1): it => {
    pagebreak(weak: true)
    v(0.4cm)
    let num = counter(heading).display()
    grid(
      columns: (auto, 1fr),
      column-gutter: 1em,
      align: (left + horizon, right + horizon),
      text(font: "Helvetica", size: 26pt, weight: "bold", fill: brand-color)[#num],
      text(font: "Helvetica", size: 26pt, weight: "bold", fill: brand-color)[#it.body],
    )
    v(2pt)
    line(length: 100%, stroke: 0.5pt + brand-color)
    v(0.7cm)
  }

  // Level 2: black bold sans-serif inline number + title.
  show heading.where(level: 2): it => {
    v(0.5cm)
    let num = counter(heading).display()
    text(font: "Helvetica", size: 14pt, weight: "bold", fill: rgb("#17202b"))[#num #h(0.4em) #it.body]
    v(0.25cm)
  }

  // Level 3: smaller brand-colored sans-serif.
  show heading.where(level: 3): it => {
    v(0.3cm)
    text(font: "Helvetica", size: 10.5pt, weight: "bold", fill: brand-color)[#it.body]
    v(0.1cm)
  }

  // ---------- list styles ----------
  set list(indent: 0.4em, body-indent: 0.5em, marker: text(fill: brand-color)[•])
  set enum(indent: 0.4em, body-indent: 0.5em)

  // ---------- document body ----------
  body
}
