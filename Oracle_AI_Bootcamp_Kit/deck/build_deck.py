"""Build deck/demo_deck.pptx: the Experienced-track demo and optional story slides.

Run from any directory:  python deck/build_deck.py
All figures come from deck/DEMO_DECK.md (Fact sheet), README.md, experienced/TARGETED_PATCHES_HISTORY.md
and outputs/*.csv. Theme tokens are documented in deck/THEME.md.
"""
from pathlib import Path
from io import BytesIO
import re
from zipfile import ZipFile

from lxml import etree
from PIL import ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_AXIS_CROSSES, XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
OUT = HERE / "demo_deck.pptx"

# ----------------------------------------------------------------- theme tokens
# Dark theme taken from Oracle_AI_Data_Docs_Bootcamp.html (see deck/THEME.md).
PAGE_BG = "070B19"
PANEL = "111522"          # rgba(255,255,255,.04) over PAGE_BG
PANEL_ALT = "1B1F2B"      # rgba(255,255,255,.08) over PAGE_BG
SURFACE_DEEP = "0B1226"
SURFACE_DARK = "050814"
CARD_LINE = "202636"      # rgba(148,163,184,.18) over PAGE_BG
INK = "E5E9F5"
MUTED = "9AA6C2"
WHITE = "FFFFFF"

# Non-semantic accents. Cyan, green, red and orange theme accents are avoided
# because they could be read as the SQL / RAG / guardrail / failure legend.
ACCENT_VIOLET = "A78BFA"

# Reserved semantic colors (paths, guardrails, failure). Do not reuse for decoration.
GRAY_D = "374151"         # neutral
GRAY_L = "9CA3AF"         # neutral
BLUE = "2563EB"           # SQL path only
GREEN = "16A34A"          # RAG path only
GREEN_TXT = "052E16"      # text on green
RED = "DC2626"            # guardrails working as designed
AMBER = "D97706"          # failure or not yet complete
AMBER_L = "F3C98B"        # lighter amber, second chart series at initial run

# ----------------------------------------------------------------- fonts and sizes
TITLE_FONT = "Segoe UI"   # Semibold is set via bold=True on Segoe UI
BODY_FONT = "Segoe UI"
CODE_FONT = "Consolas"
FONT_SIZE_COVER = 40
FONT_SIZE_TITLE = 36
FONT_SIZE_SECTION = 24
FONT_SIZE_BODY = 20
FONT_SIZE_SMALL = 18
FONT_SIZE_CHIP = 14
FONT_SIZE_METRIC = 36     # big numbers; sized to stay on one line in the card width
FONT_SIZE_TABLE = 20

# ----------------------------------------------------------------- geometry (inches)
SLIDE_W_IN, SLIDE_H_IN = 13.333, 7.5
MARGIN = 0.9
CONTENT_W = SLIDE_W_IN - 2 * MARGIN           # 11.533
TITLE_Y, TITLE_H = 0.35, 1.38                 # room for a two-line 36 pt title in Segoe UI
TITLE_RULE_Y = 1.78
CHIP_Y, CHIP_W, CHIP_H, CHIP_STEP = 6.72, 1.95, 0.42, 2.15
SLIDE_NUM_Y = 6.78
CARD_Y = 1.95
PANEL_INSET = 0.3
SCREENSHOT_X, SCREENSHOT_W = 7.2, 5.23
LEFT_CARD_W = 5.9

H4_NOTE = (
    "H4 asked for setup scripts and privileged-account roles. "
    "The answer named sh_install.sql but omitted sh_create.sql, sh_populate.sql, SYSTEM and ADMIN; "
    "the automatic check marked it incorrect, while manual review marked it partial."
)


def rgb(hex_value):
    return RGBColor.from_string(hex_value)


def P(t, s=FONT_SIZE_BODY, c=INK, b=False, f=BODY_FONT, a=None, sa=4):
    """One paragraph spec."""
    return {"t": t, "s": s, "c": c, "b": b, "f": f, "a": a, "sa": sa}


def fill_paragraphs(tf, paras, align):
    for i, spec in enumerate(paras):
        if isinstance(spec, str):
            spec = P(spec)
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = spec["a"] or align
        para.space_after = Pt(spec["sa"])
        run = para.add_run()
        run.text = spec["t"]
        font = run.font
        font.size = Pt(spec["s"])
        font.bold = spec["b"]
        font.name = spec["f"]
        font.color.rgb = rgb(spec["c"])


def new_slide(prs, background=PAGE_BG):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(background)
    return slide


def box(slide, x, y, w, h, shape=MSO_SHAPE.ROUNDED_RECTANGLE, fill=None, line=None,
        line_w=1.5, dash=False, paras=(), anchor=MSO_ANCHOR.MIDDLE,
        align=PP_ALIGN.LEFT, inset=0.15):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.shadow.inherit = False
    if fill:
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fill)
    else:
        shp.fill.background()
    if line:
        shp.line.color.rgb = rgb(line)
        shp.line.width = Pt(line_w)
        if dash:
            shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    else:
        shp.line.fill.background()
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(inset)
    tf.margin_top = tf.margin_bottom = Inches(0.06)
    if paras:
        fill_paragraphs(tf, paras, align)
    return shp


def accent_bar(slide, x, y, h, color):
    """Square-cornered accent strip on the left edge of a card."""
    return box(slide, x, y, 0.12, h, shape=MSO_SHAPE.RECTANGLE, fill=color)


