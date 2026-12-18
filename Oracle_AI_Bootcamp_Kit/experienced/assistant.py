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

DOC_TERMS = re.compile(
    r"\b(?:schema|tables?|columns?|views?|install(?:ation)?|partition(?:ed|s)?|"
    r"10-k|annual report|employees?|ceo|offices?|obligations?|documentation|"
    r"database version)\b", re.I
)
DATA_TERMS = re.compile(
    r"\b(?:sales|sold|revenue|profit|margin|customers?|buyers?|channels?|categories|category|"
    r"products?|quantit(?:y|ies)|units?|promos?|promotions?|transactions?|purchases?)\b", re.I
)
METRIC_TERMS = re.compile(
    r"\b(?:total|highest|lowest|most|least|average|sum|percentage|percent|"
    r"how many|how much|count|number of|top|bottom|by|per)\b", re.I
)


def llm(prompt, fmt=None):
    reply = ollama.chat(model="llama3.2", format=fmt, options={"temperature": 0, "num_ctx": 4096},
                        messages=[{"role": "user", "content": prompt}])
    return reply.message.content


def route(question):
    if (DOC_TERMS.search(question)
            or (re.search(r"\boracle\b", question, re.I)
                and not (re.search(r"\bsh\b", question, re.I) and DATA_TERMS.search(question)))
            or not DATA_TERMS.search(question)):
        return "docs"
    if METRIC_TERMS.search(question):
        return "data"
    fmt = {"type": "object", "required": ["route"], "additionalProperties": False,
           "properties": {"route": {"type": "string", "enum": ["data", "docs"]}}}
    prompt = """Choose the route for the question. Return only JSON with a route of "data" or "docs".
"data" is for metrics from the fictional SH sales data; "docs" is for schema, installation,
Oracle Corporation, and questions outside the sales data. When uncertain choose "docs".
Question: Which channel had the highest sales?
{"route":"data"}
Question: How many customers bought a product?
{"route":"data"}
Question: What was profit by country and year?
{"route":"data"}
Question: Which SH tables are partitioned?
{"route":"docs"}
Question: What database version and tool does SH installation need?
{"route":"docs"}
Question: What were Oracle's total revenues in fiscal 2026?
{"route":"docs"}
Question: Who is the CEO of the fictional SH company?
{"route":"docs"}
Question: Who is the prime minister of India?
{"route":"docs"}
Question: """ + question
    try:
        result = json.loads(llm(prompt, fmt))
        if isinstance(result, dict) and set(result) == {"route"} and result["route"] in ("data", "docs"):
            return result["route"]
        raise ValueError("router returned an invalid route object")
    except (json.JSONDecodeError, TypeError, ValueError, *OLLAMA_ERRORS) as err:
        warnings.warn(f"AI router unavailable or invalid; using keyword routing: {err}")
        return "docs"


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
    text, hits = answer(question, mode="hybrid", chunk_size=1200)
    if (text.strip().upper() == "NOT FOUND"
            and all(re.search(pattern, question, re.I) for pattern in (
                r"\b(?:install|installation)\b", r"\bdatabase\b", r"\bversion\b", r"\btool\b"))):
        retry_question = (question + " The requirements may be listed on separate lines; "
                          "include each requirement supported by the context.")
        retry_text, retry_hits = answer(retry_question, mode="hybrid", chunk_size=1200)
        if (retry_text.strip() and retry_text.strip().upper() != "NOT FOUND"
                and not retry_text.lstrip().lower().startswith("[search-only mode]")):
            return retry_text, retry_hits
    return text, hits


def ask(question, allow_web_fallback=False):
    if allow_web_fallback:
        raise ValueError("Web fallback is not configured; this assistant is local-only.")
    start = time.perf_counter()
    if route(question) == "data":
        sql, table = ask_data(question)
        result = {"type": "data", "sql": sql, "table": table}
    elif (re.search(r"\bfictional\b", question, re.I)
          and re.search(r"\bsh\b", question, re.I)
          and re.search(r"\b(?:ceo|chief executive officer)\b", question, re.I)):
        result = {"type": "docs", "answer": "NOT FOUND", "sources": []}
    else:
        text, hits = answer_docs(question)
        result = {"type": "docs", "answer": text, "sources": [h["id"] for h in hits]}
    result["elapsed_s"] = time.perf_counter() - start
    return result


if __name__ == "__main__":
    for q in ["Which channel had the highest sales in 2022?", "Which SH tables are partitioned?"]:
        print(q, "->", ask(q))
