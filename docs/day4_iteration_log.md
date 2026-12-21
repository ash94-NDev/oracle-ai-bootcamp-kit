# Day 4 Experienced: evaluation iteration log

## Scope and evidence

The assistant combines a sales-data path with a local document-answering path. The
[15-question set](../eval/assistant_test_questions.csv) contains eight data questions, six document
questions and one refusal question. Each evaluation checks the chosen route and the expected answer,
records `elapsed_s`, and writes the current run to
[`outputs/assistant_eval.csv`](../outputs/assistant_eval.csv). Because the evaluator overwrites that file,
it contains the latest run rather than a history of all three runs.

The earlier Day 3 document benchmark is in
[`outputs/rag_eval_report.md`](../outputs/rag_eval_report.md). There is no `eval/rag_eval_report.md` in
this checkout. The RAG report and the Day 4 assistant evaluation use different question sets and metrics;
their scores are not interchangeable. The historical R4 investigation is documented in
[`day3_r4_debugging_log.md`](day3_r4_debugging_log.md).

| Iteration (1–4 historical) | Assistant score | Correct routes | Main result |
|---|---:|---:|---|
| 1: initial | 8/15 | 8/15 | All seven document/refusal questions routed to data |
| 2: routing and SQL checkpoint | 14/15 | 15/15 | R4 still refused despite relevant evidence |
| 3: document-path follow-up | 15/15 | 15/15 | R4 answered with a citation; X1 still refused |
| 4: patches removed/generalized | 15/15 | 15/15 | Generic grounded retry and normal X1-style RAG refusal |
| 5: refusal retry removed | 15/15 | 15/15 | `NOT FOUND` is final |

## Iteration 1: wrong document routing

All eight data questions passed. The seven document/refusal questions, `R1`, `R4`, `K1`, `K2`, `K3`,
`K5`, and `X1`, were routed to `data` instead of `docs`.

This caused two visible kinds of failure:

* `R1`, `R4`, and `K5` produced responses containing multiple statements or prose; `K2`, `K3`, and
  `X1` produced prose rather than SQL. The single-query guard rejected those responses.
* `K1`, which asks about Oracle Corporation's fiscal 2026 revenues, instead generated a sales-data query
  filtering `CALENDAR_YEAR = 2026`. That aggregate returned NULL, not an annual-report answer.

The result showed that a syntactically valid SQL query can still be inappropriate when the router sends a
question to the wrong source. It also exposed the need to distinguish a NULL aggregate from an answer.

## Iteration 2: routing and SQL checkpoint

At checkpoint `df9f5dc`, the recorded assistant score improved to **14/15**, with **15/15** correct routes.
The assistant added contrasting `docs` and `data` examples and deterministic routing rules, defaulting to
`docs` when the remaining ambiguous model response is unavailable or invalid.

The data path also gained one retry when generated text fails single-query SQL validation. A second invalid
response is rejected. A NULL in a single-row aggregate result is flagged as `NOT FOUND: no value` rather
than presented as a numeric answer; a zero count remains a valid result.

R4 was the remaining failure. The [RAG report](../outputs/rag_eval_report.md) records that, in its historical
hybrid/1,200 run, `SH-README#1` contained both requirements, but the model answered `NOT FOUND`. The report
does not establish why the model refused; prompt and context-format explanations remain hypotheses.

## Iteration 3: document-path follow-up (historical)

The assistant's document path was aligned with the Day 3 retrieval configuration: `hybrid` search with
1,200-character chunks and the default 200-character overlap. For an installation question asking for a
database version and tool, an initial `NOT FOUND` triggers one focused retry reminding the model that
requirements may appear on separate lines. If that retry also refuses or returns search-only output, the
original refusal is retained.

The saved Day 4 run scored **15/15**, with **15/15** correct routes:

* **R4:** Oracle Database 19c or higher and SQLcl `[SH-README#1]`.
* **X1:** `NOT FOUND` through the then-existing targeted local refusal; no web search was used.

