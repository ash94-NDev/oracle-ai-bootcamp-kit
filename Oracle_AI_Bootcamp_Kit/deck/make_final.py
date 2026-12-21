"""Trim the backed-up 32-slide deck, validate it, then replace the working deck.

Edit SLIDE_ORDER to remove or reorder entries. Merged entries name a builder
and list the source-slide numbers whose notes and evidence it uses.
"""

SLIDE_ORDER = [
    1, 9, ("channels", 10, 11), ("profit", 12, 13), 15,
    ("comments", 17, 18), 2, 3, 4, 6, 19, ("patches", 20, 21, 5),
    22, ("scores", 23, 24), 27, 28, ("misses", 29, 30),
    ("refusals", 31), 32, 14, 16,
]

import csv
import hashlib
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

sys.dont_write_bytecode = True

from lxml import etree
from PIL import ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import (
    XL_AXIS_CROSSES, XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION,
)
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt


HERE = Path(__file__).resolve().parent
BACKUP = HERE / "demo_deck_32_slides_BACKUP.pptx"
OUT = HERE / "demo_deck.pptx"
REVIEW = HERE / "analysis" / "failure_review.csv"
ORIGINAL_SHA256 = "BFE241B2263804FAB6CED295111A0BB5F4F98DE7F4A5E41F2042F8E1452481EB"

BG, PANEL, PANEL_ALT = "070B19", "111522", "1B1F2B"
INK, MUTED, BORDER = "E5E9F5", "9AA6C2", "202636"
VIOLET, VIOLET_LIGHT, VIOLET_MUTED = "A78BFA", "B99CFF", "665782"
AMBER = "D97706"
FONT = "Segoe UI"
MARGIN, WIDTH = 0.9, 11.533


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest().upper()


def check_locks():
    for name in ("~$demo_deck.pptx", "~$demo_deck_final.pptx",
                 "~$demo_deck_32_slides_BACKUP.pptx"):
        if (HERE / name).exists():
            raise RuntimeError(f"PowerPoint lock exists: {name}")


def rgb(value):
    return RGBColor.from_string(value)


def text(slide, x, y, w, h, value, size=16, bold=False, color=INK,
         align=PP_ALIGN.LEFT):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Inches(0)
    frame.margin_top = frame.margin_bottom = Inches(0.02)
    para = frame.paragraphs[0]
    para.alignment = align
    para.space_after = Pt(0)
    run = para.add_run()
    run.text = value
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    return shape


def box(slide, x, y, w, h, fill=PANEL, line=BORDER, radius=True,
        value=None, size=16, bold=False, color=INK, align=PP_ALIGN.LEFT,
        inset=0.12):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.shadow.inherit = False
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    if line:
        shape.line.color.rgb = rgb(line)
        shape.line.width = Pt(1.5)
    else:
        shape.line.fill.background()
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.margin_left = frame.margin_right = Inches(inset)
    frame.margin_top = frame.margin_bottom = Inches(0.035)
    if value is not None:
        para = frame.paragraphs[0]
        para.alignment = align
        para.space_after = Pt(0)
        run = para.add_run()
        run.text = value
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = rgb(color)
    return shape


def strip(slide, value, y=6.30, h=0.62, size=16, amber=False):
    return box(slide, MARGIN, y, WIDTH, h, fill=PANEL_ALT,
               line=AMBER if amber else None, value=value,
               size=size, bold=True, inset=0.16)


