"""Day 3 (experienced): evaluate document retrieval and answers.

    python experienced/eval_rag.py

Evaluates all golden questions for each retrieval mode and chunk size. Writes
outputs/rag_eval.csv and outputs/rag_eval_report.md.
"""
import re
import time
import warnings

import pandas as pd

from classify_comments import SENTIMENTS, THEMES, column_name, evaluate
from rag import ROOT, DocIndex, answer

OUT = ROOT / "outputs"
GOLDEN = ROOT / "eval" / "golden_doc_questions.csv"
MODES = ("bm25", "embeddings", "hybrid")
CHUNK_SIZES = (600, 1200, 2000)
CITATION = re.compile(r"\[([A-Za-z0-9_-]+#\d+)\]")


def matches_expected(text, expected):
    """Apply the golden set's text-matching heuristic, not semantic grading."""
    if expected == "NOT_FOUND":
        return text.strip() == "NOT FOUND"
    for part in expected.split("|"):
        part = part.strip()
        if not part:
            raise ValueError(f"Empty expected-answer component: {expected!r}")
        if re.fullmatch(r"\d[\d,]*", part):
            pattern = r"(?<!\d)" + re.escape(part).replace(",", ",?") + r"(?!\d)"
            if not re.search(pattern, text):
                return False
        elif part.casefold() not in text.casefold():
            return False
    return True


def evidence_hit(hits, source, evidence):
    return any(
        hit["id"].rsplit("#", 1)[0] == source
        and evidence.casefold() in hit["text"].casefold()
        for hit in hits
    )


class RetrievedIndex:
    """Reuse the exact retrieval result for answer generation."""

    def __init__(self, index, question, mode, hits):
        self.index = index
        self.question = question
        self.mode = mode
        self.hits = hits

    def search(self, question, k=5, mode="hybrid", pool=30):
        if question == self.question and mode == self.mode and pool == 30 and k <= len(self.hits):
            return self.hits[:k]
        return self.index.search(question, k=k, mode=mode, pool=pool)


def evaluate_question(index, question, mode, chunk_size):
    answerable = question["expected"] != "NOT_FOUND"
    started = time.perf_counter()
    result = {
        "chunk_size": chunk_size,
        "mode": mode,
        "id": question["id"],
        "question": question["question"],
        "source": question["source"],
        "evidence": question["evidence"],
        "expected": question["expected"],
        "retrieved_ids": "",
        "evidence_hit": None,
        "answer": "",
        "answer_correct": None,
        "citation_valid": None,
        "not_found_correct": None,
        "status": "ok",
        "warnings": "",
        "error": "",
        "seconds": 0.0,
    }

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        hits = index.search(question["question"], k=5, mode=mode)
        result["retrieved_ids"] = "|".join(hit["id"] for hit in hits)
        retrieval_fallback = any("using BM25 retrieval" in str(item.message) for item in caught)
        if retrieval_fallback and mode != "bm25":
            result["status"] = "retrieval_unavailable"
        else:
            if answerable:
                result["evidence_hit"] = evidence_hit(hits, question["source"], question["evidence"])
            fixed_index = RetrievedIndex(index, question["question"], mode, hits)
            try:
                text, answer_hits = answer(question["question"], index=fixed_index, mode=mode)
            except ValueError as exc:
                if str(exc) != "Ollama returned an ungrounded answer or invalid citations after retry":
                    raise
                result["status"] = "answer_error"
                result["error"] = str(exc)
                result["answer_correct"] = False
                if answerable:
                    result["citation_valid"] = False
                else:
                    result["not_found_correct"] = False
            else:
                result["answer"] = text
                chat_fallback = text.startswith("[Search-only mode]") or any(
                    "Ollama chat unavailable" in str(item.message) for item in caught
                )
                if chat_fallback:
                    result["status"] = "answer_unavailable"
                else:
                    result["answer_correct"] = matches_expected(text, question["expected"])
                    if answerable:
                        valid_ids = {hit["id"] for hit in answer_hits}
                        result["citation_valid"] = any(
                            source in valid_ids for source in CITATION.findall(text)
                        )
                    else:
                        result["not_found_correct"] = text.strip() == "NOT FOUND"
        result["warnings"] = " | ".join(str(item.message) for item in caught)
    result["seconds"] = round(time.perf_counter() - started, 2)
    return result


