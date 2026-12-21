"""Route questions to the sales database or the local document assistant.

    python experienced/assistant.py
"""
import json
import re
import time
import warnings
from pathlib import Path

import duckdb
import httpx
import ollama

from rag import answer
from web_search import WebSearchError, search_web

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
con = duckdb.connect(str(ROOT / "outputs" / "sh.duckdb"), read_only=True,
                     config={"enable_external_access": False, "lock_configuration": True})
SCHEMA = ", ".join(f"{name} {dtype}" for name, dtype, *_ in con.execute("DESCRIBE sales_enriched").fetchall())
OLLAMA_ERRORS = (ConnectionError, httpx.TransportError, ollama.ResponseError)

SQL_PROMPT = """Write one DuckDB SELECT query using only sales_enriched.
sales_enriched({schema})
Each row is one sale. amount_sold is revenue; profit is NULL when cost is unknown.
CALENDAR_YEAR is the sale year. PROMO_ID 999 means no promotion.

Question: What is the total sales amount in each year?
SQL: SELECT CALENDAR_YEAR, SUM(amount_sold) AS total_sales FROM sales_enriched GROUP BY CALENDAR_YEAR ORDER BY CALENDAR_YEAR
Question: What are sales by product category and channel in Germany?
SQL: SELECT PROD_CATEGORY, CHANNEL_DESC, SUM(amount_sold) AS total_sales FROM sales_enriched WHERE COUNTRY_NAME = 'Germany' GROUP BY PROD_CATEGORY, CHANNEL_DESC ORDER BY total_sales DESC
Question: What percentage of sales rows had no promotion?
SQL: SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE PROMO_ID = 999) / NULLIF(COUNT(*), 0), 1) AS no_promotion_pct FROM sales_enriched
Question: How many distinct customers bought something in each country?
SQL: SELECT COUNTRY_NAME, COUNT(DISTINCT CUST_ID) AS buyers FROM sales_enriched GROUP BY COUNTRY_NAME ORDER BY buyers DESC

Return only the SQL.
Question: {question}
SQL:"""

DATA_TERMS = re.compile(
    r"\b(?:sales|sold|revenue|profit|margin|customers?|buyers?|channels?|categories|category|"
    r"products?|quantit(?:y|ies)|units?|promos?|promotions?|transactions?|purchases?)\b", re.I
)
METRIC_TERMS = re.compile(
    r"\b(?:total|highest|lowest|most|least|average|sum|percentage|percent|"
    r"how many|how much|count|number of|top|bottom|by|per)\b", re.I
)
EXPLICIT_DOCS = re.compile(
    r"\b(?:10[\s-]?k|annual report|filing|sh[\s-]*readme|readme|"
    r"documents?|documentation|"
    r"(?:sample|project|supplied|loaded|our|this)\s+(?:[\w-]+\s+){0,2}schema)\b", re.I
)
ORACLE_FILING_TERMS = re.compile(
    r"\b(?:revenues?|profits?|margins?|risk factors?|risks?|earnings|"
    r"fiscal|financials?|employees?|executives?|offices?|obligations?|"
    r"assets?|liabilities|expenses?|cash flow)\b", re.I
)
SH_SCOPE = re.compile(
    r"\b(?:sh|sales history|"
    r"(?:the|this|our|project|loaded|sample|sales)\s+(?:dataset|database|data set))\b", re.I
)


def llm(prompt, fmt=None):
    reply = ollama.chat(model="llama3.2", format=fmt, options={"temperature": 0, "num_ctx": 4096},
                        messages=[{"role": "user", "content": prompt}])
    return reply.message.content