def new_slide(prs, title, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(BG)
    text(slide, MARGIN, 0.35, WIDTH, 1.38, title, size=32, bold=True)
    box(slide, MARGIN, 1.78, 0.58, 0.045, fill=VIOLET, line=None, radius=False)
    text(slide, 11.433, 7.08, 1.0, 0.30, str(page), size=14,
         color=MUTED, align=PP_ALIGN.RIGHT)
    return slide


def set_notes(slide, value):
    slide.notes_slide.notes_text_frame.text = value


def append_notes(slide, value):
    frame = slide.notes_slide.notes_text_frame
    frame.text = frame.text + "\n\n" + value


def table(slide, x, y, widths, heights, rows, size=14):
    shape = slide.shapes.add_table(
        len(rows), len(widths), Inches(x), Inches(y),
        Inches(sum(widths)), Inches(sum(heights)),
    )
    grid = shape.table
    grid.first_row = False
    grid.horz_banding = False
    for i, width in enumerate(widths):
        grid.columns[i].width = Inches(width)
    for i, height in enumerate(heights):
        grid.rows[i].height = Inches(height)
    for r, values in enumerate(rows):
        for c, value in enumerate(values):
            cell = grid.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb("0B1226" if r == 0 else PANEL)
            cell.margin_left = cell.margin_right = Inches(0.045)
            cell.margin_top = cell.margin_bottom = Inches(0.035)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            frame = cell.text_frame
            frame.word_wrap = True
            frame.margin_left = frame.margin_right = Inches(0.045)
            frame.margin_top = frame.margin_bottom = Inches(0.035)
            para = frame.paragraphs[0]
            para.space_after = Pt(0)
            run = para.add_run()
            run.text = value
            run.font.name = FONT
            run.font.size = Pt(size)
            run.font.bold = r == 0
            run.font.color.rgb = rgb(INK)
    return shape


def source_chart(slide):
    charts = [shape.chart for shape in slide.shapes if shape.has_chart]
    if len(charts) != 1:
        raise ValueError("Expected exactly one source chart.")
    chart = charts[0]
    categories = [str(category.label) for category in chart.plots[0].categories]
    series = [(item.name, list(item.values)) for item in chart.series]
    return categories, series


def chart(slide, source, x, y, w, h, horizontal=False):
    categories, series = source_chart(source)
    data = CategoryChartData()
    data.categories = categories
    for name, values in series:
        data.add_series(name, values)
    kind = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    shape = slide.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), data)
    result = shape.chart
    result.has_title = False
    for element in (result._chartSpace, result._chartSpace.chart.plotArea):
        props = etree.Element(qn("c:spPr"))
        solid = etree.SubElement(props, qn("a:solidFill"))
        etree.SubElement(solid, qn("a:srgbClr")).set("val", BG)
        border = etree.SubElement(props, qn("a:ln"))
        etree.SubElement(border, qn("a:noFill"))
        tx = element.find(qn("c:txPr"))
        if tx is None:
            element.append(props)
        else:
            element.insert(element.index(tx), props)
    result.font.name = FONT
    result.font.size = Pt(14)
    result.font.color.rgb = rgb(INK)
    result.has_legend = len(series) > 1
    if result.has_legend:
        result.legend.position = XL_LEGEND_POSITION.BOTTOM
        result.legend.include_in_layout = False
    result.value_axis.minimum_scale = 0
    result.value_axis.has_major_gridlines = True
    result.value_axis.major_gridlines.format.line.color.rgb = rgb(BORDER)
    for axis in (result.value_axis, result.category_axis):
        axis.tick_labels.font.name = FONT
        axis.tick_labels.font.size = Pt(14)
        axis.tick_labels.font.color.rgb = rgb(INK)
    if horizontal:
        result.category_axis.reverse_order = True
        result.value_axis.crosses = XL_AXIS_CROSSES.MAXIMUM
    plot = result.plots[0]
    plot.gap_width = 85
    plot.has_data_labels = True
    plot.data_labels.font.size = Pt(14)
    plot.data_labels.font.color.rgb = rgb(INK)
    plot.data_labels.number_format = '0.0"%"'
    plot.data_labels.number_format_is_linked = False
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    for i, item in enumerate(plot.series):
        item.format.fill.solid()
        item.format.fill.fore_color.rgb = rgb(VIOLET_LIGHT if i == 0 else VIOLET_MUTED)
        item.format.line.fill.background()
    return shape


def source_text(slide, fragment):
    matches = [shape.text for shape in slide.shapes
               if shape.has_text_frame and fragment in shape.text]
    if len(matches) != 1:
        raise ValueError(f"Expected one source text matching {fragment!r}, found {len(matches)}.")
    return matches[0]


