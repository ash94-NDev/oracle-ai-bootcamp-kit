# AI Data Analysis + Document Q&A Bootcamp: Oracle Sample Data Kit

> **4-day bootcamp kit** · Python on your laptop · pandas · DuckDB · local AI with Ollama · Streamlit
>
> Two tracks in one classroom: 🌱 **Fresher** (notebooks) and 🚀 **Experienced** (scripts + app).
> SQL and document Q&A run locally after setup. Optional general-knowledge web search requires SerpApi.

Learners analyse four years of sales from Oracle's official **Sales History (SH)** sample database, then build an
assistant that answers questions from the **data** *and* from **Oracle documents**, always showing its evidence.

The full day-by-day plan (schedule, concepts, rubric) is in [`Oracle_AI_Data_Docs_Bootcamp.html`](Oracle_AI_Data_Docs_Bootcamp.html).
Download it and open it in any browser: it works offline, has a Fresher / Experienced switch and prints as a PDF.

---

## Where are the data and the documents?

| What | Where | Details |
|---|---|---|
| **Sales data** (9 tables) | [`data/oracle_sh/`](data/oracle_sh) | Oracle Database Sample Schemas, Sales History (SH), MIT licence. 918,843 sales from 2019 to 2022, 55,500 customers, 72 sports products, 35 countries. A fictional company. |
| **Document 1** | [`docs/sh_README.md`](docs/sh_README.md) | Oracle's own description of the SH schema: tables, columns and relationships (MIT licence). |
| **Document 2** | [`docs/oracle_10k_fy2026.htm`](docs/oracle_10k_fy2026.htm) | Oracle Corporation's Form 10-K annual report for fiscal 2026 (public SEC filing, 22 Jun 2026). |
| **Text data** | `COMMENTS` column in `supplementary_demographics.csv` | 4,295 customer comments (44 unique texts). |
| **Test questions** | [`eval/`](eval) | Golden document questions, 15 assistant test questions and 12 hand-labelled comments. |

All files are included. If any go missing, `python get_oracle_sh_data.py --10k` downloads them again from Oracle's GitHub
and SEC EDGAR.

## What's inside

```
Oracle_AI_Bootcamp_Kit/
├── README.md                      ← you are here
├── Oracle_AI_Data_Docs_Bootcamp.html  ← the 4-day bootcamp plan (open in a browser)
├── NOTICE.md                      ← licences and sources
├── get_oracle_sh_data.py          ← re-download the data/documents (already included)
├── check_setup.py                 ← Day 0: checks Python packages, data, documents and Ollama
├── requirements-fresher.txt / requirements-experienced.txt
├── data/oracle_sh/                ← 9 CSV files · READ-ONLY
├── docs/                          ← the two Oracle documents
├── eval/                          ← golden, assistant, and held-out questions + hand labels used for grading
├── course/                        ← brief, data dictionary, report templates, rubric
├── fresher/                       ← 🌱 STARTER notebooks 01-04 (with TODO cells)
├── experienced/                   ← 🚀 scripts, including the experienced deck/history notes
├── solutions/                     ← 🔑 instructor solutions
│   ├── SOLUTION_GUIDE.md          ← the solution idea, day by day, for both tracks
│   ├── ANSWER_KEY.md              ← every number and expected answer
│   ├── fresher/                   ← completed notebooks 01-04
│   ├── experienced/               ← complete pipeline + Streamlit app + evaluations
│   └── reports/                   ← finished data-quality, insights and RAG evaluation reports + dashboard
└── outputs/                       ← generated files (mostly ignored by Git)
```

> **Teaching tip:** give learners the kit **without** the `solutions/` folder, and share it after Day 4.

## Experienced Day 3 architecture

```text
SH README (UTF-8) + FY2026 10-K (HTML/XBRL cleanup)
        -> overlapping chunks
        -> BM25 + nomic-embed-text embeddings -> RRF hybrid retrieval
        -> llama3.2 grounded SYSTEM prompt (temperature=0)
        -> cited answer or NOT FOUND
        -> golden-question evaluation across methods and chunk sizes

Customer comments -> deduplicate -> llama3.2 JSON sentiment + theme
        -> join labels to rows -> affinity-card comparison + hand-label evaluation
```

