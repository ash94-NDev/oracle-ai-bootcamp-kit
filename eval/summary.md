# 100-question evaluation

The approved questions were run once through `assistant.ask`, the function used
by the Streamlit app. All 100 completed. The run made 23 web searches, below
the 30-search limit; seven expected Web questions took another route.
No application code was changed.

## Results

Accuracy is the number of PASS results divided by all questions in that group.
REVIEW is not counted as a pass or a failure; it remains in the denominator.
Times are median seconds, including failed attempts.

| Expected route | Difficulty | Total | Route accuracy | Answer accuracy | Answer REVIEW | Median time |
|---|---|---:|---:|---:|---:|---:|
| SQL | Easy | 12 | 9/12 (75.0%) | 6/12 (50.0%) | 0 | 3.78 s |
| SQL | Medium | 12 | 12/12 (100.0%) | 9/12 (75.0%) | 0 | 4.79 s |
| SQL | Difficult | 11 | 10/11 (90.9%) | 6/11 (54.5%) | 0 | 6.07 s |
| RAG | Easy | 12 | 12/12 (100.0%) | 10/12 (83.3%) | 0 | 30.94 s |
| RAG | Medium | 12 | 12/12 (100.0%) | 10/12 (83.3%) | 0 | 21.87 s |
| RAG | Difficult | 11 | 11/11 (100.0%) | 6/11 (54.5%) | 2 | 29.16 s |
| Web | Easy | 10 | 9/10 (90.0%) | 8/10 (80.0%) | 0 | 24.32 s |
| Web | Medium | 10 | 9/10 (90.0%) | 8/10 (80.0%) | 0 | 23.69 s |
| Web | Difficult | 10 | 5/10 (50.0%) | 4/10 (40.0%) | 0 | 25.25 s |
| **All** | **All** | **100** | **89/100 (89.0%)** | **67/100 (67.0%)** | **2** | — |

By expected route, SQL had 31/35 correct routes and 21/35 correct answers;
RAG had 35/35 correct routes, 26/35 correct answers and two reviews; Web had
23/30 correct routes and 20/30 correct answers.

## NOT FOUND

All **10/10** document-absence questions took the RAG route and returned exactly
`NOT FOUND`. None made a web search. This measures the function's returned
answer and search activity, not the UI's rendering of sources.

## Errors

Eight questions recorded errors:

| IDs | Error |
|---|---|
| SQL01, SQL03 | Conversion errors after generated SQL treated `SH` as a product ID. |
| SQL21 | SQL binder error: a selected column was not grouped or aggregated. |
| SQL25 | SQL binder error: window function used in an unsupported position. |
| SQL35 | SQL binder error: nested aggregate functions. |
| RAG20, RAG28 | Ungrounded answer or invalid citations after retry. |
| WEB01 | Could not produce a cited answer. |

Incorrect answers and misroutes without an exception are failures too; they
are recorded individually in `results.csv`.

## Main failure patterns

1. **SQL generation errors or wrong aggregation.** Ten SQL questions took the
   correct route but did not produce the requested answer. For example, SQL01
   filtered an integer product ID using `SH`; SQL20 combined two channel
   totals instead of comparing them; SQL29 reported a 432.3% share.
2. **Scope and route confusion.** Eleven questions took the wrong route.
   WEB06, WEB16 and WEB27 sent Oracle company-history questions to RAG;
   WEB23 returned unrelated sales data; SQL02, SQL05, SQL06 and SQL31 went
   to RAG rather than SQL.
3. **Incomplete or unsupported answers.** RAG02 omitted the COSTS table,
   RAG29 omitted the existing-schema warning and cited an insufficient
   passage, and WEB11 gave a count rather than the requested list. WEB26
   incorrectly said Michael Collins landed on the Moon.

## Grading and reproducibility

Answers were reviewed against the independent queries in
`reference_sql_100.sql`, the cited document passages, and captured web-result
snippets. An answer could pass with a correctly ordered ranking rather than
only the top row. RAG and Web passes require support in the cited evidence;
RAG14 was therefore marked FAIL for an unsupported cited claim.
RAG26 and RAG27 are REVIEW: the former cites a chunk without the table header,
and the latter gives the increase but not the individual totals.

The Web grading uses the full answer and citations returned by `assistant.ask`;
it does not verify the Streamlit UI's separate citation truncation. Per-question
answers, routes, timings, errors, grading notes, sources and captured web
snippets are in `results.csv`. The approved expectations were not altered
after the run.