def textbox(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    fill_paragraphs(tf, paras, align)
    return tb


def title(slide, text, color=INK):
    """Every slide uses the same title box: left-aligned, same position."""
    result = textbox(slide, MARGIN, TITLE_Y, CONTENT_W, TITLE_H,
                     [P(text, s=FONT_SIZE_TITLE, c=color, b=True, f=TITLE_FONT, sa=0)])
    box(slide, MARGIN, TITLE_RULE_Y, 0.58, 0.045, shape=MSO_SHAPE.RECTANGLE, fill=ACCENT_VIOLET)
    return result


def screenshot_placeholder(slide, x, y, w, h, label, note=None):
    paras = [P(label, s=FONT_SIZE_BODY, c=MUTED, a=PP_ALIGN.CENTER)]
    if note:
        paras.append(P(note, s=FONT_SIZE_BODY, c=MUTED, a=PP_ALIGN.CENTER))
    return box(slide, x, y, w, h, shape=MSO_SHAPE.RECTANGLE, fill=None, line=GRAY_L, line_w=2,
               dash=True, paras=paras, align=PP_ALIGN.CENTER, inset=0.3)


def connector(slide, start, start_site, end, end_site, kind=MSO_CONNECTOR.STRAIGHT,
              color=MUTED):
    """Glued connector with an arrowhead. Sites: 0 top, 1 left, 2 bottom, 3 right."""
    conn = slide.shapes.add_connector(kind, 0, 0, 0, 0)
    conn.begin_connect(start, start_site)
    conn.end_connect(end, end_site)
    conn.line.color.rgb = rgb(color)
    conn.line.width = Pt(2.25)
    ln = conn.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return conn


def footer_chips(slide, active):
    """Mini-map 'Router | SQL path | RAG path'; the active chip is filled."""
    labels = ["Router", "SQL path", "RAG path"]
    fills = {"Router": ACCENT_VIOLET, "SQL path": BLUE, "RAG path": GREEN}
    text_on_fill = {"Router": PAGE_BG, "SQL path": WHITE, "RAG path": GREEN_TXT}
    for i, label in enumerate(labels):
        x = MARGIN + i * CHIP_STEP
        if label == active:
            box(slide, x, CHIP_Y, CHIP_W, CHIP_H, fill=fills[label],
                paras=[P(label, s=FONT_SIZE_CHIP, c=text_on_fill[label], a=PP_ALIGN.CENTER, sa=0)],
                align=PP_ALIGN.CENTER, inset=0.05)
        else:
            box(slide, x, CHIP_Y, CHIP_W, CHIP_H, line=GRAY_L, line_w=1.25,
                paras=[P(label, s=FONT_SIZE_CHIP, c=MUTED, a=PP_ALIGN.CENTER, sa=0)],
                align=PP_ALIGN.CENTER, inset=0.05)


def slide_number(slide, number, color=MUTED):
    textbox(slide, SLIDE_W_IN - MARGIN - 1.0, SLIDE_NUM_Y, 1.0, 0.4,
            [P(str(number), s=FONT_SIZE_SMALL, c=color, a=PP_ALIGN.RIGHT, sa=0)])


def set_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def style_cell(cell, paras, fill, align=PP_ALIGN.LEFT):
    cell.fill.solid()
    cell.fill.fore_color.rgb = rgb(fill)
    cell.margin_left = cell.margin_right = Inches(0.12)
    cell.margin_top = cell.margin_bottom = Inches(0.05)
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf = cell.text_frame
    tf.word_wrap = True
    # Clear any default paragraph text before filling.
    for para in list(tf.paragraphs)[1:]:
        para._p.getparent().remove(para._p)
    tf.paragraphs[0].text = ""
    fill_paragraphs(tf, paras, align)


# ----------------------------------------------------------------- slides

def slide_1_cover(prs):
    s = new_slide(prs, PAGE_BG)
    box(s, MARGIN, 1.62, 0.58, 0.045, shape=MSO_SHAPE.RECTANGLE, fill=ACCENT_VIOLET)
    textbox(s, MARGIN, 1.9, CONTENT_W, 1.6,
            [P("Ask once. Get the right answer, with proof.", s=FONT_SIZE_COVER, c=WHITE,
               b=True, f=TITLE_FONT, sa=0)])
    textbox(s, MARGIN, 3.6, 10.5, 1.35,
            [P("A local AI assistant that answers sales questions from data and company "
               "questions from documents, and shows its evidence every time.",
               s=FONT_SIZE_SECTION, c=MUTED, sa=0)])
    textbox(s, MARGIN, 5.0, CONTENT_W, 0.5,
            [P("918,843 sales rows · 2 documents", s=FONT_SIZE_SECTION, c=INK, b=True, sa=0)])
    box(s, MARGIN, 5.6, 3.7, 0.7, line=BLUE, line_w=2.5,
        paras=[P("Sales numbers → SQL", s=FONT_SIZE_BODY, c=WHITE, a=PP_ALIGN.CENTER, sa=0)],
        align=PP_ALIGN.CENTER)
    box(s, MARGIN + 4.0, 5.6, 4.6, 0.7, line=GREEN, line_w=2.5,
        paras=[P("Documents → cited answers", s=FONT_SIZE_BODY, c=WHITE, a=PP_ALIGN.CENTER, sa=0)],
        align=PP_ALIGN.CENTER)
    textbox(s, MARGIN, 6.35, 10.5, 0.7,
            [P("Presented by the AI Data Analyst · Oracle Sales History bootcamp capstone, "
               "Experienced track", s=FONT_SIZE_SMALL, c=MUTED, sa=0)])
    slide_number(s, 1)
    set_notes(s, """TALK TRACK
I am the AI Data Analyst for this capstone. I answer sales questions from the Oracle sales data and company questions from documents, and I show the evidence for each answer. The data side is 918,843 sales rows; the document side is 2 documents: the SH schema README and Oracle's FY2026 10-K. The business point is that you get a number or a cited passage, not an unsourced guess. Under the hood, a router picks the SQL or the document path before any answer is written (experienced/assistant.py:62).

LIKELY QUESTION
Does the assistant search the internet? No. There is no web fallback: a web request raises ValueError (experienced/assistant.py:135-136).

FALLBACK
If the live app will not start, present from the slides and the saved outputs/assistant_eval.csv rows.""")


def slide_2_router(prs):
    s = new_slide(prs)
    title(s, "Choosing the right path is the hard part, so a router decides first")
    box(s, MARGIN, 1.9, CONTENT_W, 0.8, fill=PANEL_ALT, line=RED, line_w=2, inset=0.25,
        paras=[P("Local guard runs first: no web fallback. Unsupported document questions are "
                 "refused by grounding.", s=FONT_SIZE_BODY, c=INK, sa=0)])
    question = box(s, MARGIN, 3.7, 1.6, 1.2, fill=PANEL, line=CARD_LINE, line_w=1.5,
                   paras=[P("Question", s=FONT_SIZE_BODY, c=INK, a=PP_ALIGN.CENTER, sa=0)],
                   align=PP_ALIGN.CENTER)
    router = box(s, 2.9, 3.7, 1.7, 1.2, fill=SURFACE_DARK,
                 paras=[P("Router", s=FONT_SIZE_BODY, c=WHITE, b=True, a=PP_ALIGN.CENTER, sa=0)],
                 align=PP_ALIGN.CENTER)
    sql = box(s, 5.0, 2.9, 2.5, 1.2, fill=BLUE,
              paras=[P("Question → SQL", s=FONT_SIZE_BODY, c=WHITE, b=True, a=PP_ALIGN.CENTER, sa=2),
                     P("sales numbers", s=FONT_SIZE_BODY, c=WHITE, a=PP_ALIGN.CENTER, sa=0)],
              align=PP_ALIGN.CENTER)
    duck = box(s, 8.0, 2.95, 1.9, 1.1, fill=BLUE,
               paras=[P("DuckDB", s=FONT_SIZE_BODY, c=WHITE, b=True, a=PP_ALIGN.CENTER, sa=2),
                      P("read-only", s=FONT_SIZE_BODY, c=WHITE, a=PP_ALIGN.CENTER, sa=0)],
               align=PP_ALIGN.CENTER)
    # Taller box with a 0.45 in gap above it, so the SQL and RAG boxes are clearly separate.
    hybrid = box(s, 4.75, 4.4, 3.1, 1.35, fill=GREEN,
                 paras=[P("Hybrid retrieval → cited answer", s=FONT_SIZE_BODY, c=GREEN_TXT, b=True,
                          a=PP_ALIGN.CENTER, sa=2),
                        P("documents", s=FONT_SIZE_BODY, c=GREEN_TXT, a=PP_ALIGN.CENTER, sa=0)],
                 align=PP_ALIGN.CENTER)
    answer = box(s, 10.4, 3.55, 2.03, 1.5, fill=PANEL, line=INK, line_w=2,
                 paras=[P("Answer + evidence + elapsed_s", s=FONT_SIZE_BODY, c=INK, b=True,
                          a=PP_ALIGN.CENTER, sa=0)],
                 align=PP_ALIGN.CENTER)
    connector(s, question, 3, router, 1)
    connector(s, router, 3, sql, 1, kind=MSO_CONNECTOR.ELBOW)
    connector(s, router, 3, hybrid, 1, kind=MSO_CONNECTOR.ELBOW)
    connector(s, sql, 3, duck, 1)
    connector(s, duck, 3, answer, 1, kind=MSO_CONNECTOR.ELBOW)
    connector(s, hybrid, 3, answer, 1, kind=MSO_CONNECTOR.ELBOW)
    box(s, MARGIN, 5.8, CONTENT_W, 0.8, fill=PANEL_ALT, line=AMBER, line_w=2, inset=0.25,
        paras=[P("In the first run, all 7 document questions were sent to SQL. Fixing that was "
                 "the biggest gain.", s=FONT_SIZE_BODY, c=INK, sa=0)])
    footer_chips(s, "Router")
    slide_number(s, 2)
    set_notes(s, """TALK TRACK
Every question goes through the router first. It decides whether this is a sales number, which goes to SQL, or a document question, which goes to hybrid retrieval, so the wrong engine is never asked. The router is what made the assistant reliable for both audiences. Technically, the router output must be a valid route object (experienced/assistant.py:94), and the local guard refuses any web path before either engine runs (experienced/assistant.py:135-136).

LIKELY QUESTION
What happens when the router is wrong? That is what the first run showed: all 7 document questions went to SQL. The routing checkpoint went from 8/15 to 15/15 routes (README.md:164-168), and slide 6 shows the chart.

FALLBACK
Show the route results in README.md:164-180 rather than a live router call.""")


def slide_3_sql(prs):
    s = new_slide(prs)
    title(s, "A sales question becomes read-only SQL you can inspect")
    box(s, MARGIN, CARD_Y, LEFT_CARD_W, 4.5, fill=PANEL, line=CARD_LINE, anchor=MSO_ANCHOR.TOP,
        inset=0.4,
        paras=[P("Question", s=FONT_SIZE_BODY, c=MUTED, sa=0),
               P("What is the total amount sold across all years?", s=FONT_SIZE_SECTION, c=INK,
                 b=True, sa=18),
               P("Answer", s=FONT_SIZE_BODY, c=MUTED, sa=0),
               P("$98,205,831.21", s=FONT_SIZE_METRIC, c=INK, b=True, f=TITLE_FONT, sa=10),
               P("Saved run: about 11 seconds", s=FONT_SIZE_BODY, c=INK, sa=0)])
    accent_bar(s, MARGIN, CARD_Y, 4.5, BLUE)
    screenshot_placeholder(s, SCREENSHOT_X, CARD_Y, SCREENSHOT_W, 3.2,
                           "Insert screenshot: Streamlit UI – sales query",
                           "Path: data, SQL, result table, elapsed_s")
    box(s, SCREENSHOT_X, 5.35, SCREENSHOT_W, 0.9, fill=PANEL_ALT, line=RED, line_w=2, inset=0.2,
        paras=[P("Read-only · external access disabled · 200-row cap", s=FONT_SIZE_BODY, c=INK,
                 sa=0)])
    footer_chips(s, "SQL path")
    slide_number(s, 3)
    set_notes(s, """TALK TRACK
I turn a plain sales question into one read-only SQL query, and I show you the SQL, the rows and the time it took. The saved D1 run totals all years to $98,205,831.21 in 11.104 seconds (outputs/assistant_eval.csv, row D1); the slide says about 11 seconds.

Enforced in code:
- Read-only DuckDB with external access disabled and the configuration locked (experienced/assistant.py:18-19).
- One SELECT or WITH statement only (experienced/assistant.py:100-107).
- A 200-row cap on results (experienced/assistant.py:121).

LIKELY QUESTION
Can it change the data? No. The connection is opened read-only with external access disabled (experienced/assistant.py:18-19).

FALLBACK
If the live app fails, show the saved D1 row in outputs/assistant_eval.csv and the SQL card. The app caption reads "Path: ... | Time: ... s" (experienced/app.py:37); the timing field is elapsed_s (experienced/assistant.py:144).""")


def slide_4_rag(prs):
    s = new_slide(prs)
    title(s, "A document question gets a cited answer from the 10-K")
    box(s, MARGIN, CARD_Y, LEFT_CARD_W, 4.5, fill=PANEL, line=CARD_LINE, anchor=MSO_ANCHOR.TOP,
        inset=0.4,
        paras=[P("Question", s=FONT_SIZE_BODY, c=MUTED, sa=0),
               P("What were Oracle’s total revenues in fiscal 2026?", s=FONT_SIZE_SECTION, c=INK,
                 b=True, sa=18),
               P("Answer", s=FONT_SIZE_BODY, c=MUTED, sa=0),
               P("$67,357 million", s=FONT_SIZE_METRIC, c=INK, b=True, f=TITLE_FONT, sa=10),
               P("Source ID [10-K-FY2026#267] · about 39 seconds locally", s=FONT_SIZE_BODY,
                 c=INK, sa=0)])
    accent_bar(s, MARGIN, CARD_Y, 4.5, GREEN)
    screenshot_placeholder(s, SCREENSHOT_X, CARD_Y, SCREENSHOT_W, 3.2,
                           "Insert screenshot: Streamlit UI – 10-K revenue question")
    box(s, SCREENSHOT_X, 5.35, SCREENSHOT_W, 0.8, fill=GREEN,
        paras=[P("Hybrid RAG · 1,200-character chunks", s=FONT_SIZE_BODY, c=GREEN_TXT, b=True,
                 a=PP_ALIGN.CENTER, sa=0)], align=PP_ALIGN.CENTER)
    footer_chips(s, "RAG path")
    slide_number(s, 4)
    set_notes(s, """TALK TRACK
For a company question I search the Oracle 10-K and return a cited answer. For fiscal 2026 revenues, the answer is $67,357 million, cited as [10-K-FY2026#267]. The saved K1 run took 38.875 seconds locally (outputs/assistant_eval.csv, row K1), which the slide rounds to about 39. The answer uses hybrid retrieval with 1,200-character chunks (experienced/assistant.py:130-131; experienced/rag.py:57). The overlap defaults to size divided by 6, which is 200 (experienced/rag.py:89).

Guardrails on this path:
- No web fallback: a web request raises ValueError (experienced/assistant.py:135-136).
- Citation and number correction: the correction prompt is at experienced/rag.py:254, and an answer that is not an exact match raises ValueError (experienced/rag.py:230-231).
- NOT FOUND is final: the model must reply NOT FOUND (experienced/rag.py:228-229), and the assistant does not retry it (README.md:205).

LIKELY QUESTION
What if the document does not contain the answer? The assistant returns NOT FOUND and does not retry it. The retry experiment is on slide 7.

FALLBACK
Show the saved K1 row in outputs/assistant_eval.csv and the 10-K screenshot placeholder, not a live rerun.""")


def slide_5_patches(prs):
    s = new_slide(prs)
    title(s, "Two test-shaped patches removed")
    cards = [
        (MARGIN, "R4 · retry gate removed",
         ["Retry gate for install, database, version and tool questions",
          "Replaced by a stricter general grounding prompt: “NOT FOUND is final”"]),
        (MARGIN + 6.03, "X1 · keyword refusal removed",
         ["Fictional + SH + CEO keyword refusal, removed",
          "X1 is now refused through normal RAG grounding"]),
    ]
    for x, header, body in cards:
        paras = [P(header, s=FONT_SIZE_SECTION, c=INK, b=True, sa=8)]
        paras += [P(line, s=FONT_SIZE_BODY, c=INK, sa=8) for line in body]
        box(s, x, CARD_Y, 5.5, 3.1, fill=PANEL, line=CARD_LINE, anchor=MSO_ANCHOR.TOP,
            inset=0.4, paras=paras)
        accent_bar(s, x, CARD_Y, 3.1, ACCENT_VIOLET)
    box(s, MARGIN, 5.4, CONTENT_W, 1.0, fill=SURFACE_DEEP, inset=0.4,
        paras=[P("Result: dev 15/15 · held-out 11/12 (11 full, 1 partial) · routes 12/12",
                 s=FONT_SIZE_SECTION, c=WHITE, b=True, sa=0)])
    slide_number(s, 5)
    set_notes(s, f"""TALK TRACK
Two patches were written to pass specific test questions, which is the wrong reason to add a rule. Both are gone now. R4 had a retry gate for install, database, version and tool questions; it was replaced by a stricter general grounding prompt, and NOT FOUND is final. X1 had a keyword refusal for fictional, SH and CEO wording; it was removed, and X1 is now refused through the normal RAG grounding. The result is dev 15/15, held-out 11/12 (11 full, 1 partial) and routes 12/12 (experienced/TARGETED_PATCHES_HISTORY.md, R4 and X1 sections).

{H4_NOTE}

Why they were wrong: each rule was written against a known test, so it would not generalize. The removal is the honest version.

Ablation, one run per configuration (experienced/TARGETED_PATCHES_HISTORY.md:171-182 and :223-232):
- A: new prompt + retry: dev 15/15, 1 retry attempted, 0 accepted.
- B: new prompt, no retry (shipped): dev 15/15.
- C: old prompt + retry: dev 14/15, with R4 failing.

A stricter grounding prompt likely fixed R4. That is a comparison, one run per configuration, not a proven cause.

LIKELY QUESTION
Why did you remove the retry? It was tested and did not change any answer: 9 retries attempted, 0 accepted (slide 7).

FALLBACK
Read the R4 and X1 sections of experienced/TARGETED_PATCHES_HISTORY.md instead of a live rerun.""")


def slide_6_chart(prs):
    s = new_slide(prs)
    title(s, "Routing was the biggest fix: 8/15 to 15/15, measured on the same 15 questions")
    data = CategoryChartData()
    data.categories = ["Initial run", "Routing/SQL checkpoint", "Document follow-up (with patches)"]
    data.add_series("Correct answers", (8, 14, 15))
    data.add_series("Correct routes", (8, 15, 15))
    frame = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(MARGIN), Inches(2.6),
                               Inches(6.0), Inches(4.05), data)
    chart = frame.chart
    chart.has_title = False
    chart.font.name = BODY_FONT
    chart.font.size = Pt(FONT_SIZE_SMALL)
    chart.font.color.rgb = rgb(INK)
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    value_axis = chart.value_axis
    value_axis.minimum_scale = 0
    value_axis.maximum_scale = 15
    value_axis.major_unit = 3
    value_axis.has_major_gridlines = True
    value_axis.major_gridlines.format.line.color.rgb = rgb(CARD_LINE)
    value_axis.tick_labels.font.name = BODY_FONT
    value_axis.tick_labels.font.size = Pt(FONT_SIZE_CHIP)
    value_axis.tick_labels.font.color.rgb = rgb(MUTED)
    category_axis = chart.category_axis
    category_axis.tick_labels.font.name = BODY_FONT
    category_axis.tick_labels.font.size = Pt(FONT_SIZE_CHIP)
    category_axis.tick_labels.font.color.rgb = rgb(MUTED)
    plot = chart.plots[0]
    plot.gap_width = 80
    plot.overlap = -10
    plot.has_data_labels = True
    labels = plot.data_labels
    labels.font.size = Pt(FONT_SIZE_SMALL)
    labels.font.bold = True
    labels.font.color.rgb = rgb(INK)
    labels.number_format = "0"
    labels.number_format_is_linked = False
    labels.position = XL_LABEL_POSITION.OUTSIDE_END
    correct, routes = plot.series
    correct.format.fill.solid()
    correct.format.fill.fore_color.rgb = rgb(GRAY_D)
    correct.format.line.color.rgb = rgb(GRAY_L)
    routes.format.fill.solid()
    routes.format.fill.fore_color.rgb = rgb(GRAY_L)
    routes.format.line.color.rgb = rgb(INK)
    for series, color in ((correct, AMBER), (routes, AMBER_L)):
        point = series.points[0]
        point.format.fill.solid()
        point.format.fill.fore_color.rgb = rgb(color)
    box(s, 2.4, 2.05, 4.2, 0.6, fill=SURFACE_DEEP,
        paras=[P("Routing fixed: 8 → 15", s=FONT_SIZE_BODY, c=WHITE, b=True, a=PP_ALIGN.CENTER, sa=0)],
        align=PP_ALIGN.CENTER)
    right_x, right_w = 7.2, 5.23
    box(s, right_x, CARD_Y, right_w, 2.1, fill=SURFACE_DEEP, anchor=MSO_ANCHOR.TOP, inset=0.3,
        paras=[P("Patches removed", s=FONT_SIZE_SECTION, c=WHITE, b=True, sa=6),
               P("dev 15/15 · held-out 11/12 (11 full, 1 partial) · 12/12 routes", s=FONT_SIZE_BODY,
                 c=WHITE, sa=0)])
    box(s, right_x, 4.3, right_w, 2.45, fill=PANEL, line=AMBER, line_w=2.5, anchor=MSO_ANCHOR.TOP,
        inset=0.3,
        paras=[P("Same 15 questions guided the fixes", s=FONT_SIZE_BODY, c=INK, b=True, sa=6),
               P("A regression baseline, not proof of generalization. Held-out set: small, "
                 "agent-written, substring-graded.", s=FONT_SIZE_BODY, c=INK, sa=0)])
    slide_number(s, 6)
    set_notes(s, f"""TALK TRACK
Routing was the biggest lever. On the same 15 questions, correct answers went from 8 to 14 at the routing checkpoint, and correct routes went from 8 to 15. The final result is 15 of 15 on dev, with the two targeted patches since removed (slide 5), and 11 of 12 on the held-out set. The chart values come from the README iteration history (README.md:164-168).

{H4_NOTE}

LIKELY QUESTION
Does 15/15 prove it generalizes? No. The same 15 questions guided the fixes, so this is a regression baseline. The held-out set is small, agent-written and graded by substrings (experienced/eval_assistant.py:23-26 and :106).

FALLBACK
Show the chart and the README iteration table at README.md:164-180, and the saved outputs/assistant_heldout_eval.csv.""")