def source_table(slide):
    matches = [shape.table for shape in slide.shapes if shape.has_table]
    if len(matches) != 1:
        raise ValueError("Expected exactly one source table.")
    return [[cell.text for cell in row.cells] for row in matches[0].rows]


def require_exact(slide, value):
    if not any(shape.has_text_frame and shape.text == value for shape in slide.shapes):
        raise ValueError(f"Source slide does not contain {value!r}.")


def metric(slide, x, y, w, value, label):
    box(slide, x, y, w, 1.12)
    text(slide, x + 0.18, y + 0.17, 2.20, 0.70, value, size=31, bold=True)
    text(slide, x + 2.48, y + 0.16, w - 2.65, 0.83, label, size=16, bold=True)


def build_channels(prs, source, page, review):
    a, b = source
    s = new_slide(prs, "Direct Sales and Partners bring 85.8% of sales, and the USA 53.9%", page)
    for value in ("53.9%", "15.3%", "$31.16M"):
        require_exact(b, value)
    chart(s, a, 0.92, 2.00, 6.05, 4.12, horizontal=True)
    metric(s, 7.24, 2.10, 5.19, "53.9%", "USA share of sales")
    metric(s, 7.24, 3.38, 5.19, "15.3%", "Lithium Electric Golf Caddy")
    metric(s, 7.24, 4.66, 5.19, "$31.16M", "Baseball sales")
    strip(s, source_text(a, "Catalog has no sales rows"), amber=True)
    return s


def build_profit(prs, source, page, review):
    a, b = source
    s = new_slide(prs, "Profit and margin cover the sales rows with known cost", page)
    items = [("$20.12M", "Profit"), ("20.6%", "Costed-sales margin"),
             ("916,039", "Rows with a cost")]
    for value, label in items:
        require_exact(a, value)
    gap = 0.22
    width = (WIDTH - 2 * gap) / 3
    for i, (value, label) in enumerate(items):
        x = MARGIN + i * (width + gap)
        box(s, x, 2.25, width, 1.65)
        text(s, x + 0.18, 2.43, width - 0.36, 0.75, value, size=38, bold=True)
        text(s, x + 0.18, 3.30, width - 0.36, 0.42, label, size=16)
    text(s, MARGIN, 4.48, WIDTH, 0.67,
         source_text(b, "Descriptive: average"), size=19, bold=True)
    strip(s, source_text(a, "2,804 rows"), amber=True)
    return s


def build_comments(prs, source, page, review):
    a, b = source
    s = new_slide(prs, source_text(b, "Negative labels were"), page)
    labels = [source_text(a, "44 unique comments"), source_text(a, "Labels to 4,500 rows"),
              "Compare by affinity card"]
    source_text(a, "Sentiment by card")
    gap = 0.25
    width = (WIDTH - 2 * gap) / 3
    for i, label in enumerate(labels):
        box(s, MARGIN + i * (width + gap), 1.98, width, 0.65,
            fill=PANEL_ALT, line=VIOLET, value=label, size=16, bold=True,
            align=PP_ALIGN.CENTER)
        if i < 2:
            arrow = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW,
                                       Inches(MARGIN + (i + 1) * width + i * gap + 0.035),
                                       Inches(2.22), Inches(0.18), Inches(0.16))
            arrow.fill.solid()
            arrow.fill.fore_color.rgb = rgb(VIOLET)
            arrow.line.fill.background()
    chart(s, b, 1.03, 2.75, 11.25, 2.88)
    text(s, MARGIN, 5.72, WIDTH, 0.40, source_text(b, "Repeated comments"), size=16)
    strip(s, source_text(b, "sentiment 11/12"), amber=True)
    return s


def labelled(slide, x, y, label, value, h, width=5.28, size=14):
    box(slide, x, y, 1.16, 0.35, fill=PANEL_ALT, line=VIOLET,
        value=label, size=14, bold=True, align=PP_ALIGN.CENTER, inset=0.03)
    text(slide, x + 1.28, y, width - 1.28, h, value, size=size)


