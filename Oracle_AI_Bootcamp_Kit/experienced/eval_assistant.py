"""Evaluate the local assistant once per question.

Run from the kit directory: python -B experienced/eval_assistant.py
"""
import csv
import argparse
import time
from collections import Counter
from unittest.mock import patch

import assistant

ROOT = assistant.ROOT
FIELDS = ("id", "question", "expected_route", "actual_route", "expected",
          "actual_output", "passed", "failure_reason", "elapsed_s")
FIXES = {
    "execution error": "Inspect the recorded exception; fix the model, SQL, or RAG failure and retry.",
    "wrong route": "Add representative router examples or refine the fallback routing rules.",
    "answer mismatch": "Inspect the generated SQL or retrieved passages and improve grounding and examples.",
}


def grade(expected, output):
    if expected == "NOT_FOUND":
        return output.strip().upper() == "NOT FOUND"
    return all(part.casefold() in output.casefold() for part in expected.split("|"))


def save(rows, out):
    path = ROOT / "outputs" / out
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Evaluate the local assistant.")
    parser.add_argument("--questions", default="assistant_test_questions.csv")
    parser.add_argument("--out", default="assistant_eval.csv")
    args = parser.parse_args()

    questions_path = ROOT / "eval" / args.questions
    with questions_path.open(encoding="utf-8", newline="") as file:
        questions = list(csv.DictReader(file))
    original_route = assistant.route
    rows = []
    failures = Counter()

    for test in questions:
        selected = []

        def capture_route(question):
            route = original_route(question)
            selected.append(route)
            return route

        start = time.perf_counter()
        try:
            with patch.object(assistant, "route", side_effect=capture_route):
                result = assistant.ask(test["question"])
            actual_route = result["type"]
            if actual_route == "data":
                output = result["table"].to_csv(index=False)
                summary = f"SQL: {result['sql']}\n{output}"
            else:
                output = result["answer"]
                summary = f"{output}\nSources: {', '.join(result['sources'])}"
            elapsed = result["elapsed_s"]
            reasons = []
            if actual_route != test["route"]:
                reasons.append(f"wrong route: expected {test['route']}, got {actual_route}")
                failures["wrong route"] += 1
            if not grade(test["expected"], output):
                reasons.append(f"answer mismatch: expected {test['expected']!r} in output")
                failures["answer mismatch"] += 1
        except Exception as err:
            actual_route = selected[-1] if selected else ""
            summary = f"{type(err).__name__}: {err}"
            elapsed = time.perf_counter() - start
            reasons = [f"execution error: {summary}"]
            failures["execution error"] += 1
            if actual_route and actual_route != test["route"]:
                reasons.append(f"wrong route: expected {test['route']}, got {actual_route}")
                failures["wrong route"] += 1

        rows.append({
            "id": test["id"], "question": test["question"], "expected_route": test["route"],
            "actual_route": actual_route, "expected": test["expected"], "actual_output": summary,
            "passed": not reasons, "failure_reason": "; ".join(reasons), "elapsed_s": round(elapsed, 3),
        })
        save(rows, args.out)
        print(f"{test['id']}: {'PASS' if not reasons else '; '.join(reasons)} ({elapsed:.1f}s)", flush=True)

    passed = sum(row["passed"] for row in rows)
    known_routes = sum(bool(row["actual_route"]) for row in rows)
    correct_routes = sum(row["actual_route"] == row["expected_route"] for row in rows)
    print(f"\nScore: {passed}/{len(rows)} | Route: {correct_routes}/{len(rows)} "
          f"({len(rows) - known_routes} unknown)")
    print("Failure modes and suggested fixes:")
    if not failures:
        print("  None observed.")
    for kind, count in failures.most_common(3):
        print(f"  {kind} ({count}): {FIXES[kind]}")
    print("Grading uses case-insensitive expected substrings; only the refusal is an exact match.")
    print(f"Saved: {ROOT / 'outputs' / args.out}")


if __name__ == "__main__":
    main()