def slide_8_independent(prs):
    s = new_slide(prs)
    title(s, "Independent check: 5 questions I wrote")
    header = ["Question (short)", "Recorded (2/5)", "Reviewed reading"]
    rows = [
        ("U1 · Capex guidance trend", "Pass", "Retrieval miss; expected answer partly wrong", AMBER),
        ("U2 · SH schema limits", "Fail", "Defensible refusal; expected answer too strict", None),
        ("U3 · RPO vs revenue", "Fail", "Genuine miss; evidence split across chunks", AMBER),
        ("U4 · SH on cloud as-is", "Fail", "Correct refusal (premise absent)", None),
        ("U5 · Credit facility date", "Pass", "Correct refusal", None),
    ]
    col_w = [3.6, 2.2, 5.73]
    row_h = [0.5] + [0.55] * len(rows)
    table_shape = s.shapes.add_table(len(rows) + 1, 3, Inches(MARGIN), Inches(CARD_Y),
                                     Inches(CONTENT_W), Inches(sum(row_h)))
    table = table_shape.table
    table.first_row = True
    table.horz_banding = False
    for i, w in enumerate(col_w):
        table.columns[i].width = Inches(w)
    for r, h in enumerate(row_h):
        table.rows[r].height = Inches(h)
    for c, text in enumerate(header):
        style_cell(table.cell(0, c), [P(text, s=FONT_SIZE_TABLE, c=INK, b=True, sa=0)], SURFACE_DEEP)
    for r, (question, recorded, reading, miss_color) in enumerate(rows, start=1):
        style_cell(table.cell(r, 0), [P(question, s=FONT_SIZE_TABLE, c=INK, sa=0)], PANEL)
        style_cell(table.cell(r, 1), [P(recorded, s=FONT_SIZE_TABLE, c=INK, sa=0)], PANEL)
        style_cell(table.cell(r, 2), [P(reading, s=FONT_SIZE_TABLE, c=miss_color or INK, sa=0)], PANEL)
    box(s, MARGIN, 5.45, CONTENT_W, 0.85, fill=AMBER, inset=0.3,
        paras=[P("Not yet: multi-passage retrieval recall · all-or-nothing refusal · independent "
                 "semantic grading", s=FONT_SIZE_BODY, c=PAGE_BG, b=True, sa=0)])
    textbox(s, MARGIN, 6.45, 10.3, 0.8,
            [P("Routing was the hard part; the baseline is measured; independent evaluation is the "
               "next step.", s=FONT_SIZE_BODY, c=INK, b=True, sa=0)])
    slide_number(s, 7)
    set_notes(s, """TALK TRACK
I wrote five questions myself, from the source text, and ran them once before any tuning. The recorded result is 2 of 5. On review, the picture is more specific: U1 and U3 are misses, U2, U4 and U5 are refusals that hold up. The reviewed classification is agent-classified from source search; spot-check the cited passages (eval/assistant_user_questions_REVIEW.md).

Source passages and chunk IDs (eval/assistant_user_verify.md):
- U1: the 10-K has historical capex and a qualitative statement that the upward trend continues, but no numeric future-year guidance. Retrieval missed those chunks (#240, #241). The recorded expected NOT FOUND was partly wrong.
- U2: the README has no limitations section, so the refusal is defensible; the expected answer is too strict.
- U3: RPO evidence was retrieved (#241, #292, #291), but the revenue figure in #267 and #204 was outside the top five, so the assistant refused instead of giving the supported part. The grader also needs the literal "12%", while the source text has "12 %".
- U4 and U5: correct refusals (premise absent in the source).

Not yet: multi-passage retrieval recall, all-or-nothing refusal, and independent semantic grading. No fabricated answers were observed in these runs; do not call the system hallucination-free.

LIKELY QUESTION
Why only 5 independent questions? They were written by the agent and run once, so this is a small check. It is a next step, not a finished evaluation.

FALLBACK
Show eval/assistant_user_questions_REVIEW.md and outputs/assistant_user_eval.csv.""")