def build_patches(prs, source, page, review):
    a, b, c = source
    s = new_slide(prs, "R4: the evidence was found, the assistant still refused; the patches hid it", page)
    r4 = source_text(a, "What database version and tool").splitlines()
    x1 = source_text(a, "Who is the CEO").splitlines()
    left, right = 1.05, 6.96
    text(s, left, 1.96, 5.10, 0.36, "R4 · false refusal", size=18, bold=True)
    text(s, right, 1.96, 5.10, 0.36, "X1 · correct refusal", size=18, bold=True)
    labelled(s, left, 2.43, "Question", r4[0], 0.74)
    labelled(s, left, 3.22, "Answer", "NOT FOUND", 0.39)
    labelled(s, left, 3.68, "Expected", r4[2].removeprefix("Correct: "), 0.68)
    labelled(s, left, 4.45, "Issue", "Evidence found but not used.", 0.48)
    labelled(s, left, 5.04, "Old patch",
             "Retry after a refusal on install, database, version or tool questions.", 0.80)
    labelled(s, right, 2.43, "Question", x1[0], 0.74)
    labelled(s, right, 3.22, "Answer", "NOT FOUND", 0.39)
    labelled(s, right, 3.68, "Expected", "Refuse: the documents identify no CEO.", 0.66)
    labelled(s, right, 4.45, "Issue", "The premise is unsupported.", 0.48)
    labelled(s, right, 5.04, "Old patch",
             "Fictional + sample schema + CEO → refuse.", 0.80)
    strip(s, "Both patches were written around the test questions.", amber=True)
    return s


GROUNDING_NOTE = (
    "Normal grounding is one rule for every document question. The assistant is told to "
    "answer only from the retrieved passages, to tag each claim with its source, and to "
    "say NOT FOUND when the passages do not support the answer. Before, X1 was refused "
    "by a keyword rule (fictional + sample schema + CEO). Now no passage names a CEO "
    "of the fictional company, so the general rule produces NOT FOUND without any special "
    "case. This depends on the small model following the rule; one run per configuration."
)


def build_scores(prs, source, page, review):
    a, b = source
    s = new_slide(prs, "Scores held; retries added time but did not change answers", page)
    text(s, 0.96, 1.96, 5.45, 0.40, "Did the scores hold?", size=19, bold=True)
    text(s, 6.83, 1.96, 5.42, 0.40, "Did retry help?", size=19, bold=True)
    original = source_table(a)
    table(s, 0.92, 2.43, [1.73, 1.10, 1.15, 1.41], [0.76, 0.79, 0.79, 0.79],
          original)
    right = source_table(b)
    right[0] = ["Set", "Score", "Retry", "Changed", "Made-up", "Mean time"]
    table(s, 6.78, 2.43, [1.08, 0.69, 0.69, 1.04, 1.08, 1.07],
          [0.76, 0.79, 0.79, 0.79], right)
    text(s, MARGIN, 5.62, WIDTH, 0.30,
         "Score/time: without → with; retry: tried / accepted. Small sets; one run; "
         "seen user set; agent-written expectations.", size=14)
    text(s, MARGIN, 5.96, WIDTH, 0.30,
         "Held-out: 11 full, 1 partial.  Grounding = answer only from the passages found, "
         "with a source tag.", size=14)
    text(s, MARGIN, 6.30, WIDTH, 0.30,
         "X1 is now refused by the normal rule: if the documents do not say it, "
         "the answer is NOT FOUND.", size=14)
    strip(s, "9 retries tried, 0 accepted. Retry stays off.", y=6.70, h=0.34, size=14)
    return s


