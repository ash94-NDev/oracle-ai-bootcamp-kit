"""Streamlit front end. Run with: streamlit run experienced/app.py"""
import re
from urllib.parse import urlparse

import ollama
import streamlit as st

from assistant import OLLAMA_ERRORS, ask

EXAMPLES = [
    "Which channel had the highest sales in 2022?",
    "What percentage of sales rows had no promotion?",
    "Which SH tables are partitioned?",
    "What were Oracle's total revenues in fiscal 2026?",
    "Who is the CEO of the fictional SH sample company?",
    "How many provinces are in Canada?",
]

st.set_page_config(page_title="Ask Oracle SH", page_icon="🔎")
title_col, toggle_col = st.columns([4, 1])
title_col.subheader("Ask Oracle SH")
with toggle_col:
    dark_mode = st.toggle("Dark mode", value=True, key="dark_mode")
if not dark_mode:
    st.markdown("""
        <style>
        [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
            background: #ffffff; color: #172033;
        }
        [data-testid="stSidebar"] { background: #f0f3f8; color: #172033; }
        [data-testid="stAppViewContainer"] :is(h1, h2, h3, p, label),
        [data-testid="stSidebar"] :is(h1, h2, h3, p, label) { color: #172033; }
        [data-testid="stTextInput"] input {
            background: #ffffff; color: #172033; border: 1px solid #94a3b8;
        }
        [data-testid="stForm"], [data-testid="stExpander"],
        [data-testid="stVerticalBlockBorderWrapper"] > div {
            background: #ffffff; border-color: #cbd5e1;
        }
        [data-testid="stBaseButton-secondary"], [data-testid="stBaseLinkButton-secondary"] {
            background: #ffffff; color: #172033; border-color: #94a3b8;
        }
        [data-testid="stBaseLinkButton-secondary"] p { color: #1d4ed8; }
        [data-testid="stBaseButton-primary"] { background: #2563eb; color: #ffffff; }
        [data-testid="stBaseButton-primary"] p { color: #ffffff; }
        [data-testid="stAppViewContainer"] a { color: #1d4ed8; }
        .stMarkdownBadge { background: #dbeafe !important; color: #1d4ed8 !important; }
        </style>
    """, unsafe_allow_html=True)
st.caption("Ask about sales data, Oracle documents or general knowledge")

example = None
with st.sidebar:
    st.subheader("Example questions")
    for index, item in enumerate(EXAMPLES):
        if st.button(item, key=f"example_{index}", use_container_width=True):
            example = item
    st.subheader("Ollama status")
    try:
        ollama.list()
    except OLLAMA_ERRORS as err:
        st.warning(f"Ollama unavailable: {err}")
    else:
        st.success("Ollama is reachable")

if example is not None:
    st.session_state["question"] = example

with st.form("question_form"):
    question = st.text_input("Your question", key="question")
    submitted = st.form_submit_button("Ask", type="primary")

question_to_ask = example if example is not None else question.strip() if submitted else ""
if question_to_ask:
    with st.spinner("Finding your answer..."):
        try:
            st.session_state["result"] = ask(question_to_ask)
        except Exception as err:
            st.session_state.pop("result", None)
            st.error(f"Could not answer: {err}")
            st.stop()

if "result" in st.session_state:
    result = st.session_state["result"]
    with st.container(border=True):
        route_label = {"data": "SQL", "docs": "RAG", "web": "Web"}.get(result["type"], "Clarify")
        badge = f":blue-badge[{route_label}]" if hasattr(st, "badge") else f":blue-background[**{route_label}**]"
        st.markdown(f"{badge} &nbsp; {result['elapsed_s']:.2f} s")
        if result["type"] == "data":
            st.code(result["sql"], language="sql")
            st.dataframe(result["table"])
        else:
            answer = result["answer"]
            if result["type"] == "web":
                answer = re.sub(
                    r"\[[0-9]+\](?:[ \t]*,?[ \t]*\[[0-9]+\]){2,}",
                    lambda match: "".join(re.findall(r"\[[0-9]+\]", match.group())[:2]),
                    answer,
                )
            st.markdown(answer)
            not_found = answer.strip().casefold() in ("not found", "not found in the document.")
            if not not_found and result["type"] == "web" and result["sources"]:
                cited = {int(number) for number in re.findall(r"\[([0-9]+)\]", answer)}
                sources = list(enumerate(result["sources"], start=1))

                def show_links(items):
                    for number, source in items:
                        if isinstance(source, dict):
                            url = source["link"]
                            title = source.get("title")
                        else:
                            url, title = source, None
                        label = title or urlparse(url).hostname or url
                        st.link_button(f"[{number}] {label}", url)

                st.markdown("**Sources**")
                show_links([(number, source) for number, source in sources if number in cited])
                more = [(number, source) for number, source in sources if number not in cited]
                if more:
                    with st.expander("More results"):
                        show_links(more)
            elif not not_found and result["sources"]:
                st.caption("Sources: " + ", ".join(result["sources"]))
