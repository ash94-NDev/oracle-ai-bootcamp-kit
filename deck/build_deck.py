"""Build deck/demo_deck.pptx: the 8-slide demo deck for the Experienced-track assistant.

Run from any directory:  python deck/build_deck.py
All figures come from deck/DEMO_DECK.md (Fact sheet), README.md, experienced/TARGETED_PATCHES_HISTORY.md
and outputs/*.csv. Theme tokens are documented in deck/THEME.md.
"""
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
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
    set_notes(s, """TALK TRACK
Two patches were written to pass specific test questions, which is the wrong reason to add a rule. Both are gone now. R4 had a retry gate for install, database, version and tool questions; it was replaced by a stricter general grounding prompt, and NOT FOUND is final. X1 had a keyword refusal for fictional, SH and CEO wording; it was removed, and X1 is now refused through the normal RAG grounding. The result is dev 15/15, held-out 11/12 (11 full, 1 partial) and routes 12/12 (experienced/TARGETED_PATCHES_HISTORY.md, R4 and X1 sections).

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
    set_notes(s, """TALK TRACK
Routing was the biggest lever. On the same 15 questions, correct answers went from 8 to 14 at the routing checkpoint, and correct routes went from 8 to 15. The final result is 15 of 15 on dev, with the two targeted patches since removed (slide 5), and 11 of 12 on the held-out set. The chart values come from the README iteration history (README.md:164-168).

LIKELY QUESTION
Does 15/15 prove it generalizes? No. The same 15 questions guided the fixes, so this is a regression baseline. The held-out set is small, agent-written and graded by substrings (experienced/eval_assistant.py:23-26 and :106).

FALLBACK
Show the chart and the README iteration table at README.md:164-180, and the saved outputs/assistant_heldout_eval.csv.""")


def slide_7_retry(prs):
    s = new_slide(prs)
    title(s, "Retry vs no retry: nine retries attempted, none accepted")
    header = ["Configuration", "Dev (15)", "Held-out (12)", "User (5)"]
    rows = [
        ("A · New prompt + retry", "15/15", "not measured separately", "not measured separately"),
        ("B · New prompt, no retry (shipped)", "15/15", "not measured separately", "not measured separately"),
        ("C · Old prompt + retry", "14/15 (R4 fails)", "not measured separately", "not measured separately"),
        ("Shipped prompt, retry on (temp copy)", "15/15", "11/12", "2/5"),
        ("Shipped prompt, retry off", "15/15", "11/12", "2/5"),
    ]
    col_w = [4.1, 2.3, 2.6, 2.53]
    row_h = [0.5, 0.7, 0.7, 0.7, 0.55, 0.55]
    table_shape = s.shapes.add_table(len(rows) + 1, 4, Inches(MARGIN), Inches(CARD_Y),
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
    for r, values in enumerate(rows, start=1):
        for c, text in enumerate(values):
            color = MUTED if text == "not measured separately" else INK
            style_cell(table.cell(r, c), [P(text, s=FONT_SIZE_TABLE, c=color, b=(c == 0 and False), sa=0)],
                       PANEL)
    textbox(s, MARGIN, 5.8, 10.5, 1.2,
            [P("9 retries attempted, 0 accepted, no answer changed. Mean elapsed rose 0.7 s (dev), "
               "4.0 s (held-out), 13.3 s (user). Retry stays off.", s=FONT_SIZE_BODY, c=INK, b=True,
               sa=0)])
    slide_number(s, 7)
    set_notes(s, """TALK TRACK
The retry was tested as a temporary variant and left off. Nine retries were attempted across the three sets and none was accepted: no answer changed, no fabrication was observed, and the assistant still refuses with NOT FOUND. The retry cost time. The measured mean elapsed time rose by 0.7 s on dev, 4.0 s on held-out and 13.3 s on the user set (README.md:184-190). Per retried question, the only dev pair we have is X1, which took 44 s more with the retry (outputs/ablation_dev_B_no_retry.csv and outputs/ablation_retry_dev.csv).

The table shows only measured cells. "Not measured separately" means the run was not recorded per configuration, so no number is implied.

Pre-stated rule: the Day 3 rule was "NOT FOUND when unsure" (experienced/TARGETED_PATCHES_HISTORY.md:225). The retry rule failed on clause (a), so the retry was not kept. The retry variant was tested on a temp copy outside the repo; the shipped code was not changed.

LIKELY QUESTION
Does the system retry on NOT FOUND? No. The retry was tested and not shipped, so NOT FOUND is final (README.md:205).

FALLBACK
Show the ablation rows in experienced/TARGETED_PATCHES_HISTORY.md:267-288 and the CSVs in outputs/ablation_*.csv.""")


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
    slide_number(s, 8)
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


def build():
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W_IN)
    prs.slide_height = Inches(SLIDE_H_IN)
    slide_1_cover(prs)
    slide_2_router(prs)
    slide_3_sql(prs)
    slide_4_rag(prs)
    slide_5_patches(prs)
    slide_6_chart(prs)
    slide_7_retry(prs)
    slide_8_independent(prs)
    prs.save(OUT)
    print(f"Wrote {OUT} with {len(prs.slides)} slides")


if __name__ == "__main__":
    build()