The score is specific to this run. Answer grading uses case-insensitive expected substrings, except for the
exact `NOT FOUND` refusal; it is not a semantic or citation-quality assessment.

## Iteration 4: patches removed and behavior generalized (historical)

The R4 install-word gate and X1 literal-fictional/SH/CEO branch were removed. At that stage, the first exact
`NOT FOUND` with retrieved passages triggered one general document retry. X1 followed the normal docs path.
The later fifth iteration removes that refusal retry.

The patched baseline run was preserved in `outputs/assistant_eval_BEFORE_patches_removed.csv`. The new run
scored **15/15**, with **15/15** routes. A held-out set of 12 questions scored 11/12 automatically in both
the new and old-patched configurations; manual review was 11 full yes and 1 partial. H4 was partial because
the answer named `sh_install.sql` but omitted the other scripts and privileged roles.

The old 8/15, 14/15, and 15/15 results remain historical evidence. The 15/15 history with patches is not
presented as an independent generalization result.

### Historical follow-up ablation and held-out check

One run each: new prompt with retry 15/15, new prompt without retry 15/15, old prompt with retry 14/15; all routes 15/15. R4 passed without retry in the first two, but failed in the old-prompt run despite an accepted incomplete retry. The prompt may have helped; causation is not proven. X1 passed all variants, so its cause is not isolated. Previous dev retry attempted/accepted: 1/0; held-out: 3/0. New and old-patched held-out results were 11/12, with 12/12 routes; this shows no measured regression, not retry generalization. The small set was written by the same agent as the code changes, and substring grading is not independent semantic evaluation. Dev prompts contain exact or near-exact dev questions. See [patch history](../experienced/TARGETED_PATCHES_HISTORY.md) for per-variant results, H5 regrade and commands.

## Iteration 5: refusal retry removed

A document `NOT FOUND` is final and retains its retrieved hits, matching the course brief's instruction to refuse when unsure. The separate citation/number correction does not retry output containing `NOT FOUND` (case-insensitive). One new dev run scored 15/15 with 15/15 routes; R4 and X1 both passed. The new held-out run scored 11/12 with 12/12 routes. Answers and sources were unchanged from the previous runs, so the previous held-out manual review remains 11 full and 1 partial. The previous and current individual rows and per-question elapsed times are preserved in `outputs/assistant_eval_PREV_with_retry.csv`, `outputs/assistant_eval.csv`, `outputs/assistant_heldout_eval_PREV_with_retry.csv`, `outputs/assistant_heldout_eval.csv`, and the corresponding comparison CSVs.

## Retry vs no retry experiment (experiment only; no behavior change)

After Iteration 5 the retry was re-tested in a temporary copy outside the repo (current `rag.py` plus the earlier generalized retry, prompt SHA-256 `a5bc5f24...dc854`), one run per set. Retries attempted/accepted: dev 1/0, held-out 3/0, user set U1-U5 5/0. Every retry returned `NOT FOUND`; all answers matched the no-retry runs (dev 15/15, held-out 11/12, user 2/5), no refusal became an answer, and mean elapsed time rose 0.7 s (dev), 4.0 s (held-out) and 13.3 s (user) per set. Pre-stated rule: (a) recovers a fully correct answerable question FAIL; (b) no should-refuse answered PASS; (c) no wrong accepted answer PASS (vacuous). NOT FOUND remains final in the shipped code. Caveats: user set already seen, small agent-written substring-graded sets, one run each. Table and diagnosis: `experienced/TARGETED_PATCHES_HISTORY.md`; data: `outputs/ablation_retry_*.csv`.

## Independent user-written check (experiment only)