# ----------------------------------------------------------------- appended business and evaluation story
VIOLET_FOCUS = "B99CFF"
VIOLET_MUTED = "665782"
VIOLET_ALT = "81729F"
NEW_BODY = 20
NEW_SMALL = 18
NEW_CHART_Y = 2.15
NEW_CHART_H = 3.9
NEW_FOOT_Y = 6.27


def extra_slide(prs, heading, talk, sources, question, fallback):
    s = new_slide(prs)
    title(s, heading)
    textbox(s, SLIDE_W_IN - MARGIN - 1.0, 7.08, 1.0, 0.3,
            [P(str(len(prs.slides)), s=FONT_SIZE_CHIP, c=MUTED, a=PP_ALIGN.RIGHT, sa=0)])
    set_notes(s, f"TALK TRACK\n{talk}\n\nSOURCES\n{sources}\n\n"
                 f"LIKELY QUESTION\n{question}\n\nFALLBACK\n{fallback}")
    return s


def extra_text(s, x, y, w, h, text, size=NEW_BODY, color=INK, bold=False,
               align=PP_ALIGN.LEFT):
    return textbox(s, x, y, w, h, [P(text, s=size, c=color, b=bold, sa=0)],
                   align=align)


def extra_cards(s, cards, y=2.15, h=3.45, flow=False, body_size=NEW_BODY):
    gap = 0.25
    width = (CONTENT_W - gap * (len(cards) - 1)) / len(cards)
    panels = []
    for i, (head, body) in enumerate(cards):
        x = MARGIN + i * (width + gap)
        panels.append(box(s, x, y, width, h, fill=PANEL, line=CARD_LINE))
        accent_bar(s, x, y, h, ACCENT_VIOLET)
        extra_text(s, x + 0.32, y + 0.25, width - 0.62, 0.85, head, 23, bold=True)
        extra_text(s, x + 0.32, y + 1.24, width - 0.62, h - 1.48, body, body_size)
    if flow:
        for left, right in zip(panels, panels[1:]):
            connector(s, left, 3, right, 1)


def extra_strip(s, text, amber=False, y=NEW_FOOT_Y):
    box(s, MARGIN, y, CONTENT_W, 0.65, fill=PANEL_ALT,
        line=AMBER if amber else None, line_w=2, inset=0.2,
        paras=[P(text, s=NEW_SMALL, c=INK, b=True, sa=0)])


def extra_chart(s, categories, series, horizontal=False, percent=False, focus=None, integer=False,
                x=1.05, y=NEW_CHART_Y, w=11.15, h=NEW_CHART_H, maximum=None, label_size=NEW_SMALL):
    data = CategoryChartData()
    data.categories = categories
    for name, values in series:
        data.add_series(name, values)
    kind = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    frame = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), data)
    chart = frame.chart
    chart.has_title = False
    for element in (chart._chartSpace, chart._chartSpace.chart.plotArea):
        props = etree.Element(qn("c:spPr"))
        solid = etree.SubElement(props, qn("a:solidFill"))
        etree.SubElement(solid, qn("a:srgbClr")).set("val", PAGE_BG)
        line = etree.SubElement(props, qn("a:ln"))
        etree.SubElement(line, qn("a:noFill"))
        text_props = element.find(qn("c:txPr"))
        if text_props is not None:
            element.insert(element.index(text_props), props)
        else:
            element.append(props)
    chart.font.name = BODY_FONT
    chart.font.size = Pt(NEW_SMALL)
    chart.font.color.rgb = rgb(INK)
    chart.has_legend = len(series) > 1
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
    chart.value_axis.minimum_scale = 0
    if maximum is not None:
        chart.value_axis.maximum_scale = maximum
    chart.value_axis.has_major_gridlines = True
    chart.value_axis.major_gridlines.format.line.color.rgb = rgb(CARD_LINE)
    for axis in (chart.value_axis, chart.category_axis):
        axis.tick_labels.font.name = BODY_FONT
        axis.tick_labels.font.size = Pt(label_size)
        axis.tick_labels.font.color.rgb = rgb(INK)
    if horizontal:
        chart.category_axis.reverse_order = True
        chart.value_axis.crosses = XL_AXIS_CROSSES.MAXIMUM
    plot = chart.plots[0]
    plot.gap_width = 85
    plot.has_data_labels = True
    plot.data_labels.font.size = Pt(label_size)
    plot.data_labels.font.color.rgb = rgb(INK)
    plot.data_labels.number_format = '0.0"%"' if percent else ('#,##0' if integer else '0.00')
    plot.data_labels.number_format_is_linked = False
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    for i, item in enumerate(plot.series):
        item.format.fill.solid()
        item.format.fill.fore_color.rgb = rgb(VIOLET_FOCUS if i == 0 else VIOLET_MUTED)
        item.format.line.fill.background()
        if focus is not None:
            for j, point in enumerate(item.points):
                point.format.fill.solid()
                point.format.fill.fore_color.rgb = rgb(VIOLET_FOCUS if j == focus else VIOLET_MUTED)
                point.format.line.fill.background()
    return frame


def metric_tiles(s, items, y=2.05, h=1.75):
    gap = 0.25
    width = (CONTENT_W - gap * (len(items) - 1)) / len(items)
    for i, (value, label) in enumerate(items):
        x = MARGIN + i * (width + gap)
        box(s, x, y, width, h, fill=PANEL, line=CARD_LINE)
        extra_text(s, x + 0.22, y + 0.08, width - 0.44, 0.9, value, 48, bold=True)
        extra_text(s, x + 0.22, y + 1.08, width - 0.44, h - 1.18, label, NEW_SMALL)


def extra_table(s, headings, rows, widths, heights, highlight=None, top=2.12, size=NEW_SMALL):
    frame = s.shapes.add_table(len(rows) + 1, len(headings), Inches(MARGIN),
                               Inches(top), Inches(CONTENT_W), Inches(sum(heights)))
    table = frame.table
    table.first_row = False
    table.horz_banding = False
    for i, width in enumerate(widths):
        table.columns[i].width = Inches(width)
    for i, height in enumerate(heights):
        table.rows[i].height = Inches(height)
    for col, value in enumerate(headings):
        style_cell(table.cell(0, col), [P(value, s=size, b=True, sa=0)], SURFACE_DEEP)
    for row, values in enumerate(rows, 1):
        for col, value in enumerate(values):
            fill = PANEL_ALT if highlight == (row, col) else PANEL
            style_cell(table.cell(row, col), [P(value, s=size, sa=0)], fill)
    if highlight:
        # A separate native outline keeps the selected cell's text editable.
        row, col = highlight
        x = MARGIN + sum(widths[:col])
        y = top + sum(heights[:row])
        box(s, x, y, widths[col], heights[row], shape=MSO_SHAPE.RECTANGLE,
            line=ACCENT_VIOLET, line_w=2.5)


def search_grid(s):
    widths = [2.3, 3.077, 3.078, 3.078]
    heights = [0.65, 1.1, 1.1, 1.1]
    matrix = [
        ("Small · 600", [(8, 8, 8), (3, 3, 5), (8, 8, 9)]),
        ("Medium · 1,200", [(9, 9, 9), (7, 8, 9), (10, 10, 9)]),
        ("Large · 2,000", [(9, 9, 9), (8, 9, 8), (8, 8, 8)]),
    ]
    frame = s.shapes.add_table(4, 4, Inches(MARGIN), Inches(2.12),
                               Inches(CONTENT_W), Inches(sum(heights)))
    table = frame.table
    table.first_row = False
    table.horz_banding = False
    for c, width in enumerate(widths):
        table.columns[c].width = Inches(width)
    for r, height in enumerate(heights):
        table.rows[r].height = Inches(height)
    for c, value in enumerate(["Passages", "Keyword search", "Meaning search", "Both combined"]):
        style_cell(table.cell(0, c), [P(value, s=NEW_SMALL, b=True, sa=0)], SURFACE_DEEP)
    fills = {3: "201A2B", 8: "3B3054", 9: "49396B", 10: "55437B"}
    for r, (label, values) in enumerate(matrix, 1):
        style_cell(table.cell(r, 0), [P(label, s=NEW_SMALL, b=True, sa=0)], PANEL)
        for c, (found, correct, cited) in enumerate(values, 1):
            text = f"{found}/10 found\n{correct}/11 correct\n{cited}/10 cited"
            style_cell(table.cell(r, c), [P(text, s=NEW_SMALL, sa=0)], fills[correct])
    box(s, MARGIN + sum(widths[:3]), 2.12 + sum(heights[:2]), widths[3], heights[2],
        shape=MSO_SHAPE.RECTANGLE, line=ACCENT_VIOLET, line_w=2.5)