def build_misses(prs, source, page, review):
    s = new_slide(prs, "U3 and U1: two ways the answer slipped away", page)
    left, right = 1.05, 6.96
    text(s, left, 1.95, 5.10, 0.34, "U3 · RPO and revenue", size=18, bold=True)
    text(s, right, 1.95, 5.10, 0.34, "U1 · capex", size=18, bold=True)
    labelled(s, left, 2.36, "Question", review["U3"]["question"], 0.98)
    labelled(s, left, 3.39, "Answer", review["U3"]["assistant_answer"], 0.35)
    labelled(s, left, 3.79, "Filing",
             "$638bn RPO; $67,357m revenue. Expected: 12% in 12 months; 34% each in "
             "months 13–36 and 37–60; rest later.", 0.96)
    labelled(s, left, 4.80, "Search",
             "10-K: found #282, #184, #292, #241, #15; missed #204, #267.", 0.72)
    labelled(s, left, 5.55, "Diagnosis", "Revenue missed; supported facts unused.", 0.55)
    labelled(s, left, 6.14, "Grader", "Relevant source: “12 %” vs expected “12%”.", 0.62)
    labelled(s, right, 2.36, "Question", review["U1"]["question"], 0.98)
    labelled(s, right, 3.39, "Answer", review["U1"]["assistant_answer"], 0.35)
    labelled(s, right, 3.79, "Filing",
             "$21.2bn FY2025 → $55.7bn FY2026; upward trend expected to continue. "
             "No numeric forecast identified.", 0.96)
    labelled(s, right, 4.80, "Search",
             "10-K: found #416, #184, #179, #0, #15; missed #240, #241.", 0.72)
    labelled(s, right, 5.55, "Diagnosis", "The relevant passages were not retrieved.", 0.55)
    labelled(s, right, 6.14, "Expected", "Expected refusal was partly wrong.", 0.62)
    return s


def build_refusals(prs, source, page, review):
    s = new_slide(prs, "U2, U4 and U5: one missed a warning, two refusals hold up", page)
    rows = [["Question", "Assistant answer", "What the documents say or miss", "Verdict"]]
    rows.extend([
        [review["U2"]["question"], review["U2"]["assistant_answer"],
         "Existing SH is removed and replaced; warning retrieved.", "Miss: warning unused."],
        [review["U4"]["question"], review["U4"]["assistant_answer"],
         "No confirmation that scripts work unchanged in the cloud.", "Refusal defensible."],
        [review["U5"]["question"], review["U5"]["assistant_answer"],
         "No third amendment identified in the filing.", "Refusal defensible."],
    ])
    table(s, MARGIN, 2.12, [4.52, 1.35, 3.75, 1.913],
          [0.80, 1.18, 1.18, 1.18], rows, size=14)
    strip(s, "U2: the warning was retrieved but not used.", amber=True)
    return s


BUILDERS = {
    "channels": build_channels, "profit": build_profit, "comments": build_comments,
    "patches": build_patches, "scores": build_scores, "misses": build_misses,
    "refusals": build_refusals,
}


def footer(slide, old, new):
    matches = [shape for shape in slide.shapes
               if shape.has_text_frame and shape.text.strip() == str(old)
               and shape.left > Inches(10) and shape.top > Inches(6.5)]
    if len(matches) != 1:
        raise ValueError(f"Could not identify page number on source slide {old}.")
    matches[0].text_frame.paragraphs[0].runs[0].text = str(new)


def change_text(shape, value, size=None):
    runs = shape.text_frame.paragraphs[0].runs
    if len(runs) != 1 or len(shape.text_frame.paragraphs) != 1:
        raise ValueError("Expected a single-run text shape.")
    runs[0].text = value
    if size is not None:
        runs[0].font.size = Pt(size)


def revise_overview(slide):
    change_text(slide.shapes[0], "Found it. Didn't use it.")
    subtitle = slide.shapes[3]
    change_text(subtitle, "Search mostly finds the passage; the small model does not "
                "reliably use what it finds.", size=16)
    subtitle.top = Inches(1.97)
    subtitle.height = Inches(0.38)
    text(slide, MARGIN, 2.36, WIDTH, 0.28,
         "Categories overlap; two refusals are defensible.", size=14, color=MUTED)
    append_notes(slide, "The subtitle summarizes these selected cases, not a measured "
                 "population-wide search or model reliability rate; each saved run was singular.")