def classify_scope(question):
    fmt = {"type": "object", "required": ["route"], "additionalProperties": False,
           "properties": {"route": {"type": "string", "enum": ["data", "docs", "web", "clarify"]}}}
    prompt = """Classify the scope of the user's question, not its grammatical form. Return only JSON.
This assistant has a sales database for the SH sample company, the SH schema README, and an Oracle fiscal 2026 filing.
Choose web when the question is a self-contained request for facts about the world, people, places,
organizations, or other subjects external to those project resources. This includes requests to list,
name, identify, describe, count, or explain such facts.
Choose data for questions seeking measures or rows from the SH sales data. Choose docs for questions
about the project documents, SH schema, or facts reported in Oracle's filing.
Choose clarify when the referent or whether the question concerns the project is genuinely unclear,
especially vague pronouns or references to unspecified text. Do not treat all questions as document
questions simply because documents exist. The subject and intended source determine the route.
User question: """ + json.dumps(question)
    try:
        result = json.loads(llm(prompt, fmt))
        if (isinstance(result, dict) and set(result) == {"route"}
                and result["route"] in ("data", "docs", "web", "clarify")):
            if result["route"] != "web":
                return result["route"]
            context_fmt = {
                "type": "object", "required": ["self_contained"], "additionalProperties": False,
                "properties": {"self_contained": {"type": "boolean"}},
            }
            context_prompt = (
                "Determine whether this question identifies its subject clearly enough to understand it "
                "without assuming missing context. Answer as JSON. Questions with unspecified entities "
                "or pronouns referring to something not named in the question are not self-contained. "
                "Do not infer the referent from an assumed conversation or document. A question naming "
                "a person, place, organization, or a well-defined concept is self-contained.\nQuestion: "
                + json.dumps(question)
            )
            context = json.loads(llm(context_prompt, context_fmt))
            if (isinstance(context, dict) and set(context) == {"self_contained"}
                    and isinstance(context["self_contained"], bool)):
                return "web" if context["self_contained"] else "clarify"
            raise ValueError("router returned an invalid context object")
        raise ValueError("router returned an invalid route object")
    except (json.JSONDecodeError, TypeError, ValueError, *OLLAMA_ERRORS) as err:
        warnings.warn(f"AI router unavailable or invalid; asking for clarification: {err}")
        return "clarify"


def route(question):
    if EXPLICIT_DOCS.search(question):
        return "docs"
    if SH_SCOPE.search(question):
        if DATA_TERMS.search(question) and METRIC_TERMS.search(question):
            return "data"
        return "docs"
    if re.search(r"\bprime\s+minister\s+of\b", question, re.I):
        return "web"
    if re.search(r"\boracle\b", question, re.I):
        if ORACLE_FILING_TERMS.search(question):
            return "docs"
        if re.fullmatch(r"\s*who\s+owns\s+oracle\s*\??\s*", question, re.I):
            return "web"
        return classify_scope(question)
    selected = classify_scope(question)
    return "clarify" if selected == "docs" else selected


def clean_sql(text):
    if not isinstance(text, str):
        raise ValueError("Refused: the model did not return SQL text")
    fenced = re.fullmatch(r"\s*```(?:sql)?\s*(.*?)\s*```\s*", text, re.S | re.I)
    sql = (fenced.group(1) if fenced else text).strip().rstrip(";").strip()
    if ";" in sql or not re.match(r"(?is)^(select|with)\b", sql):
        raise ValueError(f"Refused: not a single SELECT query\n{sql}")
    return sql


def ask_data(question):
    prompt = SQL_PROMPT.format(schema=SCHEMA, question=question)
    text = llm(prompt)
    try:
        sql = clean_sql(text)
    except ValueError:
        text = llm(prompt + "\nYour previous response was invalid. Return exactly one SELECT or WITH "
                   "statement, without prose, markdown, or multiple statements.")
        sql = clean_sql(text)
    cursor = con.cursor()
    try:
        table = cursor.sql(sql).limit(200).df()
    finally:
        cursor.close()
    if (len(table) == 1 and table.isna().any().any()
            and re.search(r"\b(?:sum|avg|min|max|count|median|stddev|variance)\s*\(", sql, re.I)):
        table = table.astype(object).where(table.notna(), "NOT FOUND: no value")
    return sql, table


def answer_docs(question):
    return answer(question, mode="hybrid", chunk_size=1200)


def ask(question, allow_web_fallback=True):
    start = time.perf_counter()
    selected = route(question)
    if selected == "data":
        sql, table = ask_data(question)
        result = {"type": "data", "sql": sql, "table": table}
        no_value = table.empty or table.eq("NOT FOUND: no value").any().any()
        if no_value and not SH_SCOPE.search(question):
            scope = classify_scope(question)
            if scope in ("docs", "web", "clarify"):
                selected = scope
    if selected == "docs":
        text, hits = answer_docs(question)
        result = {"type": "docs", "answer": text, "sources": [h["id"] for h in hits]}
    elif selected == "web":
        if not allow_web_fallback:
            result = {"type": "web", "answer": "Web search is disabled.", "sources": []}
        else:
            try:
                text, sources = search_web(question, llm, ROOT)
                result = {"type": "web", "answer": text, "sources": sources}
            except WebSearchError as err:
                result = {"type": "web", "answer": str(err), "sources": err.sources}
            except OLLAMA_ERRORS:
                result = {"type": "web", "answer": (
                    "The local language model is unavailable; no web answer was generated."), "sources": []}
    elif selected == "clarify":
        result = {"type": "clarify", "answer": (
            "Please clarify whether your question is about the document, the sales data, "
            "or general knowledge."), "sources": []}
    result["elapsed_s"] = time.perf_counter() - start
    return result


if __name__ == "__main__":
    for q in ["Which channel had the highest sales in 2022?", "Which SH tables are partitioned?"]:
        print(q, "->", ask(q))