Dense vectors are cached in `outputs/`; BM25 is rebuilt in memory. The saved
RAG evaluation and comment-labelled CSVs are tracked as run artifacts.

## Experienced Day 4: one assistant

The Day 4 assistant combines the sales database and the document Q&A pipeline behind one question box. The
implementation is in [`experienced/assistant.py`](experienced/assistant.py), with the Streamlit interface in
[`experienced/app.py`](experienced/app.py). General-knowledge questions can use SerpApi web search.

### Architecture

```mermaid
flowchart LR
    Q["User question"] --> R["route()<br/>Keyword rules and Ollama JSON;<br/>clarify uncertain scope"]
    R -->|data| SQL["Question to SQL<br/>SELECT or WITH only;<br/>one retry after a guard rejection"]
    SQL --> DB[("outputs/sh.duckdb<br/>read-only; external access disabled;<br/>configuration locked")]
    DB --> VIEW["sales_enriched view"]
    VIEW --> DATA["Fresh cursor; 200-row cap;<br/>NULL aggregate check;<br/>SQL and table"]
    R -->|docs| RAG["experienced/rag.py<br/>hybrid retrieval;<br/>1,200-character chunks, 200 overlap"]
    RAG --> DOCS["Grounded answer with citations<br/>or final NOT FOUND refusal"]
    R -->|web| WEB["SerpApi DuckDuckGo results<br/>Ollama answer with source links"]
    R -->|uncertain| CLARIFY["Ask for clarification"]
    DATA --> UI["experienced/app.py<br/>Streamlit: path, result, sources/SQL,<br/>elapsed_s and errors"]
    DOCS --> UI
    WEB --> UI
    CLARIFY --> UI
```

* **Routing:** `route()` applies document and sales-metric rules first, then uses Ollama for other questions.
  It asks for clarification if scope is uncertain or the router is unavailable. Oracle filing questions go
  to documents; "Who owns Oracle?" goes to web search unless the question specifies the filing.
* **Sales path:** the prompt describes the actual `sales_enriched` columns and includes four question-to-SQL
  examples. The DuckDB connection uses `read_only=True`, `enable_external_access=False`, and
  `lock_configuration=True`. The SQL guard accepts a single `SELECT` or `WITH` statement, rejects internal
  semicolons and retries once if the model's response fails that guard. Execution uses a fresh cursor and caps
  the result at 200 rows. A NULL in a single-row aggregate result is shown as `NOT FOUND: no value`; a valid
  zero count remains zero.
* **Document path:** [`experienced/rag.py`](experienced/rag.py) searches the SH README and FY2026 10-K with
  hybrid retrieval, using 1,200-character chunks with 200 characters of overlap. Answers cite retrieved
  passage IDs or say `NOT FOUND`; that refusal is final and retains the retrieved IDs. The separate RAG
  correction attempt is limited to invalid citations or unsupported numbers and never runs on an output
  containing `NOT FOUND` (case-insensitive).
  Unsupported questions follow normal RAG grounding rather than a literal CEO check; refusal is model-dependent.
* **Interface:** Streamlit shows Ollama connectivity and example questions in the sidebar, the chosen path
  and `elapsed_s`, and either SQL plus a table or an answer plus source IDs. Errors are displayed rather than
  presented as answers.
* **Web:** SerpApi receives only the question as search content, plus the required engine and API key.
  Ollama answers from the returned snippets and the interface labels web answers and links their sources.
  A document `NOT FOUND` never triggers web search. Missing keys, timeouts, rate limits and empty
  results are reported rather than guessed. Missing or invalid citations produce
  `Could not produce a cited answer` alongside the result links, not the unverified answer. Routing
  and model grounding remain model-dependent.

### Configure web search

Add your SerpApi key to `SERPAPI_API_KEY` in the local `.env` file at the kit root (or set the
environment variable). The `.env` file is Git-ignored. SerpApi authenticates with an `api_key`
query parameter; keep request URLs and diagnostic logs private. Without a key, web questions report
that search is not configured; SQL and document questions still work locally.