def score(values):
    measured = [bool(value) for value in values if value is not None and not pd.isna(value)]
    if not measured:
        return "N/A"
    return f"{sum(measured)}/{len(measured)} ({100 * sum(measured) / len(measured):.1f}%)"


def rate(values):
    measured = [bool(value) for value in values if value is not None and not pd.isna(value)]
    return sum(measured) / len(measured) if measured else -1.0


def markdown_cell(value):
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def comment_report():
    labelled_path = OUT / "comments_labelled.csv"
    hand_path = ROOT / "eval" / "comment_hand_labels.csv"
    if not labelled_path.exists() or not hand_path.exists():
        report_path = OUT / "rag_eval_report.md"
        warnings.warn("Comment-label input missing; retaining previous results if available.")
        if report_path.exists():
            previous = report_path.read_text(encoding="utf-8")
            start = previous.find("## 3. Comment labels\n")
            end = previous.find("\n## 4. Conclusions", start)
            if start < 0 or end < 0:
                raise ValueError(f"Cannot preserve comment-label section in {report_path}")
            section = previous[start:end].strip().splitlines()
            notice = "> Previous snapshot retained: comment-label inputs are missing; scores may be stale."
            if notice not in section:
                section += ["", notice]
            return section
        return [
            "## 3. Comment labels",
            "",
            "Comment-label inputs are unavailable; run the separate comment classification first.",
        ]

    labelled = pd.read_csv(labelled_path, dtype=str, keep_default_na=False)
    hand = pd.read_csv(hand_path, dtype=str, keep_default_na=False)
    if hand.empty:
        raise ValueError("The hand-label evaluation set is empty")
    labelled_comments = column_name(labelled, "COMMENTS")
    labelled_sentiment = column_name(labelled, "sentiment")
    labelled_theme = column_name(labelled, "theme")
    hand_comments = column_name(hand, "COMMENTS")
    hand_sentiment = column_name(hand, "sentiment")
    hand_theme = column_name(hand, "theme")

    pairs = {}
    for comment, sentiment, theme in labelled[
        [labelled_comments, labelled_sentiment, labelled_theme]
    ].itertuples(index=False, name=None):
        comment, sentiment, theme = comment.strip(), sentiment.strip().casefold(), theme.strip().casefold()
        if not comment:
            if sentiment or theme:
                raise ValueError("A blank comment has a prediction")
            continue
        if (sentiment or theme) and (sentiment not in SENTIMENTS or theme not in THEMES):
            raise ValueError(f"Invalid prediction for comment: {comment!r}")
        pair = (sentiment, theme)
        if comment in pairs and pairs[comment] != pair:
            raise ValueError(f"Conflicting predictions for comment: {comment!r}")
        pairs[comment] = pair

    for comment, sentiment, theme in hand[
        [hand_comments, hand_sentiment, hand_theme]
    ].itertuples(index=False, name=None):
        if not comment.strip() or sentiment.strip().casefold() not in SENTIMENTS or theme.strip().casefold() not in THEMES:
            raise ValueError(f"Invalid hand label for comment: {comment!r}")
    predictions = {
        comment: {"sentiment": sentiment, "theme": theme}
        for comment, (sentiment, theme) in pairs.items() if sentiment
    }
    results = evaluate(hand, hand_comments, hand_sentiment, hand_theme, predictions)
    missing = int(results["predicted_sentiment"].isna().sum())
    lines = [
        "## 3. Comment labels",
        "",
        "Saved predictions in [comments_labelled.csv](comments_labelled.csv) compared with "
        "[hand labels](../eval/comment_hand_labels.csv):",
        "",
        f"- Sentiment accuracy: {score(results['sentiment_match'])}",
        f"- Theme accuracy: {score(results['theme_match'])}",
        f"- Exact pair agreement: {score(results['pair_match'])}",
        f"- Missing predictions: {missing}/{len(results)} (counted as mismatches).",
        "",
        "Prompt selection used these same hand labels; the scores are not independent validation.",
    ]
    mismatches = results[~results["pair_match"]]
    if not mismatches.empty:
        lines += ["", "Examples of disagreements:"]
        for row in mismatches.head(2).itertuples(index=False):
            comment = markdown_cell(row.comment)
            predicted_sentiment = row.predicted_sentiment or "unlabelled"
            predicted_theme = row.predicted_theme or "unlabelled"
            lines.append(
                f"- {comment}: expected {row.expected_sentiment} / {row.expected_theme}; "
                f"predicted {predicted_sentiment} / {predicted_theme}."
            )
    return lines