def extra_slides(prs):
    s = extra_slide(prs, "Leadership needed a sales review and an assistant by Friday",
        "The brief joins two deliverables: review sales and profit and build an assistant that shows "
        "its evidence. This is Oracle's fictional sports-equipment sales sample; four channels have "
        "sales, while a fifth Catalog channel has none. Evidence and refusals reduce risk, but the "
        "evaluation does not prove that the assistant can never invent a fact.",
        "course/01_Project_Brief.md:3-16; README.md:20; outputs/analysis/09_dq08_channels_regions.csv; "
        "solutions/reports/data_quality_report.md", "Is the company real? No, it is a sample.",
        "Use the two cards and the data-quality report.")
    extra_text(s, MARGIN, 2.0, CONTENT_W, 0.5,
               "How can we review performance and answer follow-up questions?", 22, bold=True)
    extra_cards(s, [("1 · Review", "Review 2019–2022 sales and profit."),
                    ("2 · Answer", "Answer follow-up questions from data and documents, with evidence.")],
                y=2.7, h=2.9, flow=True)
    extra_strip(s, "918,843 sales rows · 55,500 customers")

    s = extra_slide(prs, "Sales dipped in 2020, then 2022 rose 18.4% to $28.14M",
        "Annual sales were $24.08M, $22.22M, $23.77M and $28.14M. The changes were "
        "−7.7%, +7.0% and +18.4%. The source does not establish a cause for the dip or rebound. "
        "Total sales were $98,205,831.21. Golf fell $3,064,292.65 in 2020 while other "
        "categories partly offset the decline. Internet sales rose $4,827,519.90 in 2022, "
        "more than the net $4,370,955.36 increase because other channels fell. "
        "These are accounting contributions, not evidence of causes.",
        "deck/analysis/sales_changes.csv; deck/analysis/queries.sql; outputs/analysis/01_yoy_growth.csv; "
        "outputs/sh.duckdb, sales_enriched", "Why did 2020 fall? The dataset does not establish why.",
        "Read the annual values from the chart.")
    chart = extra_chart(s, ["2019", "2020", "2021", "2022"],
                        [("Sales ($M)", [24.08, 22.22, 23.77, 28.14])], focus=3)
    for index, value in ((1, "$22.22M\n−7.7%"), (3, "$28.14M\n+18.4%")):
        label = chart.chart.series[0].points[index].data_label
        label.has_text_frame = True
        label.text_frame.text = value
        label.font.size = Pt(NEW_SMALL)
        label.font.color.rgb = rgb(INK)
    extra_strip(s, "2020: Golf −$3.06M; 2022: Internet +$4.83M, offset elsewhere.")

    s = extra_slide(prs, "Direct Sales and Partners account for 85.8% of sales",
        "Calculate the share from unrounded amounts: ($57,875,260.60 + $26,346,342.32) "
        "/ $98,205,831.21 = 85.7603%, or 85.8%. Adding the individually rounded "
        "58.9% and 26.8% gives 85.7%, a rounding difference. Catalog has zero recorded sales; "
        "this may be a reporting gap rather than an inactive channel. The left join from "
        "the channel dimension found zero Catalog rows, not zero-dollar sales rows.",
        "deck/analysis/catalog.csv; deck/analysis/queries.sql; outputs/analysis/09_dq08_channels_regions.csv",
        "Is Catalog discontinued? The data cannot establish that.", "Show the saved channel output.")
    extra_chart(s, ["Direct Sales", "Partners", "Internet", "Tele Sales", "Catalog"],
                [("Sales share", [58.9, 26.8, 14.0, 0.3, 0.0])], horizontal=True, percent=True, focus=0)
    extra_strip(s, "Catalog has no sales rows—not even zero-value sales.")

    s = extra_slide(prs, "Sales are concentrated in the USA and one leading product",
        "The USA contributed $52,910,773.15, or 53.9% of $98,205,831.21. "
        "The Lithium Electric Golf Caddy contributed $15,011,642.52, or 15.3%; "
        "Baseball contributed $31,163,988.41. The top five countries contributed 82.0492% "
        "and the top ten products 66.9669%. Concentration is descriptive, not proof of risk.",
        "deck/analysis/top_shares.csv; deck/analysis/queries.sql; outputs/sh.duckdb, sales_enriched",
        "Is concentration dangerous? Compare trends and demand stability first.",
        "Use the saved insights report.")
    metric_tiles(s, [("53.9%", "USA share of sales"),
                     ("15.3%", "Lithium Electric Golf Caddy"),
                     ("$31.16M", "Baseball sales")], y=2.35, h=2.0)
    extra_strip(s, "Top 5 countries: 82.0% · top 10 products: 67.0% of sales.")

    s = extra_slide(prs, "Profit is $20.12M on sales with a known cost",
        "Profit sums to $20,121,994.87 and margin is 20.6% of sales on the 916,039 "
        "costed rows. Margin means profit divided by the sales amount for rows with cost. "
        "The remaining 2,804 rows total $366,554.96 and have no matching "
        "cost; they are excluded from margin, not assumed to have zero cost. Category "
        "margins on costed sales are Baseball 20.8%, Cricket 18.8%, Golf 21.3%, "
        "Soccer / Football 25.3% and Tennis 14.9%.",
        "deck/analysis/costed_margins.csv; deck/analysis/control.csv; deck/analysis/queries.sql",
        "Is margin based on every sale? No, only costed rows.", "Show DQ-04.")
    metric_tiles(s, [("$20.12M", "Profit"), ("20.6%", "Costed-sales margin"),
                     ("916,039", "Rows with a cost")], y=2.0, h=1.65)
    extra_chart(s, ["Baseball", "Cricket", "Golf", "Soccer / Football", "Tennis"],
                [("Costed margin", [20.8, 18.8, 21.3, 25.3, 14.9])], percent=True,
                focus=3, x=1.0, y=3.75, w=11.2, h=2.25, maximum=30)
    extra_strip(s, "Caveat: 2,804 rows ($366,555) have no cost.", amber=True)

    s = extra_slide(prs, "Most sales rows had no promotion",
        "The no-promotion code covers 887,837 rows, 96.6%; promoted rows are 31,006, "
        "3.4%. The average sale per row is $106.44 without a promotion and $119.37 "
        "with one. Margin is profit as a percentage of sales on rows with known cost. "
        "Margins on costed rows are 20.5% and 23.5% respectively, but all "
        "2,804 missing-cost rows are in the promotional group. These are descriptive "
        "comparisons, not proof that promotion caused a difference.",
        "deck/analysis/promotion_comparison.csv; deck/analysis/queries.sql; docs/cleaning_log.md",
        "Did promotions cause higher sales? This comparison does not establish cause.",
        "Show the promotion output.")
    chart = extra_chart(s, ["No promotion", "Promotion"],
                        [("Share of sales rows", [96.6, 3.4])], horizontal=True,
                        percent=True, focus=0, y=2.1, h=3.35, maximum=100)
    chart.chart.series[0].points[0].data_label.position = XL_LABEL_POSITION.INSIDE_END
    extra_text(s, MARGIN, 5.55, CONTENT_W, 0.5,
               "Descriptive: average $106.44 vs $119.37; margin 20.5% vs 23.5%.", 19)
    extra_strip(s, "Promotion margins exclude 2,804 rows without cost.", amber=True)

    s = extra_slide(prs, "About 87% of customers never bought in this dataset",
        "The four buyer segments total 7,059 customers: Champions 1,910, Loyal 2,596, "
        "At risk 2,134, Promising 419. RFM means recency (how recently someone bought), "
        "frequency (how often), and monetary value (how much they spent). These are descriptive "
        "labels, not proof that non-buyers are dormant. Nonbuyers are 48,441/55,500 "
        "= 87.28%. RFM ranks each buyer into four bands for recency, frequency and "
        "spend, with customer ID breaking ties. Champions have r+f+m >=10; Loyal "
        "have 7–9; among those below 7, Promising has r>=3 and At risk has r<3. "
        "Sales shares are 54.0%, 36.9%, 1.5% and 7.6%, respectively.",
        "deck/analysis/customers.csv; deck/analysis/rfm_segments.csv; "
        "experienced/02_sql_analysis.py:48-59; deck/analysis/queries.sql",
        "Why so few buyers? Registration dates and conversion context need checking.",
        "Show the saved customer-segment output.")
    extra_chart(s, ["Champions", "Loyal", "At risk", "Promising"],
                [("Customers", [1910, 2596, 2134, 419])], horizontal=True, focus=1,
                integer=True, x=0.95, y=2.15, w=5.8, h=3.7)
    extra_text(s, 7.05, 2.15, 5.2, 0.5, "Buyer segment · share of sales", 19, bold=True)
    extra_text(s, 7.05, 2.65, 5.2, 0.65,
               "Total = recent + frequency + spend bands (1–4)", 18)
    for index, line in enumerate([
        "Champions: total ≥10 · 54.0%",
        "Loyal: total 7–9 · 36.9%",
        "At risk: total <7, recent <3 · 7.6%",
        "Promising: total <7, recent ≥3 · 1.5%",
    ]):
        extra_text(s, 7.05, 3.4 + index * 0.62, 5.2, 0.55, line, 18)
    extra_strip(s, "So what: check registration dates before treating non-buyers as dormant.")

    s = extra_slide(prs, "Three findings point to focused follow-up, not instant decisions",
        "These are analyst recommendations, not facts proven by the data. In 2020 Golf "
        "fell $3.06M. In 2022 Internet sales rose $4.83M. All 2,804 rows lacking cost "
        "belong to the promotion group, limiting promotional margin comparisons.",
        "deck/analysis/sales_changes.csv; deck/analysis/promotion_comparison.csv; deck/analysis/queries.sql",
        "Are these actions proven to improve sales? No; they are follow-up analyses.",
        "Read the recommendations in the management report.")
    extra_table(s, ["Insight", "Evidence", "Analyst recommendation"], [
        ("Golf fell in 2020", "−$3.06M", "Compare the decline by product."),
        ("Internet grew in 2022", "+$4.83M", "Compare the growth by product."),
        ("Promotion cost gap", "2,804 rows", "Resolve missing costs before margin comparisons."),
    ], [3.4, 2.2, 5.933], [0.65, 1.0, 1.0, 1.0])
    extra_strip(s, "Analyst recommendations · description does not establish causes.")

    s = extra_slide(prs, "Checks reproduce the total, but missing costs limit margin",
        "The data-quality report records 31 of 31 checks passing, preserved row counts "
        "and a total of $98,205,831.21. Trailing spaces made amounts appear as text; "
        "2,804 rows have no matching cost. The answer key reports agreement between pandas "
        "and DuckDB. These checks do not prove the source itself is complete.",
        "solutions/reports/data_quality_report.md; solutions/ANSWER_KEY.md, Control totals; "
        "outputs/sh.duckdb, sales_enriched", "Does a passing check prove the source is complete? No.",
        "Open the saved data-quality report.")
    metric_tiles(s, [("918,843", "PASS · sales rows"), ("31/31", "PASS · checks"),
                     ("2,804", "CAVEAT · missing costs")], y=2.3, h=1.85)
    extra_text(s, MARGIN, 4.65, CONTENT_W, 0.85,
               "Quirks: amounts stored as text with trailing spaces; some sales lack costs.", 20)
    extra_strip(s, "$98,205,831.21 reconciles; qualify margin for missing costs.", amber=True)

    s = extra_slide(prs, "Classifying repeated comments once makes analysis manageable",
        "There are 44 distinct nonempty comments across 4,295 nonempty rows in a file "
        "of 4,500 demographic rows. The local model returns fixed JSON fields for sentiment "
        "and theme, and labels are joined back to rows. JSON is a structured text format "
        "with named fields. The actual saved example is 'I love it. Will never shop at "
        "other shops again!' labelled sentiment positive and theme affinity card. The "
        "JSON shown is reconstructed from the saved CSV fields, not a retained raw response. "
        "Reusing the label avoids reclassifying the same text repeatedly; blank comments remain unlabelled.",
        "outputs/comments_labelled.csv; experienced/classify_comments.py:154-209; "
        "solutions/reports/data_quality_report.md, DQ-10",
        "Were all 4,500 comments nonempty? No: 4,295 were nonempty.",
        "Show the saved classification output.")
    extra_cards(s, [("1 · Classify", "44 unique comments"),
                    ("2 · Join", "Labels to 4,500 rows"),
                    ("3 · Compare", "Sentiment by card")], y=2.1, h=2.35, flow=True)
    extra_text(s, MARGIN, 4.7, CONTENT_W, 0.48,
               'Example: “I love it. Will never shop at other shops again!”', 19)
    extra_text(s, MARGIN, 5.27, CONTENT_W, 0.55,
               'Label: {"sentiment": "positive", "theme": "affinity card"}', 19)
    extra_strip(s, "So what: repeated text is classified once, then reused.")

    s = extra_slide(prs, "Negative labels were 8.1 points lower in the card group",
        "Among labelled comments, no-card rows: negative 2,138/3,275 = 65.3%, "
        "positive 1,036/3,275 = 31.6%, neutral 101/3,275 = 3.1%. Card rows: "
        "negative 583/1,020 = 57.2%, positive 388/1,020 = 38.0%, neutral 49/1,020 = 4.8%. "
        "These descriptive comparisons do not establish card effects. Saved hand-label audit: "
        "sentiment 11/12, theme 11/12, exact pair 10/12, no missing predictions. "
        "The difference in rounded negative shares is 8.1 percentage points. Percentages "
        "are weighted by how often each of the 44 distinct comments repeats across the "
        "4,500 rows; 4,295 are nonempty. The same 12 labels selected the prompt, so "
        "accuracy is not independent validation. No separate 10-label audit was found.",
        "outputs/comments_labelled.csv; eval/comment_hand_labels.csv; outputs/rag_eval_report.md, "
        "Comment labels; experienced/classify_comments.py:188-209",
        "Does a card cause more positive sentiment? No causal claim is supported.",
        "Use the saved report and counts.")
    extra_chart(s, ["Negative", "Positive", "Neutral"],
                [("No card", [65.3, 31.6, 3.1]), ("Card", [57.2, 38.0, 4.8])],
                percent=True, y=2.1, h=3.35)
    extra_text(s, MARGIN, 5.55, CONTENT_W, 0.5,
               "Repeated comments count each time they appear; differences are descriptive.", 18)
    extra_strip(s, "Caveat: sentiment 11/12 on the same prompt-selection labels.", amber=True)

    s = extra_slide(prs, "Combined search found the most evidence; citations were tied",
        "The table reports, in order, retrieval hit@5 / answer correctness / valid citation "
        "rate. Retrieval means finding relevant text; a chunk is a short passage. BM25 is "
        "keyword-based ranking; embeddings are numeric representations used for meaning search; "
        "hybrid combines both; RRF (reciprocal rank fusion) merges their rankings. "
        "The golden set has 11 questions, including 10 answerable. Retrieval and citation "
        "denominators are 10, correctness uses 11. Citation validity checks a retrieved source ID, "
        "not semantic support. Grading uses case-insensitive text matching. One saved run per "
        "configuration; the same set selected the setting. The BM25/2000 R4 answer failed. "
        "Grid shading follows the number correct out of 11; the outlined setting is shipped.",
        "outputs/rag_eval_report.md, Comparison across configurations and Unavailable runs; "
        "outputs/rag_eval.csv; experienced/eval_rag.py:24-25,64-127",
        "Was the chosen setting best on every rate? Its citation rate tied several alternatives.",
        "Show the comparison table in the saved report.")
    search_grid(s)
    extra_strip(s, "Each cell: evidence found / answer correct / source tag valid.", amber=True)

    s = extra_slide(prs, "The right passage was found, but the assistant still refused",
        "The original R4 question was 'What database version and tool does the SH install need?' "
        "The historical hybrid/1200 run retrieved SH-README#1 and still returned NOT FOUND. "
        "The later saved answer states Oracle Database 19c or higher and SQLcl [SH-README#1]. "
        "X1 asked 'Who is the CEO of the fictional SH sample company?' and the correct "
        "answer is a refusal because the documents do not identify a CEO for that sample company.",
        "eval/golden_doc_questions.csv, R4 and X1; outputs/rag_eval.csv, hybrid/1200; "
        "outputs/assistant_eval.csv, R4 and X1",
        "Was the R4 evidence missing? No, it was found in the historical run.",
        "Show the saved historical and current rows.")
    extra_cards(s, [("R4 · false refusal",
                     "What database version and tool does the SH install need?\n"
                     "Evidence found; assistant: NOT FOUND.\n"
                     "Correct: Oracle Database 19c or higher and SQLcl [SH-README#1]."),
                    ("X1 · correct refusal",
                     "Who is the CEO of the fictional SH sample company?\n"
                     "Correct response: refuse; the documents name no CEO for it.")],
                y=1.95, h=4.2, body_size=18)
    extra_strip(s, "The first case missed a supported answer; the second should be refused.", amber=True)

    s = extra_slide(prs, "Two special patches were written around those test questions",
        "The historical R4 patch retried a refusal for install, database, version or tool "
        "wording. The X1 patch refused when the question matched fictional, SH and a CEO phrase. "
        "Both rules were developed around known test questions. They could also affect similarly "
        "worded new questions, but their existence does not establish generalization.",
        "experienced/TARGETED_PATCHES_HISTORY.md:12-106",
        "Could a rule affect other questions? Yes, if they use the same wording.",
        "Show the historical patch description.")
    extra_cards(s, [("R4 · retry", "Ask again after a refusal on install, database, version or tool wording."),
                    ("X1 · keyword rule", "Fictional + SH sample + CEO → refuse.")])
    extra_strip(s, "Both were written around the known test questions.", amber=True)

    s = extra_slide(prs, "One general evidence rule replaced the test-shaped patches",
        "Grounding means requiring answers to use the supplied passages. A prompt is "
        "an instruction to the model. The grounding prompt requires a concise answer using only supplied context; "
        "numbers and units must be copied exactly; each claim must cite a directly supporting "
        "source ID. It must not infer unsupported facts. The code immediately returns an exact "
        "NOT FOUND. The targeted rules risked inflating the known-test score and do not "
        "prove they generalize, although similarly worded questions could also be affected. "
        "The Day 3 brief says NOT FOUND when unsure. It checks citation IDs and cited "
        "numbers and can retry a non-refusal "
        "for citation/number correction; it does not retry NOT FOUND. A source tag or matching "
        "number alone does not prove semantic support. Retrieval means finding passages; "
        "a chunk is one passage.",
        "experienced/rag.py:30-39,201-259; experienced/eval_rag.py:24-25,64-127",
        "Does the code ever retry? Yes, citation/number correction for some non-refusals, "
        "but never an exact NOT FOUND.", "Show the saved prompt and correction code.")
    extra_text(s, MARGIN, 1.97, CONTENT_W, 0.6,
               "Test-shaped rules can inflate scores without proving generality.", 19)
    extra_cards(s, [("Find", "Search finds passages."),
                    ("Ground", "Answer only from them; cite sources."),
                    ("Refuse", "Unsupported: NOT FOUND."),
                    ("Stop", "No refusal retry or keyword rule.")], y=2.7, h=2.8, flow=True)
    extra_strip(s, "NOT FOUND is final; a source tag alone does not prove support.", amber=True)

    s = extra_slide(prs, "The general prompt retained the measured scores",
        "Dev means the reused development questions; held-out means a separate small set "
        "written by the same agent. After removing special cases, dev was 15/15; held-out 11/12, with 11 full and "
        "one partial and 12/12 routes. "
        f"{H4_NOTE} "
        "On dev, A new prompt + retry scored 15/15; "
        "B new prompt without retry 15/15; C old prompt + retry 14/15 with R4 failing. "
        "A stricter prompt likely helped R4, but one run per configuration cannot prove cause. "
        "X1 is now refused through normal grounding; its cause was not isolated.",
        "experienced/TARGETED_PATCHES_HISTORY.md:145-181,223-238; outputs/assistant_heldout_eval.csv",
        "Is the prompt proven to have fixed R4? No, one run per variant.",
        "Show the historical comparison.")
    extra_table(s, ["Configuration", "Dev", "Held-out", "Held-out routes"], [
        ("Before patch removal", "15/15", "11/12", "12/12"),
        ("After patch removal", "15/15", "11/12", "12/12"),
        ("Old prompt + retry", "14/15 · R4 failed", "Not measured", "Not measured"),
    ], [3.3, 2.7, 2.55, 2.983], [0.7, 0.85, 0.85, 0.85])
    extra_text(s, MARGIN, 5.52, CONTENT_W, 0.55,
               "Held-out: 11 full, 1 partial. X1 now uses normal grounding.", 19)
    extra_strip(s, "Stricter prompt likely helped R4; one run per configuration.", amber=True)

    s = extra_slide(prs, "Retrying refusals added time but no correct answers",
        "In a temporary copy outside the repo, refusal retry was tried once per set and "
        "compared with saved no-retry runs. Dev: answerable 14/14, should-refuse 1/1; "
        "held-out 8/9, should-refuse 3/3; user 0/3, should-refuse 2/2. "
        "Maximum seconds without/with retry: dev 38.88/45.07, held-out 35.21/56.03, "
        "user 72.42/71.09. Nine attempts, none accepted, no changed answers or "
        "fabrications observed. Clause (a), recovering a correct answer, failed. "
        "The user set was already seen; small sets, agent-written expected answers, "
        "substring grading and one run limit conclusions. Substring grading looks for "
        "required text, rather than judging meaning. A prompt is an instruction to the model. These are per-set means, "
        "not per-retried-question timing.",
        "outputs/ablation_retry_dev.csv; outputs/ablation_retry_heldout.csv; "
        "outputs/ablation_retry_user.csv; outputs/assistant_eval.csv; "
        "outputs/assistant_heldout_eval.csv; outputs/assistant_user_eval.csv; "
        "experienced/TARGETED_PATCHES_HISTORY.md, Retry vs no retry experiment",
        "Does the shipped system retry NOT FOUND? No.", "Show the saved experiment table.")
    extra_table(s, ["Set", "Score\nwithout → with", "Retries\ntried / accepted",
                    "Answer\nchange", "Made-up\nanswers", "Mean time\nwithout → with"], [
        ("Dev · 15", "15/15 → 15/15", "1 / 0", "0", "0", "17.3 → 18.0 s"),
        ("Held-out · 12", "11/12 → 11/12", "3 / 0", "0", "0", "22.4 → 26.4 s"),
        ("My 5 questions", "2/5 → 2/5", "5 / 0", "0", "0", "38.8 → 52.2 s"),
    ], [1.65, 2.15, 2.45, 1.38, 1.52, 2.383], [1.05, 0.72, 0.72, 0.72], top=1.98)
    extra_text(s, MARGIN, 5.23, CONTENT_W, 0.4,
               "Old prompt + retry on the dev set: 14/15, R4 fails (new prompt: 15/15)", 18)
    box(s, MARGIN, 5.66, CONTENT_W, 0.47, fill=PANEL_ALT, inset=0.2,
        paras=[P("9 retries tried, 0 accepted. Retry stays off.", s=18, b=True, sa=0)])
    box(s, MARGIN, 6.21, CONTENT_W, 0.78, fill=PANEL_ALT, line=AMBER, line_w=2, inset=0.2,
        paras=[P("My 5 questions were already seen; sets are small; one run each; "
                 "expected answers agent-written.", s=18, sa=0)])

    s = extra_slide(prs, "The next improvements target evidence gaps and over-refusal",
        "User-question review found U1 missed the supporting passage and U3 retrieved "
        "part of the required evidence but missed the revenue passage and refused the whole "
        "question. The reviewed classification is agent-classified from source search; "
        "spot-check the cited passages. Substring grading can miss semantic meaning. "
        "These are next steps, not completed fixes.",
        "eval/assistant_user_verify.md; eval/assistant_user_questions_REVIEW.md",
        "Have these weaknesses been fixed? No.", "Show the user-question review.")
    extra_cards(s, [("Find more evidence", "Join passages for complete answers."),
                    ("Answer supported parts", "Preserve useful partial answers."),
                    ("Grade independently", "Make accuracy claims more credible.")])
    extra_strip(s, "Not yet: these are proposed improvements, not shipped fixes.", amber=True)

    s = extra_slide(prs, "Use evidence as a starting point, and check complex answers",
        "Sales answers expose SQL and results; document answers include source IDs. "
        "Exact NOT FOUND is final. These features help inspection but do not guarantee "
        "correctness: source-ID and number checks do not establish semantic support. "
        "U3 showed split evidence and whole-answer refusal; verify multi-part questions, "
        "answers drawing on multiple passages, and missing source tags.",
        "experienced/assistant.py:100-144; experienced/rag.py:201-259; "
        "eval/assistant_user_verify.md, U3",
        "Can a cited answer still be wrong? Yes; inspect the cited passage.",
        "Show the saved U3 review.")
    extra_cards(s, [("Use as a starting point", "Inspect SQL, source tags and refusals."),
                    ("Check yourself", "Multi-part questions, split evidence or missing sources.")])
    extra_strip(s, "So what: evidence supports review; it is not a correctness guarantee.")


