"""Run the approved evaluation through the same assistant entry point as the UI."""

import csv
import hashlib
import json
import msvcrt
import os
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import quote, quote_plus

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "eval"
QUESTIONS = EVAL / "questions_100.csv"
REFERENCE = EVAL / "reference_sql_100.sql"
RESULTS = EVAL / "results.csv"
PROGRESS = EVAL / "eval_100_progress.sqlite3"
LOCK = EVAL / "eval_100.lock"
MAX_WEB_SEARCHES = 30

sys.path.insert(0, str(ROOT / "experienced"))
import assistant  # noqa: E402

FIELDS = [
    "id", "question", "expected_route", "difficulty", "expected_answer",
    "actual_route", "answer", "route_pass", "answer_pass", "grading_note", "time_s", "error",
    "sql", "sources", "web_searches", "web_evidence", "status",
]
ROUTE_LABELS = {"data": "SQL", "docs": "RAG", "web": "Web", "clarify": "Clarify"}
SECRET = os.environ.get("SERPAPI_API_KEY") or dotenv_values(ROOT / ".env").get("SERPAPI_API_KEY") or ""


def redact(value):
    text = str(value)
    if SECRET:
        for secret in {SECRET, quote(SECRET, safe=""), quote_plus(SECRET)}:
            text = text.replace(secret, "[REDACTED]")
    return text


def signature():
    digest = hashlib.sha256()
    for path in (QUESTIONS, REFERENCE):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def publish(connection, order):
    records = {
        row[0]: json.loads(row[1])
        for row in connection.execute("SELECT id, payload FROM results")
    }
    temporary = RESULTS.with_name(RESULTS.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records[item] for item in order if item in records)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, RESULTS)


def store(connection, record):
    payload = json.dumps(record, ensure_ascii=False)
    with connection:
        connection.execute(
            "INSERT INTO results (id, status, payload) VALUES (?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET status=excluded.status, payload=excluded.payload",
            (record["id"], record["status"], payload),
        )