Five questions (U1-U5), agent-written from the source text with agent-written expected answers, were run once before any tuning: recorded 2/5 (`outputs/assistant_user_eval.csv`). Verified reading (`eval/assistant_user_verify.md`; label "agent-classified from source search; spot-check the cited passages"): U1 retrieval miss and partly wrong expected NOT FOUND; U2 defensible refusal; U3 genuine miss (revenue chunks #267/#204 outside top five; grader expects "12%", source has "12 %"); U4, U5 correct refusals. Caveats: five questions, agent-written expected answers, substring grading, one run each; no fabrication was observed, but this is not hallucination-free.

## Verification

- Theme step (historical): deck restyled to the course page's dark palette; assistant code, CSVs, slide wording, and speaker notes were left unchanged in that step.
- Deck restructure (current): the 9-slide deck became 8 slides (the two-kinds slide, the standalone Enforced-vs-Not-yet slide and the close slide were removed; the Router, SQL, RAG, patches, routing chart, retry and independent-check slides carry the story). Retry stays off; NOT FOUND is final; the independent check and retry table were added as labeled experiments.
- Deck expansion: the original 8 slides remain unchanged; 19 optional business, comment-classification, search-comparison and evaluation-story slides were appended for a later final cut. Business figures and experiment caveats are sourced in `deck/DEMO_DECK.md`; no assistant code or question CSV was changed for the deck.

From the kit directory, with `outputs/sh.duckdb` present and Ollama running with `llama3.2` and
`nomic-embed-text` available:

```powershell
Set-Location 'C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit'
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py
```

The command runs each question once and overwrites `outputs/assistant_eval.csv`; inspect its route, answer,
failure-reason and elapsed-time columns. Generated output files may need to be recreated on another machine.

## Demo talking points

1. Show a sales question, its route, generated SQL, table and response time; explain the read-only DuckDB
   connection, single-query guard and 200-row result cap.
2. Show R4 and its `[SH-README#1]` citation. Explain that historical retrieval found the evidence before an
   initial refusal; in the current saved run R4 passed without the generalized retry.
3. Ask X1 and show `NOT FOUND`; close with the progression from 8/15 to 15/15 and the limitations of
   substring-based grading.

## Code and diff specifics

### Checkpoint and working-tree state

`git show --stat df9f5dc` identifies the routing/SQL/UI checkpoint: it changed
`experienced/assistant.py`, `experienced/app.py`, and `experienced/eval_assistant.py` (249 insertions,
42 deletions). At inspection, `git diff df9f5dc..HEAD -- experienced/assistant.py` was empty. The later
document-path changes described below were in the **uncommitted working-tree diff**, not in that committed
range. They add `answer_docs(question)` and replace the direct `answer(question)` call in `ask()`.

### Router and SQL functions

The following signatures and behavior are from the current
[`experienced/assistant.py`](../experienced/assistant.py):

* `llm(prompt, fmt=None)` calls Ollama `llama3.2` with `temperature=0` and `num_ctx=4096`; `fmt` is
  passed to the model as `format`.
* `route(question)` first returns `docs` for a `DOC_TERMS` match, for an Oracle mention unless it also
  has both SH and a data term, or when no `DATA_TERMS` match exists. Otherwise, a `METRIC_TERMS` match
  returns `data`. Only the remaining cases call `llm()` with a JSON schema requiring exactly one
  `route` property whose value is `data` or `docs`. Invalid JSON, an invalid object, or a handled
  Ollama/transport error emits a warning and returns `docs`.
* `clean_sql(text)` requires a string, strips an optional full-response SQL code fence and trailing
  semicolons, then rejects remaining semicolons or a prefix other than `SELECT`/`WITH`. This is a
  text guard, not a complete SQL parser.
* `ask_data(question)` calls `llm()` with the schema and examples, then calls `clean_sql()`. Only a
  `ValueError` from that first guard check causes **one** SQL-only generation retry; a second guard
  failure is raised. SQL execution errors are not retried by this function. Execution uses a fresh
  cursor, `.limit(200).df()`, and closes the cursor in `finally`. Its return shape is `(sql, table)`.
  The shared connection is opened with `read_only=True`, `enable_external_access=False`, and
  `lock_configuration=True`.
* After execution, `ask_data()` checks that the table has exactly one row, that at least one cell is
  null, and that the SQL text matches an aggregate name from `sum`, `avg`, `min`, `max`, `count`,
  `median`, `stddev`, or `variance`, followed by `(`. If so, it replaces null cells with
  `NOT FOUND: no value`. A zero is not null and is unchanged.

### Historical checkpoint: RAG call, retry, and X1

The narrow retry and literal X1 branch described below are historical, not current behavior. See iterations 4 and 5 for their replacement and subsequent removal.

* `answer_docs(question)` calls `answer(question, mode="hybrid", chunk_size=1200)` from
  [`experienced/rag.py`](../experienced/rag.py). That function's signature is
  `answer(question, index=None, k=5, mode="hybrid", chunk_size=1200, overlap=None, rebuild_cache=False)`.
  With the supplied call, `k=5`, `index=None`, `overlap=None`, and `rebuild_cache=False` remain at
  their defaults. `DocIndex` resolves `overlap=None` to `size // 6`, hence **200** for a chunk size
  of **1,200**. Its search uses the default candidate pool of 30.
* The R4 retry predicate requires the first answer, after stripping and uppercasing, to equal
  `NOT FOUND`, **and** the question to match each case-insensitive pattern:
  `\b(?:install|installation)\b`, `\bdatabase\b`, `\bversion\b`, and `\btool\b`.
  The retry appends: `The requirements may be listed on separate lines; include each requirement
  supported by the context.` It calls `answer()` again with the same explicit mode and chunk size.
  The retry is used only when its answer is nonempty, is not exactly `NOT FOUND`, and does not start
  with `[search-only mode]` after whitespace/case normalization; otherwise the original text and hits
  are returned. This check is not a separate semantic verification of the answer.
* `ask(question, allow_web_fallback=False)` rejects `allow_web_fallback=True` with `ValueError`,
  then calls `route(question)`. For a `docs` question containing all of `fictional`, `SH`, and
  `ceo` or `chief executive officer` as case-insensitive whole-word matches, it directly returns
  `{"type": "docs", "answer": "NOT FOUND", "sources": []}` before `answer_docs()` can run. X1
  matches that branch; the evaluator passes `allow_web_fallback=False` when the parameter exists.
  Other document questions use `answer_docs()`. Successful results also receive `elapsed_s`.

### Historical clarifications and unverified details

* The iteration 3 prose says the call was aligned with hybrid/chunk-1,200 retrieval. The explicit
  arguments document that configuration, but the checkpoint's earlier `answer(question)` call already
  used those same defaults in the current `rag.py`. The substantive assistant-side change is the
  focused retry; a retrieval-configuration change is **not established** by the committed diff.
* The iteration 2 prose describes a NULL in a single-row aggregate result. The implementation uses
  a regex on the SQL and checks **any** null cell in that row; it does not prove that the null cell
  itself is an aggregate output or recognize every possible aggregate function.
* The 8/15 and 14/15 outcomes above are historical results; the current CSV was overwritten by the
  later run. Their individual saved rows cannot be independently rechecked from that CSV. The
  checkpoint message identifies a 14/15 evaluation, but it does not itself contain the full report.

## Demo Q&A: audit discrepancies and caveats

| Question | Honest Answer |
|---|---|
| Why was the `df9f5dc..HEAD` assistant diff empty at the historical audit? | `answer_docs()` and the then-existing R4 retry were in the uncommitted working tree, not the committed range. Both refusal retries were later removed. |
| Did iteration 3 change retrieval settings? | No change is established: `rag.py` already defaulted to `mode="hybrid"` and `chunk_size=1200`. The assistant explicitly passed those values; the historical change was the now-removed focused R4 retry. |
| How are NULL aggregates detected? | The code looks for an aggregate-name regex in the SQL and **any** null cell in a one-row result. It does not prove that the null cell is itself an aggregate output. |
| Where are the 8/15 and 14/15 runs? | The evaluator overwrites `outputs/assistant_eval.csv` as it runs; the earlier individual results are not present in the current CSV. |
| How strong is the grading? | It uses case-insensitive expected-substring matching, except for an exact `NOT FOUND` refusal after trimming and case normalization. It is not a semantic or citation-quality grader. |