### Run locally from the repository root

In PowerShell, start with the repository root shown below. Ensure that the experienced requirements are
installed for `D:\Anaconda\python.exe`, Ollama is running with `llama3.2` and `nomic-embed-text` available,
and `outputs\sh.duckdb` exists. If the database is missing, the Day 1 loader command below creates it; the
loader rebuilds tables and views, so do not run it over a database you need to preserve.

```powershell
Set-Location 'C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management'
Set-Location .\Oracle_AI_Bootcamp_Kit

# Only if outputs\sh.duckdb is missing:
& 'D:\Anaconda\python.exe' -B experienced\01_load_and_checks.py

# Run all 15 questions once and write outputs\assistant_eval.csv:
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py

# Run the held-out questions once and write outputs\assistant_heldout_eval.csv:
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_heldout_questions.csv --out assistant_heldout_eval.csv

# Start the Streamlit UI:
& 'D:\Anaconda\python.exe' -B -m streamlit run experienced\app.py
```

The evaluation overwrites `outputs\assistant_eval.csv` as it progresses. Generated files under `outputs/`
are mostly Git-ignored and may need to be recreated on another machine.

### Evaluation summary

The saved local run in [`outputs/assistant_eval.csv`](outputs/assistant_eval.csv) used the 15 rows in
[`eval/assistant_test_questions.csv`](eval/assistant_test_questions.csv): eight data questions, six document
questions, and one question requiring refusal.

| Measure | Saved result |
|---|---|
| Overall score | **15/15** |
| Route accuracy | **15/15** |
| Response time | `elapsed_s` logged per question |
| R4: SH installation requirements | Oracle Database **19c or higher** and **SQLcl** `[SH-README#1]` |
| X1: unsupported fictional-company/CEO question | **`NOT FOUND`** through normal grounded RAG |
| Held-out automatic / routes | **11/12** / **12/12**; manual review: 11 full yes + 1 partial |

The CSV records the expected and actual routes, expected answer, output summary, pass/fail, failure reason,
and elapsed time. The evaluator checks expected answer substrings case-insensitively and checks the refusal
as an exact `NOT FOUND`; it is not a semantic or citation-quality grader. These results describe this run,
not a guarantee that every model response or future question will be correct. The dev prompts contain exact or near-exact examples from the dev set.

Historical one-run ablations: new prompt with retry 15/15, without retry 15/15, old prompt with retry 14/15; all routes 15/15. R4 passed without retry in the first two but failed after an accepted incomplete retry with the old prompt. This suggests a prompt contribution, not proven causation; X1 passed all variants, so its cause is not isolated. In the previous dev run one retry was attempted and none accepted; the previous held-out run attempted three and accepted none. The 12-case held-out set was written by the same agent that changed the code and graded by substrings; it is not independent evaluation. Details and commands: [patch history](experienced/TARGETED_PATCHES_HISTORY.md).

### Iterations (1–4 historical)

1. **Initial run: 8/15 correct, 8/15 routes.** All eight data questions passed. All seven document/refusal
   questions (`R1`, `R4`, `K1`, `K2`, `K3`, `K5`, and `X1`) were routed to `data`. Several generated
   responses were prose or multiple statements and were rejected by the SQL guard. `K1` instead ran a sales
   aggregate for 2026 and returned NULL, which was not an answer to the Oracle annual-report question.
2. **Routing and SQL checkpoint: 14/15 correct, 15/15 routes (`df9f5dc`).** Added explicit `docs` and
   `data` routing examples and deterministic rules, with `docs` as the ambiguous/unavailable-model default.
   Added one retry after a single-query guard rejection, visible handling of NULL aggregate results, and a
   local `NOT FOUND` refusal for X1. Only R4 remained: the document answer abstained despite retrieved evidence.
3. **Document-path follow-up: 15/15 correct, 15/15 routes.** Aligned the assistant's document call with the
   Day 3 hybrid, chunk-1,200 retrieval setup and added the focused retry for an initial installation-requirements
   refusal. R4 returned Oracle Database 19c or higher and SQLcl with `[SH-README#1]`; X1 remained `NOT FOUND`.