def main():
    with LOCK.open("a+b") as lock:
        if lock.seek(0, os.SEEK_END) == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError("Another evaluation runner holds the lock.") from None
        try:
            run()
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def run():
    if RESULTS.exists() and not PROGRESS.exists():
        raise RuntimeError("Existing results.csv has no matching progress database; refusing to overwrite it.")
    with QUESTIONS.open(encoding="utf-8", newline="") as source:
        questions = list(csv.DictReader(source))
    if len(questions) != 100 or len({item["id"] for item in questions}) != 100:
        raise ValueError("The approved question file must have 100 unique IDs.")
    question_order = [item["id"] for item in questions]
    with closing(sqlite3.connect(PROGRESS)) as connection:
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS results (id TEXT PRIMARY KEY, status TEXT NOT NULL, payload TEXT NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS web_searches (number INTEGER PRIMARY KEY, question_id TEXT NOT NULL)")
        previous = connection.execute("SELECT value FROM metadata WHERE key='signature'").fetchone()
        current = signature()
        if previous and previous[0] != current:
            raise RuntimeError("Questions or reference SQL changed since the evaluation began; refusing to resume.")
        if not previous:
            with connection:
                connection.execute("INSERT INTO metadata (key, value) VALUES ('signature', ?)", (current,))

        interrupted = connection.execute(
            "SELECT payload FROM results WHERE status='IN_PROGRESS'"
        ).fetchall()
        for (payload,) in interrupted:
            record = json.loads(payload)
            record["web_searches"] = connection.execute(
                "SELECT COUNT(*) FROM web_searches WHERE question_id=?", (record["id"],)
            ).fetchone()[0]
            record.update(
                status="INTERRUPTED",
                error="Interrupted after starting; not retried automatically.",
                route_pass="REVIEW",
                answer_pass="REVIEW",
            )
            store(connection, record)
        if interrupted:
            publish(connection, question_order)

        completed = {row[0] for row in connection.execute("SELECT id FROM results")}
        execution_order = sorted(questions, key=lambda item: item["expected_route"] != "Web")
        original_search = assistant.search_web
        original_route = assistant.route
        original_answer_docs = assistant.answer_docs
        current_record = None

        def capture_route(question):
            selected = original_route(question)
            current_record["actual_route"] = ROUTE_LABELS.get(selected, selected)
            return selected

        def capture_docs(question):
            current_record["actual_route"] = "RAG"
            return original_answer_docs(question)

        def bounded_search(question, llm, root):
            nonlocal current_record
            current_record["actual_route"] = "Web"
            with connection:
                used = connection.execute("SELECT COUNT(*) FROM web_searches").fetchone()[0]
                if used >= MAX_WEB_SEARCHES:
                    message = "Evaluation web-search limit reached; search not sent."
                    current_record["error"] = message
                    raise assistant.WebSearchError(message)
                connection.execute(
                    "INSERT INTO web_searches (question_id) VALUES (?)", (current_record["id"],)
                )
            current_record["web_searches"] += 1

            def capture_llm(prompt, fmt=None):
                marker = "\nResults:\n"
                if marker in prompt:
                    evidence = []
                    for line in prompt.split(marker, 1)[1].splitlines():
                        number, item = line.split("] ", 1)
                        evidence.append({"number": int(number[1:]), **json.loads(item)})
                    current_record["web_evidence"] = redact(json.dumps(evidence, ensure_ascii=False))
                return llm(prompt, fmt)

            try:
                return original_search(question, capture_llm, root)
            except Exception as exc:
                current_record["error"] = redact(f"{type(exc).__name__}: {exc}")
                raise

        assistant.search_web = bounded_search
        assistant.route = capture_route
        assistant.answer_docs = capture_docs
        try:
            for item in execution_order:
                if item["id"] in completed:
                    continue
                current_record = {
                    **item,
                    "actual_route": "",
                    "answer": "",
                    "route_pass": "REVIEW",
                    "answer_pass": "REVIEW",
                    "grading_note": "",
                    "time_s": "",
                    "error": "",
                    "sql": "",
                    "sources": "",
                    "web_searches": 0,
                    "web_evidence": "",
                    "status": "IN_PROGRESS",
                }
                store(connection, current_record)
                publish(connection, question_order)
                started = time.perf_counter()
                try:
                    result = assistant.ask(item["question"])
                    actual = ROUTE_LABELS.get(result["type"], result["type"])
                    current_record["actual_route"] = actual
                    current_record["route_pass"] = "PASS" if actual == item["expected_route"] else "FAIL"
                    if "table" in result:
                        current_record["answer"] = redact(result["table"].to_json(orient="records", force_ascii=False))
                        current_record["sql"] = redact(result["sql"])
                    else:
                        current_record["answer"] = redact(result.get("answer", ""))
                    current_record["sources"] = redact(json.dumps(result.get("sources", []), ensure_ascii=False))
                    current_record["time_s"] = round(result["elapsed_s"], 3)
                except Exception as exc:
                    current_record["error"] = redact(f"{type(exc).__name__}: {exc}")
                    current_record["time_s"] = round(time.perf_counter() - started, 3)
                    if current_record["actual_route"]:
                        current_record["route_pass"] = (
                            "PASS" if current_record["actual_route"] == item["expected_route"] else "FAIL"
                        )
                current_record["status"] = "COMPLETED"
                store(connection, current_record)
                publish(connection, question_order)
                total_web = connection.execute("SELECT COUNT(*) FROM web_searches").fetchone()[0]
                print(
                    f"{item['id']}: route={current_record['actual_route'] or 'ERROR'} "
                    f"route_pass={current_record['route_pass']} web_searches={total_web}",
                    flush=True,
                )
        finally:
            assistant.search_web = original_search
            assistant.route = original_route
            assistant.answer_docs = original_answer_docs
        print("Evaluation calls complete; answer grading is still required.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(redact(f"Evaluation stopped: {type(exc).__name__}: {exc}"), file=sys.stderr)
        raise SystemExit(1) from None