def failure_slides(prs):
    s = extra_slide(prs, "Six questions show where answers fall short or refuse correctly",
        "These six saved cases are not six genuine failures. H4, U2 and U3 omitted evidence "
        "that was retrieved. U1 and U3 missed needed evidence; U3 also illustrates a "
        "literal-string grading limitation. U4 and U5 are defensible refusals of unsupported "
        "premises, although U4 has some useful supported background. U1, U2 and U4 also "
        "have questionable or overly rigid expected answers. Categories overlap. Retrieval "
        "means finding passages; a chunk is one passage.",
        "deck/analysis/failure_review.csv; outputs/assistant_heldout_eval.csv; "
        "outputs/assistant_user_eval.csv; docs/sh_README.md; docs/oracle_10k_fy2026.htm",
        "Are all six failures? No: U4 and U5 refused unsupported premises.",
        "Open the saved six-question review; no model was rerun.")
    extra_text(s, MARGIN, 1.98, CONTENT_W, 0.48,
               "Categories overlap; two refusals are defensible.", 18)
    extra_cards(s, [("2 · Not found", "U1, U3\nNeeded facts were missed."),
                    ("3 · Not used", "H4, U2, U3\nFound facts were omitted."),
                    ("2 · Refusals hold up", "U4, U5\nThe key premise was not established."),
                    ("4 · Grading issues", "U1, U2, U3, U4\nExpected text can mislead or be rigid.")],
                y=2.65, h=2.95, body_size=18)
    extra_strip(s, "Inspect both the evidence found and the way the answer is scored.", amber=True)

    s = extra_slide(prs, "H4: asked for five things, the answer gave one",
        "H4 asked which script resources and privileged-account roles are needed for a "
        "fresh SH schema. The saved answer named only sh_install.sql and cited SH-README#0. "
        "The first retrieved passage, SH-README#1, contains all five expected strings, "
        "including sh_create.sql, sh_populate.sql, SYSTEM and ADMIN. The second passage, "
        "SH-README#0, also contains sh_install.sql and both role examples. The third "
        "passage describes fields and the schema diagram. The two 10-K passages discuss "
        "competition and cloud services, not SH installation. The automatic substring "
        "check failed; the manual reviewer called the answer partial. The files show "
        "the evidence was retrieved but omitted, not why the model omitted it. "
        "Passage snippets: #1 'Access to' the three named scripts and privileged user; "
        "#0 'Connect as privileged user'; #13 'Schema Diagram'; 10-K #95 discusses "
        "competing offerings; 10-K #29 describes OCI services.",
        "eval/assistant_heldout_questions.csv H4; outputs/assistant_heldout_eval.csv H4; "
        "outputs/assistant_heldout_manual_review.csv H4; docs/sh_README.md lines 21-35; "
        "deck/analysis/failure_passages.csv H4",
        "Did search find the missing items? Yes, all four were in the first retrieved passage.",
        "Show the reconstructed passages and the saved answer.")
    extra_text(s, MARGIN, 1.95, CONTENT_W, 0.55,
               "What script resources and privileged-account roles are needed to create a fresh SH schema?", 16)
    labels = ["sh_install.sql", "sh_create.sql", "sh_populate.sql", "SYSTEM", "ADMIN"]
    gap = 0.12
    width = (CONTENT_W - 4 * gap) / 5
    for i, label in enumerate(labels):
        box(s, MARGIN + i * (width + gap), 2.51, width, 0.51,
            fill=PANEL_ALT, line=GRAY_L if i == 0 else AMBER, line_w=1.5, inset=0.1,
            paras=[P(label, s=16, b=True, a=PP_ALIGN.CENTER, sa=0)], align=PP_ALIGN.CENTER)
    extra_text(s, MARGIN, 3.10, CONTENT_W, 0.4,
               "Answer: sh_install.sql only; it cited the second passage.", 18)
    extra_table(s, ["Passage", "What it covers", "Omitted items in it"], [
        ("SH-README#1", "Requirements and installation", "All four"),
        ("SH-README#0", "Installation instructions", "SYSTEM and ADMIN"),
        ("SH-README#13", "Schema diagram and fields", "None"),
        ("10-K-FY2026#95", "Competition", "None"),
        ("10-K-FY2026#29", "Cloud services", "None"),
    ], [3.0, 4.65, 3.883], [0.46] * 6, top=3.49, size=16)
    extra_strip(s, "Evidence was retrieved but unused. Automatic fail; manual partial.",
                amber=True, y=6.30)

    s = extra_slide(prs, "U1 capex: the answer existed, but search missed it",
        "Capex means capital expenditure, money spent on long-lived assets. The saved "
        "question asked whether the FY2026 filing discussed a change in cloud infrastructure "
        "capex guidance or only historical figures. The filing reports $21.2 billion in "
        "FY2025 and $55.7 billion in FY2026 and says it expects the upward trend to continue "
        "in FY2027 and later. The source review did not identify a numeric future-year "
        "capex forecast or a stated change to formal guidance. Passages #240 and #241 "
        "were not among the recorded top five. The assistant said NOT FOUND. The "
        "expected refusal is partly wrong because the source has a qualitative outlook.",
        "eval/assistant_user_questions.csv U1; outputs/assistant_user_eval.csv U1; "
        "eval/assistant_user_verify.md U1; deck/analysis/failure_passages.csv U1; "
        "10-K-FY2026#240 and #241",
        "Did Oracle give a numeric capex forecast? The reviewed capex discussion did not.",
        "Show the capex paragraph and the saved five retrieved IDs.")
    extra_text(s, MARGIN, 1.97, CONTENT_W, 0.70,
               "Did Oracle's FY2026 10-K report any change in its cloud infrastructure capex "
               "guidance, or only historical figures?", 18)
    extra_cards(s, [("The filing", "$21.2bn → $55.7bn\nThe upward trend was expected to continue."),
                    ("The saved answer", "NOT FOUND\nThe relevant passages were not in the top five.")],
                y=2.72, h=2.86, body_size=19)
    extra_strip(s, "Expected refusal partly wrong; no numeric future forecast identified.",
                amber=True)

    s = extra_slide(prs, "U3 RPO vs revenue: the evidence was split across passages",
        "Remaining performance obligations, or RPO, are contracted revenues not yet "
        "recognized. The saved sources include #292, with $638 billion and the expected "
        "recognition schedule: 12 percent in the next 12 months, 34 percent in months "
        "13–36, 34 percent in months 37–60, and the remainder thereafter. The point-in-time "
        "amount changes with seasonality and large-contract timing; the percentages are "
        "expectations, not guarantees. #241 also gives the RPO amount. FY2026 total "
        "revenue of $67,357 million is in #204 and #267, neither in the saved top five. "
        "The assistant returned NOT FOUND rather than the supported part; its reason is "
        "not recorded. In the relevant passage the cleaned source says '12 %' and "
        "'34 %', while the case-insensitive substring grader expects '12%' and '34%'. "
        "A literal 12% does appear elsewhere in the filing but describes another figure.",
        "eval/assistant_user_questions.csv U3; outputs/assistant_user_eval.csv U3; "
        "eval/assistant_user_verify.md U3; 10-K-FY2026#241, #292, #204 and #267; "
        "deck/analysis/failure_passages.csv U3",
        "Why did it refuse? The saved output does not establish the model's reason.",
        "Show the RPO schedule and the separate revenue table.")
    extra_cards(s, [("Retrieved · #292", "$638bn RPO\nTiming: 12%, 34%, 34%, then remainder."),
                    ("Not in top five · #204 / #267", "$67,357m revenue\nA separate financial table.")],
                y=2.10, h=2.75, body_size=19)
    extra_text(s, MARGIN, 5.10, CONTENT_W, 0.45,
               "The assistant refused; the reason is not recorded.", 19)
    extra_strip(s, "Timing is an expectation. Exact-text grading: “12 %” ≠ “12%”.",
                amber=True)

    s = extra_slide(prs, "U2 missed a caveat; U4 and U5 refusals hold up",
        "U2 asked for setup limitations, caveats or unsupported scenarios. The first "
        "README passage on requirements, retrieved at rank two, explicitly says an "
        "existing SH schema is removed and replaced. It also contains Oracle Database "
        "19c or higher, SQLcl, privileged user and drop, all four expected substrings. "
        "Therefore the earlier review's defensible-refusal classification missed a "
        "relevant caveat, although requiring one exact list for an open-ended question "
        "is still rigid. U4 asks whether the scripts work unchanged on autonomous or "
        "cloud databases: the README does not establish that, though its prerequisites "
        "can be stated. U5 asks for the date of a third amendment; no such amendment "
        "was identified in the filing. Neither absence establishes a universal fact.",
        "eval/assistant_user_questions_REVIEW.md U2-U5; "
        "eval/assistant_user_questions.csv U2, U4, U5; outputs/assistant_user_eval.csv; "
        "SH-README#0 and #1; 10-K-FY2026#340 and #342; deck/analysis/failure_review.csv",
        "Why change the U2 interpretation? The retrieved passage explicitly warns "
        "that an existing schema is removed.",
        "Compare the earlier review with the README installation note.")
    extra_table(s, ["Question", "What the source supports", "Expected-answer note"], [
        ("U2 · setup caveats", "Existing SH is removed and replaced.", "A rigid four-term list."),
        ("U4 · cloud as-is", "No confirmation; prerequisites are stated.", "Terms alone cannot prove yes or no."),
        ("U5 · amendment date", "No third amendment identified in the filing.", "Refusal matches the expectation."),
    ], [2.55, 4.55, 4.433], [0.65, 0.98, 0.98, 0.98], top=2.17, size=18)
    extra_strip(s, "Correction: U2 had a relevant caveat in a retrieved passage.", amber=True)

    s = extra_slide(prs, "These findings suggest targeted next steps, not shipped fixes",
        "These are proposals, not implemented changes or estimates of benefit. "
        "For evidence not retrieved, search more or related passages. For incomplete "
        "answers, ask for all parts of a question and check coverage. For an "
        "all-or-nothing refusal, answer the supported portion and say what remains "
        "unsupported. For brittle substring grading, evaluate meaning rather than "
        "requiring a precise character sequence. Each proposal would need its own "
        "evaluation; none guarantees improvement.",
        "deck/analysis/failure_review.csv; eval/assistant_user_verify.md; "
        "outputs/assistant_heldout_eval.csv; outputs/assistant_user_eval.csv",
        "Have these changes been shipped? No, they are proposed only.",
        "Show the failure review and discuss how to evaluate each proposal.")
    extra_table(s, ["Observed cause", "Business-language proposal", "Status"], [
        ("Evidence not retrieved", "Find more or related passages.", "Proposed"),
        ("Answer incomplete", "Check every part of the question.", "Proposed"),
        ("Partly supported refusal", "Answer what is supported; flag gaps.", "Proposed"),
        ("Strict text grading", "Score meaning, not exact text.", "Proposed"),
    ], [3.15, 5.9, 2.483], [0.65, 0.78, 0.78, 0.78, 0.78], top=2.25, size=18)
    extra_strip(s, "Proposed, not shipped; no effect has been measured.", amber=True)