4. **Patches removed/generalized: 15/15 correct, 15/15 routes.** The R4 install-word gate and X1 literal
   refusal were replaced by generic `NOT FOUND` document retry and normal RAG grounding. This run again scored
   15/15. A fixed held-out set of 12 questions scored 11/12 automatically in both the new and old-patched
   configurations; manual review was 11 full yes and 1 partial. Follow-up ablation found that R4 passed with the new prompt even without retry; X1's cause was not isolated. This is a new iteration, not a replacement
   of the historical 8/15 -> 14/15 -> 15/15 results.
5. **Refusal retry removed: 15/15 correct, 15/15 routes.** A document `NOT FOUND` is final, consistent with the course brief. The separate citation/number correction cannot retry an output containing `NOT FOUND`. Held-out scored 11/12 with 12/12 routes; manual review remained 11 full and 1 partial because no answers changed.

### Retry vs no retry experiment (experiment only; behavior unchanged)

The shipped assistant still treats **NOT FOUND as final**. In a temporary copy outside the repo, the earlier generalized retry (one retry after an exact first-answer `NOT FOUND`) was run once on each set. Result: 9 retries attempted (dev 1, held-out 3, user 5), 0 accepted, every answer identical to the no-retry run, no refusal became an answer, and mean elapsed time rose 0.7 s (dev), 4.0 s (held-out) and 13.3 s (user) per set.

| Question set | Retries tried / accepted | Answers changed | Made-up answers observed | Mean seconds: without → with |
|---|---:|---:|---:|---:|
| Dev (15) | 1 / 0 | 0 | 0 | 17.3 → 18.0 |
| Held-out (12) | 3 / 0 | 0 | 0 | 22.4 → 26.4 |
| User (5) | 5 / 0 | 0 | 0 | 38.8 → 52.2 |

**Details** (no-retry / retry):

| Set | Variant | Answerable correct | Still refused | Should-refuse correctly refused | Fabricated | Retries att. / acc. | Mean / max s |
|---|---|---|---|---|---|---|---|
| Dev 15 | no retry / retry | 14/14 / 14/14 | 0 / 0 | 1/1 / 1/1 | 0 / 0 | 0/0 / 1/0 | 17.27/38.88 / 17.96/45.07 |
| Held-out 12 | no retry / retry | 8/9 / 8/9 | 0 / 0 | 3/3 / 3/3 | 0 / 0 | 0/0 / 3/0 | 22.41/35.21 / 26.38/56.03 |
| User U1-U5 | no retry / retry | 0/3 / 0/3 | 3 / 3 | 2/2 / 2/2 | 0 / 0 | 0/0 / 5/0 | 38.84/72.42 / 52.17/71.09 |

Caveats: the user set was already seen, sets are small, expected answers are agent-written and substring-graded, one run each. Details and method: [patch history](experienced/TARGETED_PATCHES_HISTORY.md); data in `outputs/ablation_retry_*.csv`.

### Independent user-written check (experiment only; no behavior change)

Five questions (U1-U5) were written by the agent from the source text, with expected answers also written by the agent, and run once before any tuning. Recorded result: 2/5 (`outputs/assistant_user_eval.csv`). Verified review (`eval/assistant_user_verify.md`; companion note `eval/assistant_user_questions_REVIEW.md`, label "agent-classified from source search; spot-check the cited passages"):