def write_report(results):
    groups = {
        (mode, size): results[(results["mode"] == mode) & (results["chunk_size"] == size)]
        for mode in MODES for size in CHUNK_SIZES
    }
    lines = [
        "# Document Q&A evaluation report",
        "",
        "Golden set: 10 answerable questions and one unanswerable question.",
        "Retrieval and citation denominators exclude unanswerable questions; answer accuracy "
        "includes them. N/A means the requested retrieval or answer was unavailable.",
        "Correctness uses the golden set's case-insensitive text/value matching, not semantic grading. "
        "Valid citations refer to retrieved chunk IDs; they are not a semantic grounding check.",
        "",
        "## 1. Retrieval: is the right passage in the top 5? (hit@5)",
        "",
        "| Search method | chunk 600 | chunk 1,200 | chunk 2,000 |",
        "|---|---|---|---|",
    ]
    for mode in MODES:
        cells = [score(groups[(mode, size)]["evidence_hit"]) for size in CHUNK_SIZES]
        lines.append(f"| {mode} | {' | '.join(cells)} |")

    lines += [
        "",
        "### Comparison across configurations",
        "",
        "| Mode | Chunk size | Retrieval hit@5 | Answer accuracy | Citation rate | Refusal rate |",
        "|---|---:|---|---|---|---|",
    ]
    for mode in MODES:
        for size in CHUNK_SIZES:
            group = groups[(mode, size)]
            lines.append(
                f"| {mode} | {size} | {score(group['evidence_hit'])} | "
                f"{score(group['answer_correct'])} | {score(group['citation_valid'])} | "
                f"{score(group['not_found_correct'])} |"
            )
    misses = results[results["evidence_hit"] == False]  # noqa: E712
    lines += ["", "### Retrieval misses", ""]
    if misses.empty:
        lines.append("None among measured answerable questions.")
    else:
        for row in misses.itertuples():
            lines.append(
                f"- {row.mode}, {row.chunk_size}, {row.id}: expected evidence not found "
                f"in the top five from {row.source}."
            )

    complete = [
        item for item in groups.items()
        if item[1]["answer_correct"].notna().all()
        and item[1].loc[item[1]["expected"] != "NOT_FOUND", "evidence_hit"].notna().all()
        and item[1].loc[item[1]["expected"] != "NOT_FOUND", "citation_valid"].notna().all()
    ]
    ranked = sorted(
        complete,
        key=lambda item: (
            rate(item[1]["answer_correct"]),
            rate(item[1]["evidence_hit"]),
            rate(item[1]["citation_valid"]),
        ),
        reverse=True,
    )
    lines += ["", "## 2. Answers (best setup)", ""]
    if not ranked:
        lines.append("No complete configuration could be evaluated.")
    else:
        best_key, best = ranked[0]
        lines += [
            f"Best measured setup: **{best_key[0]}, chunk {best_key[1]}**, selected by "
            "answer accuracy, then retrieval hit@5 and citation rate. Ties follow the listed order.",
            "",
            "| ID | Retrieved? | Correct? | Cited? | Seconds | Notes |",
            "|---|---|---|---|---:|---|",
        ]
        for row in best.itertuples():
            retrieved = "N/A" if pd.isna(row.evidence_hit) else ("Yes" if row.evidence_hit else "No")
            correct = "N/A" if pd.isna(row.answer_correct) else ("Yes" if row.answer_correct else "No")
            cited = "N/A" if pd.isna(row.citation_valid) else ("Yes" if row.citation_valid else "No")
            notes = row.error or row.warnings or ("Expected refusal" if row.expected == "NOT_FOUND" else "")
            if (row.id == "R4" and row.answer == "NOT FOUND"
                    and not pd.isna(row.evidence_hit) and bool(row.evidence_hit)):
                r4_note = "NOT FOUND despite an evidence hit; see R4 investigation below"
                notes = f"{notes}; {r4_note}" if notes else r4_note
            lines.append(
                f"| {row.id} | {retrieved} | {correct} | {cited} | {row.seconds:.2f} | "
                f"{markdown_cell(notes)} |"
            )
    lines += [
        "",
        "### R4: historical investigation",
        "",
        "In the recorded hybrid/1200 run, `SH-README#1` contained both required facts "
        "(`evidence_hit=True`), but the answer was `NOT FOUND`. The strict system prompt, "
        "temperature and context formatting are hypotheses, not established causes; no "
        "controlled prompt/temperature/context ablation has isolated the cause. "
        "See the [R4 debugging log](../docs/day3_r4_debugging_log.md).",
        "",
    ]
    lines += comment_report()
    lines += [
        "",
        "## 4. Conclusions",
        "",
        "These results use the same golden questions for comparison and selection; they are "
        "not an independent estimate of generalization.",
        "Retrieval misses indicate missing evidence in the top five; inspect chunk boundaries "
        "and ranking. Answer errors indicate model output rejected by the RAG citation/number "
        "checks; inspect the detailed CSV and improve prompting or grounding.",
        "Text-match correctness and citation presence do not prove semantic correctness or support.",
    ]
    problem_rows = results[results["status"] != "ok"]
    if not problem_rows.empty:
        lines += ["", "### Unavailable or failed runs", ""]
        for row in problem_rows.itertuples():
            detail = row.error or row.warnings or row.status
            lines.append(f"- {row.mode}, {row.chunk_size}, {row.id}: {markdown_cell(detail)}")
    warning_rows = results[results["warnings"] != ""]
    if not warning_rows.empty:
        lines += ["", "### Warnings", ""]
        for row in warning_rows.itertuples():
            lines.append(f"- {row.mode}, {row.chunk_size}, {row.id}: {markdown_cell(row.warnings)}")
    (OUT / "rag_eval_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return lines


def main():
    golden = pd.read_csv(GOLDEN, keep_default_na=False, dtype=str)
    required = {"id", "question", "source", "evidence", "expected"}
    if not required.issubset(golden.columns):
        raise ValueError(f"Golden set is missing columns: {sorted(required - set(golden.columns))}")
    if golden.empty:
        raise ValueError("Golden question set is empty")
    if golden["id"].duplicated().any():
        raise ValueError("Golden question IDs must be unique")
    for row in golden.to_dict("records"):
        if not row["question"] or not row["expected"]:
            raise ValueError(f"Question and expected answer must be nonempty: {row['id']}")
        if row["expected"] != "NOT_FOUND" and (not row["source"] or not row["evidence"]):
            raise ValueError(f"Answerable question needs a source and evidence: {row['id']}")

    rows = []
    for size in CHUNK_SIZES:
        index = DocIndex(size)
        for mode in MODES:
            print(f"Evaluating {mode}, chunk size {size}...", flush=True)
            for question in golden.to_dict("records"):
                result = evaluate_question(index, question, mode, size)
                rows.append(result)
                print(f"  {result['id']}: {result['status']} ({result['seconds']:.2f}s)", flush=True)
    results = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    results.to_csv(OUT / "rag_eval.csv", index=False)
    write_report(results)
    print("\nMode | Chunk size | Retrieval hit@5 | Answer accuracy | Citation rate")
    for mode in MODES:
        for size in CHUNK_SIZES:
            group = results[(results["mode"] == mode) & (results["chunk_size"] == size)]
            print(f"{mode} | {size} | {score(group['evidence_hit'])} | "
                  f"{score(group['answer_correct'])} | {score(group['citation_valid'])}")
    print(f"\nSaved {OUT / 'rag_eval.csv'} and {OUT / 'rag_eval_report.md'}")


if __name__ == "__main__":
    main()