def revise_takeaways(slide):
    target = next(shape for shape in slide.shapes if shape.has_text_frame
                  and shape.text == "Proposed, not shipped; no effect has been measured.")
    change_text(target, "Proposed, not shipped; no effect has been measured. "
                "Found it. Didn't use it: the next fixes make the assistant use what it finds.",
                size=16)
    target.top = Inches(6.18)
    target.height = Inches(0.84)


def text_signature(slide, excluded_page):
    result = []
    for shape in slide.shapes:
        if shape.has_text_frame:
            if (shape.text.strip() == str(excluded_page) and shape.left > Inches(10)
                    and shape.top > Inches(6.5)):
                continue
            result.append(("text", shape.text))
        if shape.has_table:
            result.append(("table", tuple(tuple(cell.text for cell in row.cells)
                                           for row in shape.table.rows)))
    return tuple(result)


def geometry(slide, number):
    fonts, failures = {}, []

    def check(frame, width, height, where):
        if not any(paragraph.text for paragraph in frame.paragraphs):
            return
        available = (width - frame.margin_left - frame.margin_right) / 914400 * 96
        vertical = (height - frame.margin_top - frame.margin_bottom) / 914400 * 96
        used = 0
        for para in frame.paragraphs:
            if not para.text:
                continue
            size = max((run.font.size.pt for run in para.runs if run.font.size), default=18)
            bold = any(run.font.bold for run in para.runs)
            key = (round(size * 96 / 72), bold)
            if key not in fonts:
                font_path = r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf"
                fonts[key] = ImageFont.truetype(font_path, key[0])
            font = fonts[key]
            lines = 0
            for explicit in re.split(r"[\n\v]", para.text):
                line = ""
                for word in explicit.split():
                    candidate = (line + " " + word).strip()
                    if font.getlength(candidate) * 1.15 > available and line:
                        lines += 1
                        line = word
                    else:
                        line = candidate
                    if font.getlength(word) * 1.15 > available:
                        failures.append(f"{where}: word too wide: {word!r}")
                lines += 1
            used += lines * size * 96 / 72 * 1.2
            if para.space_after:
                used += para.space_after.pt * 96 / 72
        if used > vertical + 1:
            failures.append(f"{where}: needs {used / 96:.2f}in, has {vertical / 96:.2f}in")

    for i, shape in enumerate(slide.shapes, 1):
        if shape.has_text_frame:
            check(shape.text_frame, shape.width, shape.height, f"slide {number} shape {i}")
        if shape.has_table:
            for r, row in enumerate(shape.table.rows):
                for c, cell in enumerate(row.cells):
                    check(cell.text_frame, shape.table.columns[c].width, row.height,
                          f"slide {number} table {r + 1},{c + 1}")
    return failures


def pictures(shapes):
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            yield shape
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from pictures(shape.shapes)


def visible_strings(slide):
    values = []
    for shape in slide.shapes:
        if shape.has_text_frame:
            values.append(shape.text)
        if shape.has_table:
            values.extend(cell.text for row in shape.table.rows for cell in row.cells)
    return values