- U1: retrieval miss; the recorded expected NOT FOUND was partly wrong (historical capex and a qualitative trend statement in chunks #240/#241, not retrieved).
- U2: defensible refusal; README has no limitations section, so the expected answer is too strict.
- U3: genuine miss; RPO evidence (#241, #292, #291) was retrieved, but the revenue figure (#267/#204) was outside the top five, and the grader needs the literal "12%" while the source has "12 %".
- U4 and U5: correct refusals.

Caveats: five questions, agent-written expected answers, substring grading, one run each, and the set was seen before the retry experiment. No fabricated answers were observed in these runs; this is not a claim of zero hallucinations. The measured weaknesses are multi-passage retrieval recall and all-or-nothing refusal, listed as next steps, not fixes.

### Failure modes and fixes

1. **Router bias toward `data`:** schema and Oracle Corporation questions were mistaken for sales questions.
   Document-first keywords, sales-metric rules, contrasting JSON examples and a `docs` default keep those
   paths distinct.
2. **Prose or multiple statements instead of SQL:** the model sometimes returned an explanation or echoed several
   examples. The guard rejects those responses and requests exactly one SQL-only `SELECT`/`WITH` statement once
   more; a second invalid response is surfaced as an error.
3. **Missing values and false RAG abstention:** a NULL aggregate is now displayed as an unanswered value rather
   than a result. Separately, R4's source contained both installation requirements, but the model refused; the
   earlier new-prompt runs answered R4 without that retry. Unsupported questions now reach normal
   RAG grounding; `NOT FOUND` is final.

## Quick start

```bash
# 1. Install (Python 3.11+)
pip install -r requirements-fresher.txt          # 🌱 fresher
pip install -r requirements-experienced.txt      # 🚀 experienced
# office network with SSL inspection?  pip install --use-feature=truststore -r requirements-....txt

# 2. Local AI model (free, offline): install Ollama from https://ollama.com/download, then
ollama pull llama3.2            # 2.0 GB chat model
ollama pull nomic-embed-text    # 274 MB embedding model (experienced)

# 3. Check everything
python check_setup.py
```

**🌱 Fresher:** open `fresher/01_load.ipynb` in VS Code or Jupyter and work through notebooks 01 → 04.

**🚀 Experienced:** run the scripts from the kit folder, in order:

```bash
python experienced/01_load_and_checks.py     # builds outputs/sh.duckdb
python experienced/02_sql_analysis.py
python experienced/rag.py
python experienced/classify_comments.py
python experienced/eval_rag.py
python experienced/assistant.py
streamlit run experienced/app.py
```

The notebooks and scripts find the `data/` folder on their own, so they work from any subfolder.

## The 4 days

| Day | Theme | 🌱 Fresher | 🚀 Experienced | Checkpoint |
|---|---|---|---|---|
| 1 | Meet the data | pandas: load, inspect, merge, missing values | DuckDB: load, fix types, 31 automated checks, views | 918,843 rows · $98,205,831.21 |
| 2 | Analyse & tell the story | groupby, pivot, 4 charts, 5 insights | Window functions, margin, promotions, RFM customer segments, dashboard | 2022 = $28.14 M (+18.4%) |
| 3 | Ask your documents | TF-IDF search + local AI answers with [S1] citations | BM25 + embeddings hybrid search on the 10-K, evaluation, AI labels for comments | Golden questions answered with sources |
| 4 | One assistant + demo | `ask()` with keyword routing | AI router + locked-down question-to-SQL + RAG in Streamlit | Live demo |

## Control totals

| Check | Expected |
|---|---|
| Sales rows | **918,843** |
| Total `AMOUNT_SOLD` 2019-2022 | **$98,205,831.21** |
| Customers / customers who bought something | 55,500 / **7,059** |
| Sales rows without a cost row | **2,804** ($366,554.96) |
| Profit on the 916,039 rows with a cost | **$20.12 M** (20.6% margin) |

More numbers and expected answers: [`solutions/ANSWER_KEY.md`](solutions/ANSWER_KEY.md).

## No Ollama?

* Notebooks and `rag.py` switch to **search-only mode**: they show the best passages instead of a written answer.
* `classify_comments.py` raises an error explaining that Ollama or the model is unavailable; it does not use keyword fallback.
* Question-to-SQL and `eval_assistant.py` also need the model.

## Publishing to GitHub

This folder is a ready Git repository. `sales.csv` is 74 MB: GitHub accepts it, with a warning for files over 50 MB.

```bash
git commit -m "Initial bootcamp kit"
gh repo create oracle-ai-bootcamp-kit --private --source . --push
```

## Licences

Oracle sample schema data and README: © 2023 Oracle, MIT licence. The Form 10-K is a public SEC filing.
The SH company is fictional: its figures are **not** Oracle Corporation's results. Details in [`NOTICE.md`](NOTICE.md).
