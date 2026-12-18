"""Streamlit front end. Run with: streamlit run experienced/app.py"""
import ollama
import streamlit as st

from assistant import OLLAMA_ERRORS, ask

EXAMPLES = [
    "Which channel had the highest sales in 2022?",
    "What percentage of sales rows had no promotion?",
    "Which SH tables are partitioned?",
    "What were Oracle's total revenues in fiscal 2026?",
    "Who is the CEO of the fictional SH sample company?",
]

st.set_page_config(page_title="Ask Oracle SH", page_icon="🔎")
st.title("🔎 Ask Oracle SH: data + documents")

with st.sidebar:
    st.subheader("Ollama status")
    try:
        ollama.list()
    except OLLAMA_ERRORS as err:
        st.warning(f"Ollama unavailable: {err}")
    else:
        st.success("Ollama is reachable")
    st.subheader("Example questions")
    example = st.radio("Choose an example", EXAMPLES, index=None)

question = st.text_input("Ask about 2019-2022 sales or the Oracle documents", value=example or "")
if question:
    with st.spinner("Thinking..."):
        try:
            result = ask(question)
        except Exception as err:
            st.error(f"Could not answer: {err}")
            st.stop()
    st.caption(f"Path: {result['type']} | Time: {result['elapsed_s']:.2f} s")
    if result["type"] == "data":
        st.code(result["sql"], language="sql")
        st.dataframe(result["table"])
    else:
        st.markdown(result["answer"])
        st.caption("Sources: " + ", ".join(result["sources"]))