def validate_special_slide(slide, entry, review, source_slides, original_signatures, page):
    if entry == 27:
        title = "Found it. Didn't use it."
        subtitle = ("Search mostly finds the passage; the small model does not "
                    "reliably use what it finds.")
        if title not in visible_strings(slide) or subtitle not in visible_strings(slide):
            raise ValueError("Overview title or subtitle is missing.")
        old = Counter(original_signatures[27])
        old.subtract([("text", "Six questions show where answers fall short or refuse correctly")])
        new = Counter(text_signature(slide, page))
        new.subtract([("text", title), ("text", subtitle)])
        if +old != +new:
            raise ValueError("Overview body changed beyond the requested title and subtitle.")
    if entry == 32:
        old_strip = "Proposed, not shipped; no effect has been measured."
        new_strip = (old_strip + " Found it. Didn't use it: the next fixes make "
                     "the assistant use what it finds.")
        if new_strip not in visible_strings(slide):
            raise ValueError("Updated proposed-fixes strip is missing.")
        old = Counter(original_signatures[32])
        old.subtract([("text", old_strip)])
        new = Counter(text_signature(slide, page))
        new.subtract([("text", new_strip)])
        if +old != +new:
            raise ValueError("Takeaways slide changed beyond the requested strip.")
    if isinstance(entry, tuple):
        name = entry[0]
        strings = visible_strings(slide)
        if name == "patches":
            r4 = source_text(source_slides[19], "What database version and tool").splitlines()[0]
            x1 = source_text(source_slides[19], "Who is the CEO").splitlines()[0]
            if r4 not in strings or x1 not in strings or not any("[SH-README#1]" in s for s in strings):
                raise ValueError("Patch slide is missing an exact question or source tag.")
        if name == "scores":
            tables = [shape.table for shape in slide.shapes if shape.has_table]
            actual = [[[cell.text for cell in row.cells] for row in table.rows] for table in tables]
            if (len(actual) != 2 or actual[0] != source_table(source_slides[22])
                    or actual[1][1:] != source_table(source_slides[23])[1:]):
                raise ValueError("Score or retry table data differs from the source.")
            if GROUNDING_NOTE not in slide.notes_slide.notes_text_frame.text:
                raise ValueError("Required grounding explanation is missing from notes.")
        question_ids = {"misses": ("U3", "U1"), "refusals": ("U2", "U4", "U5")}
        for qid in question_ids.get(name, ()):
            if review[qid]["question"] not in strings or review[qid]["assistant_answer"] not in strings:
                raise ValueError(f"{qid} question or answer differs from the saved evidence.")