def verify_extra_geometry(prs):
    """Conservative Segoe UI word-wrap estimate with a 1.15 width factor."""
    fonts = {}
    failures = []
    checked = 0

    def check(frame, width, height, where):
        nonlocal checked
        if not any(p.text for p in frame.paragraphs):
            return
        checked += 1
        available = (width - frame.margin_left - frame.margin_right) / 914400 * 96
        vertical = (height - frame.margin_top - frame.margin_bottom) / 914400 * 96
        used = 0
        for para in frame.paragraphs:
            if not para.text:
                continue
            font_size = max((run.font.size.pt for run in para.runs if run.font.size), default=18)
            bold = any(run.font.bold for run in para.runs)
            key = (round(font_size * 96 / 72), bold)
            if key not in fonts:
                path = r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf"
                fonts[key] = ImageFont.truetype(path, key[0])
            font = fonts[key]
            count = 0
            for explicit in re.split(r"[\n\v]", para.text):
                line = ""
                for word in explicit.split():
                    candidate = (line + " " + word).strip()
                    if font.getlength(candidate) * 1.15 > available and line:
                        count += 1
                        line = word
                    else:
                        line = candidate
                    if font.getlength(word) * 1.15 > available:
                        failures.append(f"{where}: word too wide: {word!r}")
                count += 1
            used += count * font_size * 96 / 72 * 1.2
            if para.space_after:
                used += para.space_after.pt * 96 / 72
        if used > vertical + 1:
            failures.append(f"{where}: needs {used / 96:.2f}in, has {vertical / 96:.2f}in")

    existing_failures = []
    for number, slide in enumerate(prs.slides, 1):
        before = len(failures)
        for index, shape in enumerate(slide.shapes, 1):
            if shape.has_text_frame:
                check(shape.text_frame, shape.width, shape.height, f"slide {number} shape {index}")
            if shape.has_table:
                table = shape.table
                for r, row in enumerate(table.rows):
                    for c, cell in enumerate(row.cells):
                        check(cell.text_frame, table.columns[c].width, row.height,
                              f"slide {number} table {r + 1},{c + 1}")
        if number <= 26:
            existing_failures.extend(failures[before:])
            del failures[before:]
    print(f"Geometry: {checked} text boxes and table cells checked (width factor 1.15).")
    if existing_failures:
        print("Existing slides: estimated overflow (left unchanged):\n" + "\n".join(existing_failures))
    if failures:
        raise ValueError("Geometry failures:\n" + "\n".join(failures))
    print("New slides: no estimated overflow.")


