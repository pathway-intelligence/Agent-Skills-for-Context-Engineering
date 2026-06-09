---
name: patty-pdf-reports
description: Build a polished Pathway/Patty customer-facing PDF report using Patty MCP data and a one-shot ReportLab execute_code workflow. Use when asked to make a PDF, report, deliverable, audit, recap, recommendation, implementation plan, or customer-ready analysis from Patty data.
version: 1.0.0
metadata:
  hermes:
    tags: [patty, reports, pdf, reportlab, pathway]
    requires_toolsets: [code_execution]
    requires_tools: [execute_code]
---

# Patty PDF Reports

Use this skill when the user asks Patty to create a customer-facing PDF report, deliverable, audit, recap, implementation plan, recommendation, or polished analysis.

## Required Flow

1. Fetch real data with Patty MCP tools first.
2. Write the full ReportLab Python generator as one complete script.
3. Run the script with `execute_code`.
4. Save the finished PDF under `/tmp/`.
5. Reply with the downloadable media path in this exact form:

```text
MEDIA:/tmp/<clear-report-name>.pdf
```

Do not start with `write_file`, terminal commands, shell rendering, HTML, headless Chrome, or `render.sh`. The normal path is `execute_code` because it runs in the Hermes Python environment with ReportLab available and avoids PATH/dependency drift.

Only fall back to `write_file` plus terminal if an `execute_code` call is blocked by sandbox consent, timeout, or a tool/runtime failure. If you fall back, state the reason briefly.

## Report Standard

The report should feel like a Pathway house report:

- Deep-green cover page with a short thesis, prepared-for line, and 3-4 headline metrics.
- Numbered sections after the cover.
- One idea per page or section.
- Plain operator language.
- Action-oriented headlines that say the move or outcome, not just the topic.
- Short ledes with exactly one highlighted fact or number.
- KPI strips, band tables, compact data tables, ranked lists, sage/amber callouts, and simple timelines when useful.
- Honest numbers only. Every number must be returned by a Patty tool, supplied by the user, or clearly labeled as an assumption.

Never fabricate restaurant IDs, business IDs, sales, labor, purchases, inventory, or recipe facts. If a number cannot be verified cleanly, drop it or label the limitation.

## Voice Rules

- Lead with the goal and the prize.
- Use five-second operator language.
- Cut filler and meta narration.
- Do not restate a table in prose.
- Pair recommendations with a trigger and a way back.
- For action plans, use Timing - Action - Owner.
- Put methodology, baseline definitions, and caveats in small footnotes, not in the main cells.

Good headings:

- "Raise the top-item prices."
- "Add Wednesday lunch after the winners are protected."
- "Protect the downside with a two-week stop rule."

Weak headings:

- "Pricing lever"
- "Wednesday expansion"
- "Risk section"

## ReportLab Pattern

Use `execute_code` with one complete Python script. Keep all data embedded in the script as dictionaries/lists from Patty MCP tool outputs or user-provided values.

Minimal structure:

```python
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)

OUT = "/tmp/patty-report.pdf"

GREEN_DEEP = colors.HexColor("#173a29")
GREEN = colors.HexColor("#1f4a33")
CREAM = colors.HexColor("#f6f3ea")
SAGE = colors.HexColor("#edf1e6")
AMBER = colors.HexColor("#bd8f2e")
RED = colors.HexColor("#b0392c")
INK = colors.HexColor("#232622")
RULE = colors.HexColor("#e4e1d6")

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(
    name="CoverTitle",
    parent=styles["Title"],
    fontName="Times-Bold",
    fontSize=30,
    leading=34,
    textColor=CREAM,
    alignment=TA_LEFT,
))
styles.add(ParagraphStyle(
    name="SectionTitle",
    parent=styles["Heading1"],
    fontName="Times-Bold",
    fontSize=22,
    leading=26,
    textColor=GREEN,
))
styles.add(ParagraphStyle(
    name="Lede",
    parent=styles["BodyText"],
    fontName="Times-Italic",
    fontSize=12,
    leading=16,
    textColor=INK,
))

doc = SimpleDocTemplate(
    OUT,
    pagesize=letter,
    rightMargin=0.75 * inch,
    leftMargin=0.75 * inch,
    topMargin=0.65 * inch,
    bottomMargin=0.65 * inch,
)

story = []

# Cover
story.append(Paragraph("Report title with the actual move", styles["CoverTitle"]))
story.append(Spacer(1, 0.2 * inch))
story.append(Paragraph("Prepared for Customer - Prepared by Patty", styles["BodyText"]))
story.append(PageBreak())

# Section
story.append(Paragraph("1. Raise the top-item prices.", styles["SectionTitle"]))
story.append(Paragraph("Lead with the goal, then the one number that matters.", styles["Lede"]))
story.append(Spacer(1, 0.18 * inch))
table = Table(
    [["Metric", "Current", "Move"],
     ["Lunch orders/day", "42", "Protect winners first"],
     ["Kitchen overtime", "6.5 hrs", "Watch two-week average"]],
    colWidths=[2.0 * inch, 1.4 * inch, 2.6 * inch],
)
table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), GREEN),
    ("TEXTCOLOR", (0, 0), (-1, 0), CREAM),
    ("GRID", (0, 0), (-1, -1), 0.25, RULE),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
    ("FONTSIZE", (0, 0), (-1, -1), 9),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SAGE]),
]))
story.append(table)

doc.build(story)
print(f"MEDIA:{OUT}")
```

Replace the sample content with real report content before running.

## Verification

Before final reply:

1. Confirm the PDF path is under `/tmp/`.
2. Confirm `execute_code` completed without errors.
3. Confirm the script printed `MEDIA:/tmp/...pdf`.
4. Sanity-check every page logically: no fabricated values, no orphaned sections, no unverified claims.

If the user asks for tweaks, rerun the full ReportLab script through `execute_code` and return the updated `MEDIA:` link.