def main():
    check_locks()
    if digest(BACKUP) != ORIGINAL_SHA256:
        raise RuntimeError("Backup differs from the original recorded before the trim.")
    current_hash = digest(OUT)
    prs = Presentation(BACKUP)
    if len(prs.slides) != 32:
        raise ValueError("Backup is not the expected 32-slide deck.")
    source_slides = list(prs.slides)
    source_refs = list(prs.slides._sldIdLst)
    source_notes = {i: slide.notes_slide.notes_text_frame.text
                    for i, slide in enumerate(source_slides, 1)}
    original_signatures = {i: text_signature(slide, i)
                           for i, slide in enumerate(source_slides, 1)}
    with REVIEW.open(encoding="utf-8-sig", newline="") as f:
        review = {row["id"]: row for row in csv.DictReader(f)}

    chosen, sources_for_page, modified = [], [], set()
    used = set()
    for page, entry in enumerate(SLIDE_ORDER, 1):
        ids = (entry,) if isinstance(entry, int) else entry[1:]
        if any(i < 1 or i > 32 or i in used for i in ids):
            raise ValueError(f"Invalid or duplicate source-slide entry: {entry!r}")
        used.update(ids)
        sources_for_page.append(ids)
        if isinstance(entry, int):
            slide = source_slides[entry - 1]
            chosen.append(source_refs[entry - 1])
            footer(slide, entry, page)
            if entry == 27:
                revise_overview(slide)
                modified.add(page)
            elif entry == 32:
                revise_takeaways(slide)
                modified.add(page)
        else:
            name = entry[0]
            if name not in BUILDERS:
                raise ValueError(f"Unknown merged-slide builder: {name}")
            slide = BUILDERS[name](prs, [source_slides[i - 1] for i in ids], page, review)
            chosen.append(prs.slides._sldIdLst[-1])
            combined = "\n\n".join(f"--- SOURCE SLIDE {i} ---\n{source_notes[i]}" for i in ids)
            if name == "scores":
                combined += "\n\n" + GROUNDING_NOTE
            set_notes(slide, combined)
            modified.add(page)

    ids = prs.slides._sldIdLst
    all_refs = list(ids)
    for ref in all_refs:
        ids.remove(ref)
    for ref in chosen:
        ids.append(ref)
    for ref in all_refs:
        if ref not in chosen:
            prs.part.drop_rel(ref.rId)

    positions = {source: page for page, members in enumerate(sources_for_page, 1)
                 for source in members}
    for source, target, label in ((2, 6, "routing chart"), (4, 24, "retry comparison"),
                                  (5, 24, "retry comparison"), (6, 5, "patch history")):
        if source in positions and target in positions:
            append_notes(prs.slides[positions[source] - 1],
                         f"Navigation update: the {label} is now slide {positions[target]}. "
                         "Earlier slide-number references above refer to the source deck.")

    failures = []
    for page in sorted(modified):
        failures.extend(geometry(prs.slides[page - 1], page))
    if failures:
        raise ValueError("Geometry failures (width factor 1.15):\n" + "\n".join(failures))

    fd, temp_name = tempfile.mkstemp(prefix="bootcamp_final_", suffix=".pptx")
    os.close(fd)
    temp = Path(temp_name)
    try:
        prs.save(temp)
        with ZipFile(temp) as package:
            if package.testzip() is not None:
                raise ValueError("Saved PPTX failed ZIP integrity validation.")
        final = Presentation(temp)
        if len(final.slides) != len(SLIDE_ORDER):
            raise ValueError("Unexpected final slide count.")
        for page, (slide, members) in enumerate(zip(final.slides, sources_for_page), 1):
            notes = slide.notes_slide.notes_text_frame.text
            if not notes or any(source_notes[i] not in notes for i in members):
                raise ValueError(f"Missing source notes on slide {page}.")
            page_shapes = [shape for shape in slide.shapes if shape.has_text_frame
                           and shape.text.strip() == str(page) and shape.left > Inches(10)
                           and shape.top > Inches(6.5)]
            if len(page_shapes) != 1:
                raise ValueError(f"Incorrect page number on slide {page}.")
            if list(pictures(slide.shapes)):
                raise ValueError(f"Picture found on slide {page}.")
            if len(members) == 1 and members[0] not in (27, 31, 32):
                if text_signature(slide, page) != original_signatures[members[0]]:
                    raise ValueError(f"Unchanged slide text differs on slide {page}.")
            validate_special_slide(slide, SLIDE_ORDER[page - 1], review, source_slides,
                                   original_signatures, page)
            if page in modified:
                failures = geometry(slide, page)
                if failures:
                    raise ValueError("Saved-slide geometry failures:\n" + "\n".join(failures))
                for shape in slide.shapes:
                    frames = [shape.text_frame] if shape.has_text_frame else []
                    if shape.has_table:
                        frames.extend(cell.text_frame for row in shape.table.rows for cell in row.cells)
                    for frame in frames:
                        for paragraph in frame.paragraphs:
                            for run in paragraph.runs:
                                if run.text and run.font.size and run.font.size.pt < 14:
                                    raise ValueError(f"Text smaller than 14 pt on slide {page}.")
        for source_num in (9, 10, 18):
            if source_num in positions:
                actual = final.slides[positions[source_num] - 1]
                if source_chart(actual) != source_chart(source_slides[source_num - 1]):
                    raise ValueError(f"Native chart data mismatch for source slide {source_num}.")
        check_locks()
        if digest(BACKUP) != ORIGINAL_SHA256 or digest(OUT) != current_hash:
            raise RuntimeError("Backup or working deck changed during the build; not replacing.")
        os.replace(temp, OUT)
        print(f"Validated and replaced {OUT}: {len(final.slides)} slides.")
        print(f"Backup SHA-256: {digest(BACKUP)}")
        print(f"Geometry: {len(modified)} rebuilt or modified slides passed at factor 1.15.")
        for page, members in enumerate(sources_for_page, 1):
            title = next(shape.text for shape in final.slides[page - 1].shapes
                         if shape.has_text_frame and shape.text)
            print(f"{page:2}: {title} | source {', '.join(map(str, members))}")
    finally:
        if temp.exists():
            temp.unlink()


if __name__ == "__main__":
    main()