def preserve_original_chart_workbook(prs):
    """Keep the original editable chart workbook, including its creation metadata."""
    if not OUT.exists():
        return
    old = Presentation(OUT)
    if len(old.slides) < 8:
        raise ValueError("Existing deck has fewer than eight slides; refusing to replace it.")
    old_charts = [shape.chart for shape in old.slides[5].shapes if shape.has_chart]
    new_charts = [shape.chart for shape in prs.slides[5].shapes if shape.has_chart]
    if len(old_charts) != 1 or len(new_charts) != 1:
        raise ValueError("Expected one original chart on slide 6.")
    old_bytes = old_charts[0].part.chart_workbook.xlsx_part.blob
    new_part = new_charts[0].part.chart_workbook.xlsx_part
    with ZipFile(BytesIO(old_bytes)) as previous, ZipFile(BytesIO(new_part.blob)) as current:
        old_names = set(previous.namelist()) - {"docProps/core.xml"}
        new_names = set(current.namelist()) - {"docProps/core.xml"}
        if old_names != new_names or any(previous.read(n) != current.read(n) for n in old_names):
            raise ValueError("Existing slide 6 chart data differs from the builder; refusing overwrite.")
    new_part._blob = old_bytes


def build():
    if OUT.with_name("~$" + OUT.name).exists():
        raise RuntimeError("PowerPoint lock file exists; close the deck before rebuilding.")
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W_IN)
    prs.slide_height = Inches(SLIDE_H_IN)
    slide_1_cover(prs)
    slide_2_router(prs)
    slide_3_sql(prs)
    slide_4_rag(prs)
    slide_5_patches(prs)
    slide_6_chart(prs)
    slide_8_independent(prs)
    preserve_original_chart_workbook(prs)
    extra_slides(prs)
    failure_slides(prs)
    verify_extra_geometry(prs)
    prs.save(OUT)
    print(f"Wrote {OUT} with {len(prs.slides)} slides")


if __name__ == "__main__":
    build()
