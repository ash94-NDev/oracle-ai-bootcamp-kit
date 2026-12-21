# Experienced-Track Technical Handbook

This handbook explains the **experienced** track in `Oracle_AI_Bootcamp_Kit` from first principles. It is based on the files on the `day4-experienced` local branch and on that branch's earlier history.

An acronym or technical term is explained the first time it appears.

## 1. Executive Overview

### What this project does

The experienced track is a practical Python project that answers questions from two separate sources:

1. **Sales data:** the fictional Oracle Sales History (SH) database, represented by 918,843 sales rows from 2019–2022.
2. **Local documents:** the SH README and Oracle Corporation's public fiscal-2026 Form 10-K.

The system uses a router to decide whether a question belongs to the sales-data path or the document path:

- A **data** question produces DuckDB SQL, runs it against a read-only database, and returns a table.
- A **docs** question retrieves relevant text passages, asks a local Ollama model for a grounded answer, and reports source passage IDs.

The Streamlit user interface in `experienced/app.py` provides a question box and shows the route, answer or table, source IDs or SQL, response time, and errors.

### Who it is for

This project is for learners and engineers who already know some Python and want to understand:

- Loading and checking structured CSV data.
- SQL aggregation and window functions.
- Retrieval-Augmented Generation (RAG), the pattern of retrieving local passages before asking a language model to generate an answer.
- Input and output guardrails.
- Evaluation, report generation, and gradual debugging.

### What `experienced/` contains

The current directory contains scripts for data loading, SQL analysis, document indexing and retrieval, comment classification, two evaluation harnesses, and the Streamlit application. It also contains the report's unit tests.

### What is in scope

- Offline, local document search.
- Local SQL generation with the Ollama model `llama3.2`.
- Local document embeddings with the Ollama model `nomic-embed-text`.
- Read-only DuckDB execution.
- BM25 keyword search, vector embeddings search, and Reciprocal Rank Fusion (RRF) hybrid search.
- Automated and hand-checkable evaluations.
- Failure messages and local refusal behavior.

### What is out of scope

- Live web search is **not implemented**.
- `allow_web_fallback=True` does not perform a fallback. It raises `ValueError` with the message `Web fallback is not configured; this assistant is local-only`.
- The project does not include live Azure web-search coordinates or a working key-to-web-search bridge.
- The repository's separate IT Ops project contains an Azure OpenAI chat client, but it is not wired into `experienced/assistant.py` or this kit.
- The current substring grader is not a semantic correctness grader and does not prove that a citation is truthful.
- The RAG report's historical R4 refusal is not explained by a controlled experiment.

## 2. Repository & File Map

### Experienced directory

```text
Oracle_AI_Bootcamp_Kit/
├── experienced/
│   ├── 01_load_and_checks.py       # Day 1: load CSV files into DuckDB and verify data quality
│   ├── 02_sql_analysis.py          # Day 2: run sales, profit, promotion, RFM, and affinity examples
│   ├── rag.py                      # Day 3: clean documents, chunk them, index and retrieve passages
│   ├── classify_comments.py        # Day 3: classify customer comments as sentiment and theme
│   ├── eval_assistant.py           # Day 4: run the 15 assistant questions and write the CSV
│   ├── eval_rag.py                 # Day 3: run the 99-case RAG grid and generate reports
│   ├── assistant.py                # Day 4: route questions and connect SQL/RAG paths
│   ├── app.py                      # Day 4: Streamlit user interface
│   ├── test_eval_rag.py            # Unit tests for RAG report behavior
│   └── EXPERIENCED_PROJECT_GUIDE.md # This handbook
├── data/oracle_sh/
│   ├── sales.csv                   # Core 918,843-row sales fact table
│   ├── costs.csv                   # Product costs and prices
│   ├── customers.csv               # Customer attributes
│   ├── products.csv                # Product names and categories
│   ├── channels.csv                # Sales channel attributes
│   ├── countries.csv               # Country and region attributes
│   ├── promotions.csv              # Promotion definitions
│   ├── times.csv                   # Calendar and date attributes
│   └── supplementary_demographics.csv # 4,295 survey rows, including comments and affinity-card data
├── docs/
│   ├── sh_README.md                # Oracle SH schema documentation
│   ├── oracle_10k_fy2026.htm       # Oracle fiscal-2026 public 10-K filing
│   ├── day3_r4_debugging_log.md    # Evidence and hypotheses for the R4 refusal
│   └── day4_iteration_log.md       # The 8/15, 14/15, and 15/15 Day 4 iterations
├── eval/
│   ├── golden_doc_questions.csv    # 11 document/refusal questions
│   ├── assistant_test_questions.csv # 15 Day 4 routing and answer questions
│   └── comment_hand_labels.csv     # 12 manually labelled customer comments
├── outputs/
│   ├── sh.duckdb                   # Generated DuckDB database
│   ├── assistant_eval.csv          # Latest 15-question assistant run
│   ├── rag_eval.csv                # Latest RAG grid rows
│   ├── rag_eval_report.md          # Human-readable RAG benchmark report
│   ├── comments_labelled.csv       # Generated comments and their labels
│   └── doc_vectors_*.npz           # Generated dense-embedding caches
├── requirements-fresher.txt
├── requirements-experienced.txt
├── README.md
└── check_setup.py
```

Some of the related files are generated and should be recreated on a different machine if missing. The repository's `README.md` states that files under `outputs/` are mostly ignored by Git.

### Single responsibility of each experienced module

- `01_load_and_checks.py` **loads** the source CSV files and **creates** DuckDB tables and views. It is not the SQL analysis script.
- `02_sql_analysis.py` **queries** an existing database and prints result tables. It is not responsible for rebuilding the database.
- `rag.py` **loads, cleans, chunks, indexes, retrieves, and generates** answers from local documents.
- `classify_comments.py` **labels comments** and evaluates the label prompt against manual labels.
- `eval_assistant.py` **evaluates** `assistant.ask()` on the 15-question CSV.
- `eval_rag.py` **evaluates** retrieval and answer quality over the document goldens and regenerates reports.
- `assistant.py` **routes** a question and coordinates SQL or RAG.
- `app.py` **renders** the Streamlit interface.
- `test_eval_rag.py` **tests report preservation and regeneration**, not live Ollama answers or the SQL database.

## 3. End-to-End Architecture & Routing Diagrams

### Overall system architecture

```mermaid
flowchart TD
    U["Learner or Streamlit user"] --> APP["experienced/app.py"]
    APP --> ASK["assistant.ask(question, allow_web_fallback=False)"]

    ASK -->|True| WF["Web fallback guard\nraise ValueError"]
    ASK -->|False| ROUTE["assistant.route(question)"]

    ROUTE -->|data| SQL["ask_data(question)"]
    ROUTE -->|docs| DOC["answer_docs(question)"]

    SQL --> PROMPT["Few-shot SQL prompt\nllama3.2"]
    PROMPT --> GUARD["clean_sql guard\nsingle SELECT or WITH"]
    GUARD -->|Invalid once| RETRY["One SQL-only retry"]
    RETRY --> GUARD
    GUARD -->|Valid| DB[("outputs/sh.duckdb\nread-only, external access disabled")]
    DB --> TABLE["sales_enriched\nmaximum 200 returned rows"]
    TABLE --> NULL{"One-row aggregate contains NULL?"}
    NULL -->|Yes| NF["NOT FOUND: no value"]
    NULL -->|No| DATARESULT["type=data\nsql + table"]

    DOC --> RAG["rag.answer()\nBM25 + embeddings + RRF"]
    RAG --> CTX["Top passages and exact source IDs"]
    CTX --> CHAT["llama3.2\ngrounded answer"]
    CHAT --> CITES{"Exact citations and numbers valid?"}
    CITES -->|Yes| DOCRESULT["type=docs\nanswer + sources"]
    CITES -->|NOT FOUND| DOCRESULT
    CITES -->|Invalid citation or number| RETRYANS["One citation/number correction"]
    RETRYANS --> CITES
    CITES -->|Malformed refusal or uncited, unnumbered answer| DOCERROR["Raise ValueError"]

    DATARESULT --> APP
    NF --> APP
    DOCRESULT --> APP
    WF --> APP
```

### Request lifecycle for `ask()`

The exact guard order is important: the web-fallback guard precedes routing; document refusal is produced after retrieval.

```mermaid
flowchart TD
    START["ask(question, allow_web_fallback=False)"] --> FALLBACK{"allow_web_fallback=True?"}
    FALLBACK -->|Yes| STOP["Fail immediately\nraise ValueError"]
    FALLBACK -->|No| STARTTIME["Start elapsed timer"]
    STARTTIME --> ROUTE["route(question)"]

    ROUTE --> DATAPATH{"route == data?"}
    DATAPATH -->|Yes| LLMSQL["ask_data(question)\ngenerate SQL"]
    LLMSQL --> SQLGUARD{"clean_sql accepts exactly one SELECT/WITH?"}
    SQLGUARD -->|First failure| SQLRETRY["Generate one corrected SQL-only response"]
    SQLRETRY --> SQLGUARD
    SQLGUARD -->|Second failure| SQLERROR["Raise ValueError"]
    SQLGUARD -->|Valid| RUNSQL["Run in read-only DuckDB cursor\nlimit 200 rows"]
    RUNSQL --> SQLRESULT["Return type=data, sql, table, elapsed_s"]

    DATAPATH -->|No| DOCS["answer_docs(question)"]
    DOCS --> RAGANSWER["Hybrid RAG, 5 passages"]
    RAGANSWER --> DOCRESULT["Return answer and original passages\nNOT FOUND is final"]
    DOCRESULT --> DOCRETURN["Return type=docs, answer, sources, elapsed_s"]

```

This flowchart distinguishes refusal, error, and fallback states:

- `NOT FOUND` is a valid document refusal.
- `ValueError` and execution exceptions are failures, not answers.
- The unconfigured web fallback fails closed.

### Data and RAG pipeline

```mermaid
flowchart LR
    subgraph Sales["Sales data pipeline"]
        CSV["data/oracle_sh/*.csv"] --> LOAD["01_load_and_checks.py"]
        LOAD --> TABLES["DuckDB tables\nsales, costs, customers, products,\nchannels, countries, promotions,\ntimes, supplementary_demographics"]
        TABLES --> CHECK["13 or more data-quality checks\nverified by script assertions/prints"]
        TABLES --> PROFITS["profits view\ninner join cost rows"]
        TABLES --> CLEAN["customers_clean view"]
        TABLES --> ENRICHED["sales_enriched view\n918,843 left-side sales rows"]
        PROFITS --> DB[("sh.duckdb")]
        CLEAN --> DB
        ENRICHED --> DB
    end

    subgraph RAG["Document RAG pipeline"]
        README["docs/sh_README.md"] --> LOADTXT["UTF-8 text"]
        TENK["docs/oracle_10k_fy2026.htm"] --> HTML["BeautifulSoup HTML cleanup"]
        LOADTXT --> CHUNK["Overlapping chunks\ndefault size 1200, overlap 200"]
        HTML --> CHUNK
        CHUNK --> BM25["BM25Okapi keyword index"]
        CHUNK --> EMBED["nomic-embed-text embeddings"]
        EMBED --> CACHE["outputs/doc_vectors_SIZE_OVERLAP.npz"]
        BM25 --> SEARCH["Retrieve pool of 30"]
        CACHE --> SEARCH
        SEARCH --> MODES{"Mode"}
        MODES -->|bm25| TOP["Top 5 keyword passages"]
        MODES -->|embeddings| VECTOR["Top 5 vector passages"]
        MODES -->|hybrid| RRF["RRF fusion of both rankings"]
        RRF --> TOP
        VECTOR --> TOP
        TOP --> CONTEXT["Tagged context with exact SOURCE IDs"]
        CONTEXT --> LLAMA["llama3.2 grounded generation"]
        LLAMA --> VALID{"Citation and number checks"}
        VALID -->|Valid| ANSWER["One sentence + source ID"]
        VALID -->|NOT FOUND| ANSWER
        VALID -->|Invalid| CORRECT["One correction prompt"]
        CORRECT --> VALID
    end
```

The `01_load_and_checks.py` script currently prints a profit result and the enriched-row count. The detailed meaning of the check set is verified in the script, while a formal pass/fail written report is **Not verified in repo** for the experienced Day 1 folder.

## 4. Step-by-Step Build History

### Day 1: Load and data quality

**Commit evidence:** `eb4ba00` added the experienced Day 1 loader and data-quality log.

**What was built**

- Nine CSV files were loaded into an in-memory-to-disk DuckDB database.
- `AMOUNT_SOLD` was detected as text with trailing spaces and converted to `DECIMAL(10,2)`.
- Data-quality checks were created for sales counts, totals, duplicate IDs, orphan IDs, missing costs, quantities, promotions, marital status, income, source/effective columns, buyers, regions, household sizes, and comments.
- `profits`, `customers_clean`, and `sales_enriched` views were created.

**Why DuckDB**

DuckDB provides SQL on local tabular files without a separate database server. It also supports read-only connections and view-based SQL analysis.

**Verified baseline**

The root README and loader script verify these control totals:

| Measure | Expected |
|---|---:|
| Sales rows | 918,843 |
| Total `AMOUNT_SOLD` | 98,205,831.21 |
| Duplicate customer IDs | 0 |
| Sales with unknown customer | 0 |
| Sales with no cost row | 2,804 |
| Rows where quantity differs from 1 | 0 |
| Promotion 999 sales rows | 887,837 |
| Distinct buyers | 7,059 |

The README also lists 55,500 customers and 918,843 sales across 2019–2022.

**Verification command**

```powershell
Set-Location 'C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit'
& 'D:\Anaconda\python.exe' -B experienced\01_load_and_checks.py
```

Look for `OK` for each named check and for `918843` in the enriched-row count.

### Day 2: SQL analysis

**Commit evidence:** Day 2 experienced work is represented in the historical branch sequence and in `experienced/02_sql_analysis.py`. The root README records an experienced Day 2 dashboard/checkpoint.

**What was built**

- Year-on-year sales.
- The highest-selling product in each year.
- Profit margin by category and channel.
- Promotion versus no-promotion sales.
- Recency, frequency, and monetary (RFM) customer segments.
- Affinity-card holder comparison.

**Why these analyses**

The queries demonstrate grouping, ranking, window functions, conditional aggregation, and left joins. RFM is a common business segmentation pattern: rank customers by last purchase, purchase frequency, and spending.

**Verified baseline**

The root README reports:

- 2022 sales: $28.14 million.
- 2022 year-on-year growth: 18.4%.

The script does not save TODO outputs by itself. Its TODO comments ask for those extensions; only the demonstrated starter analysis is implemented in the visible file.

**Verification command**

```powershell
& 'D:\Anaconda\python.exe' -B experienced\02_sql_analysis.py
```

This requires `outputs/sh.duckdb` from Day 1.

### Day 3: RAG and comment classification

**Commit evidence:** `426c244` completed the RAG pipeline, 99-run evaluation, and comment classifier. `0cbab7a` added the R4 debugging log. `3135891` added R4 report notes. `ddcc40d` preserved evaluation artifacts and unit tests.

**What was built**

- A local document loader for the SH README and the 10-K HTML.
- Fixed-size text chunks with overlap.
- BM25 keyword retrieval.
- Ollama `nomic-embed-text` dense-vector retrieval.
- RRF hybrid retrieval.
- Cached normalized embedding vectors.
- A grounded `llama3.2` answer function with citation and number checks.
- A comment classifier with baseline and refined prompts.
- An evaluation grid covering:
  - 3 retrieval modes: BM25, embeddings, hybrid.
  - 3 chunk sizes: 600, 1,200, 2,000.
  - 11 golden questions: 10 answerable and 1 refusal.

**Why hybrid retrieval**

BM25 is useful for exact words and identifiers. Embeddings are useful for semantic similarity. Hybrid fusion combines both rankings. In the saved report, hybrid with 1,200-character chunks was the best measured setup.

**Verified RAG baseline**

The saved report records:

| Configuration | Retrieval hit@5 | Answer accuracy | Citation rate |
|---|---:|---:|---:|
| BM25 600 | 8/10 | 8/11 | 8/10 |
| BM25 1,200 | 9/10 | 9/11 | 9/10 |
| BM25 2,000 | 9/10 | 9/11 | 9/10 |
| Embeddings 600 | 3/10 | 3/11 | 5/10 |
| Embeddings 1,200 | 7/10 | 8/11 | 9/10 |
| Embeddings 2,000 | 8/10 | 9/11 | 8/10 |
| Hybrid 600 | 8/10 | 8/11 | 9/10 |
| Hybrid 1,200 | 10/10 | 10/11 | 9/10 |
| Hybrid 2,000 | 8/10 | 8/11 | 8/10 |

The denominator differs: retrieval and citation exclude the unanswerable X1 row, while answer accuracy includes it.

The comment hand-label results in the saved report are:

- Sentiment accuracy: 11/12 (91.7%).
- Theme accuracy: 11/12 (91.7%).
- Exact sentiment/theme pair agreement: 10/12 (83.3%).
- Missing predictions: 0/12.

These scores use the same 12 hand labels for prompt selection and accuracy, so they are not independent validation.

**R4 result**

In the saved hybrid/1,200 run, `SH-README#1` contained both required facts and retrieval succeeded, but the model answered `NOT FOUND`. Answer and citation correctness were therefore false. The repo explicitly says that the strict prompt, temperature, or context formatting are hypotheses, not proven causes.

**Verification commands**

```powershell
& 'D:\Anaconda\python.exe' -B experienced\rag.py --mode hybrid --chunk-size 1200
& 'D:\Anaconda\python.exe' -B experienced\classify_comments.py
& 'D:\Anaconda\python.exe' -B experienced\eval_rag.py
& 'D:\Anaconda\python.exe' -B -m unittest experienced.test_eval_rag
```

The RAG evaluator requires Ollama for embedding and chat runs but has BM25/search-only fallback behavior in its implementation.

### Day 4: One assistant

**Commit evidence:** `df9f5dc` added the routing, SQL guardrails, UI, and evaluator. `b19b319` added the current-day audit caveats and R4/X1 behavior documentation. `f55dae6` added the Day 4 README summary.

**What was built**

- Deterministic routing rules and Ollama JSON routing for ambiguous questions.
- A few-shot data-to-SQL prompt.
- SQL validation and one retry.
- A read-only, externally disconnected DuckDB connection.
- The local RAG answer path.
- A final `NOT FOUND` refusal retaining retrieved sources; no retry for that response.
- Normal RAG grounding and refusal for unsupported X1-style questions.
- A Streamlit interface.
- A 15-question evaluation harness.

**Why these design decisions**

- A `docs` default reduces the risk of an ambiguous question querying the sales database incorrectly.
- SQL validation prevents prose or multiple SQL statements from reaching the database.
- A read-only connection and locked configuration reduce database risk.
- `NOT FOUND` makes a refusal explicit; retrieved source IDs may still be returned.
- Keeping fallback disabled preserves the offline baseline.

**Verified iteration history**

The repository's Day 4 iteration log records:

| Iteration | Assistant score | Correct routes | Main result |
|---|---:|---:|---|
| Initial | 8/15 | 8/15 | Seven document/refusal questions routed to data |
| Routing and SQL checkpoint `df9f5dc` | 14/15 | 15/15 | R4 remained the only content failure |
| Document-path follow-up | 15/15 | 15/15 | R4 recovered; X1 remained refused |
| Patches removed/generalized | 15/15 | 15/15 | R4/X1-specific checks removed; generic grounding retained the dev score |
| Refusal retry removed | 15/15 | 15/15 | `NOT FOUND` is final |

Current held-out result: 11/12 automatically with 12/12 routes; the prior manual review remains 11 full yes plus 1 partial because no answers changed. H4 was the partial case.

In historical one-run ablations, the new prompt with and without retry scored 15/15; the old prompt with retry scored 14/15, all with 15/15 routes. R4 passed without retry under the new prompt and failed with an incomplete accepted retry under the old prompt; the comparison suggests, but does not prove, a prompt contribution. X1 passed all variants, so its cause is not isolated. The previous dev run attempted one retry and accepted none; held-out attempted three and accepted none. The held-out set was written by the same agent as the code changes and graded by substrings. Dev prompts include exact or near-exact dev questions. See [patch history](TARGETED_PATCHES_HISTORY.md) for commands and the H5 regrade.

The CSV that remains in `outputs/` is the latest run, not a history of all iterations.

**Verification command**

```powershell
Set-Location 'C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit'
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_heldout_questions.csv --out assistant_heldout_eval.csv
```

The current saved run is recorded as 15/15 overall and 15/15 routes.

## 5. Deep Dive Into Every Module

### `experienced/01_load_and_checks.py`

**Purpose**

Load the nine source CSV files into a DuckDB database and create the views used later by the assistant.

**Entry point**

Running the file with Python executes its top-level code; it has no argument parser.

**Main behavior**

1. Locate the kit root by searching ancestor directories for `data/oracle_sh`.
2. Create `outputs/sh.duckdb`.
3. Replace or recreate each named table from its CSV.
4. Trim and convert `sales.amount_sold` from text to a two-decimal number.
5. Print and compare data-quality checks.
6. Build `profits`, `customers_clean`, and `sales_enriched`.
7. Close the database connection.

**Views**

- `profits`: inner joins sales to cost rows, preserving the Oracle profit-view behavior and omitting the 2,804 sales rows that have no cost.
- `customers_clean`: removes the two empty source columns `cust_src_id` and `cust_eff_to`, and replaces missing marital-status and income values with `unknown`.
- `sales_enriched`: left-joins sales to time, product, channel, customer/country, and cost data so there is still one row per sale.

**Guardrails and edge cases**

- The sales fact side is retained in `sales_enriched` by left joins.
- `profit` is `NULL` when no cost is available.
- The script does not preserve an existing database; it recreates named tables and views.

### `experienced/02_sql_analysis.py`

**Purpose**

Demonstrate read-only SQL analysis against `outputs/sh.duckdb`.

**Entry point**

Top-level script execution.

**Input**

An existing `sales`, `profits`, `products`, `channels`, `supplementary_demographics`, and `sales_enriched` database created by the loader.

**Output**

Printed pandas DataFrames. No CSV or dashboard file is written by the current script.

**Key patterns**

- Window functions use `LAG` and `RANK`.
- Aggregation and `GROUP BY` produce annual and category metrics.
- `NTILE(4)` creates four RFM bands.
- Affinity-card comparisons are descriptive only.

**Failure handling**

There is no custom exception handling. Missing `sh.duckdb` or a missing table will raise a database or file error.

### `experienced/rag.py`

**Purpose**

Turn the two documents into searchable chunks and return grounded answers or an explicit refusal.

**Entry point**

The module can be imported or run from the command line.

**CLI**

```text
python experienced/rag.py [--mode bm25|embeddings|embed|hybrid]
                           [--chunk-size INTEGER]
                           [--question TEXT]
                           [--rebuild-cache]
```

**Key functions**

- `html_text(path)`: removes scripts, styles, and inline XBRL headers and returns cleaned plain text.
- `load_sources()`: loads the SH README and 10-K once per process.
- `chunk(text, source, size, overlap)`: creates fixed-size chunks and source IDs such as `SH-README#1`.
- `embed(texts, prefix)`: batches texts, calls Ollama embeddings, validates finite vectors and nonzero norms, and normalizes them.
- `DocIndex.search(...)`: validates parameters, searches BM25 and/or vector rankings, and fuses a hybrid ranking with RRF.
- `search(...)`: prepares an index and calls `DocIndex.search()`.
- `answer(...)`: retrieves passages, constrains the model to exact source IDs, retries invalid grounding once, and handles Ollama chat failure.

**Constants**

- Chat model: `llama3.2`.
- Embedding model: `nomic-embed-text`.
- RRF constant: `RRF_K = 5`.
- Default chunk size: 1,200 characters.
- Default overlap: `size // 6`, which is 200 for 1,200 characters.
- Candidate pool: 30 passages.
- Final answer hit count: 5 passages.

**Return schema for `answer()`**

```text
(text, hits)
```

Each hit is a dictionary with:

```python
{"id": "SH-README#1", "text": "..."}
```

**Guardrails and edge cases**

- Chunk size must be positive.
- Overlap must be nonnegative and smaller than chunk size.
- The retrieval mode must be one of `bm25`, `embeddings`, or `hybrid`.
- `k` and the retrieval pool must be positive.
- Embedding caches are validated for signature, shape, and unit-length finite vectors.
- A stale or unreadable cache is rebuilt.
- Ollama embedding failures fall back to BM25.
- Ollama chat failures fall back to the best BM25 passage.
- Invalid citations or unsupported numbers may trigger one correction attempt; output containing `NOT FOUND` never does.
- A non-exact refusal or an uncited, unnumbered answer raises `ValueError` without correction.
- A final ungrounded response raises `ValueError`.

### `experienced/classify_comments.py`

**Purpose**

Label customer comments with a sentiment and a theme, evaluate a baseline prompt against a refined prompt, choose the prompt with stronger exact-pair agreement, and classify the source comment file.

**Entry point**

Top-level `main()`.

**Inputs**

- `data/oracle_sh/supplementary_demographics.csv`.
- `eval/comment_hand_labels.csv`.

**Output**

- `outputs/comments_labelled.csv`.
- Console prompt-comparison and affinity-card summaries.

**Return schema for `classify_comment()`**

```python
{"sentiment": "positive", "theme": "service"}
```

It returns `None` after two invalid label responses. Ollama or model failures raise `RuntimeError`.

**Label domains**

Sentiments: `positive`, `neutral`, `negative`.

Themes: `price`, `privacy`, `affinity card`, `service`, `other`.

**Guardrails and edge cases**

- Ollama must return valid JSON matching the exact JSON schema.
- Invalid responses receive one correction prompt.
- Blank comments are excluded from unique-comment classification.
- A source with no successfully classified comment raises `RuntimeError` and does not write output.
- Prompt selection uses the same hand labels used for scoring.
- Affinity-card comparisons are descriptive and do not establish causation.

### `experienced/eval_assistant.py`

**Purpose**

Run all 15 assistant questions once and save route, answer, pass/fail, and timing details.

**Entry point**

`python -B experienced/eval_assistant.py` from the kit directory.

**Input**

`eval/assistant_test_questions.csv`.

**Output**

`outputs/assistant_eval.csv`, plus one console line per question and a final score.

**CSV fields**

- `id`
- `question`
- `expected_route`
- `actual_route`
- `expected`
- `actual_output`
- `passed`
- `failure_reason`
- `elapsed_s`

**For data results**

The harness converts `table` to CSV and adds the SQL text to `summary`.

**For document results**

The harness combines `answer` and source IDs.

**Grading**

- It compares the actual route exactly.
- For every expected answer except `NOT_FOUND`, it performs case-insensitive substring checks.
- `NOT_FOUND` must match exactly after trimming and uppercasing.
- It is not a citation-quality or semantic grader.

### `experienced/eval_rag.py`

**Purpose**

Evaluate RAG retrieval and answers across retrieval modes and chunk sizes and generate Markdown/CSV reports.

**Entry point**

`python experienced/eval_rag.py`.

**Input**

- `eval/golden_doc_questions.csv`.
- Generated comment-label and hand-label CSV files.

**Output**

- `outputs/rag_eval.csv`.
- `outputs/rag_eval_report.md`.

**Main functions**

- `matches_expected(text, expected)`: implements the same substring or numeric text match heuristic.
- `evidence_hit(hits, source, evidence)`: verifies that a hit belongs to the expected source and contains the evidence text.
- `evaluate_question(...)`: retrieves passages and measures hit, answer, citation, and refusal behavior.
- `score(values)`: writes measured pass/total and percentage text.
- `comment_report()`: calculates comment sentiment/theme agreement and preserves the previous report section if inputs are missing.
- `write_report(results)`: writes the complete human-readable report.

**Edge cases**

- Missing comment-label inputs cause a warning and preserve the prior comment section.
- Conflicting duplicate comment predictions raise `ValueError` and do not overwrite the report.
- Retrieval fallback status and Ollama chat fallback status are preserved in result columns.

### `experienced/app.py`

**Purpose**

Provide a simple Streamlit question interface.

**Entry point**

```powershell
& 'D:\Anaconda\python.exe' -B -m streamlit run experienced/app.py
```

**UI behavior**

- Starts Streamlit page setup and page title.
- Checks Ollama with `ollama.list()` in the sidebar.
- Shows example questions and allows one example to fill the question field.
- Calls `ask(question)` without enabling web fallback.
- Displays `type`, `elapsed_s`, SQL and a table for data results, or answer and sources for documents.
- Converts unhandled exceptions to visible Streamlit errors.

**Return expectations**

The app assumes the result dictionary is either:

```python
{
    "type": "data",
    "sql": "...",
    "table": pandas.DataFrame,
    "elapsed_s": 1.23,
}
```

or:

```python
{
    "type": "docs",
    "answer": "...",
    "sources": ["SH-README#1"],
    "elapsed_s": 1.23,
}
```

### `experienced/assistant.py`

**Purpose**

Coordinate routing, SQL generation, RAG answers, unsupported-document refusal through RAG, and elapsed timing.

**Key entry point**

```python
ask(question, allow_web_fallback=False)
```

**Key functions**

- `llm(prompt, fmt=None)`: calls Ollama `llama3.2` with temperature 0 and 4,096 context tokens.
- `route(question)`: applies deterministic document and sales rules, requests JSON for ambiguous cases, and falls back to `docs`.
- `clean_sql(text)`: requires text beginning with `SELECT` or `WITH`, strips an optional SQL fence and trailing semicolon, and rejects internal semicolons.
- `ask_data(question)`: generates SQL, guards it, executes it with a fresh cursor, limits results to 200 rows, and converts a single-row aggregate NULL to `NOT FOUND: no value`.
- `answer_docs(question)`: calls local RAG once and returns its answer and hits; `NOT FOUND` is final.
- `ask(...)`: enforces the top-level guard order and returns the final dictionary.

**Top-level result keys**

Data:

```python
{"type": "data", "sql": "...", "table": pandas.DataFrame, "elapsed_s": 1.23}
```

Docs:

```python
{"type": "docs", "answer": "...", "sources": ["..."], "elapsed_s": 1.23}
```

**Failure handling**

- An enabled web fallback raises `ValueError`.
- Invalid JSON or Ollama route failures emit a warning and route to `docs`.
- A data SQL guard failure triggers one retry, not an infinite loop.
- SQL execution errors are not automatically retried.
- Unsupported X1-style questions follow the normal docs path; refusal depends on model grounding and is not guaranteed.
- RAG chat and embedding failures are handled inside `rag.py`.

### `experienced/test_eval_rag.py`

**Purpose**

Unit-test RAG report rendering and file-preservation behavior without making live Ollama calls.

**Framework**

Python `unittest`, pandas, and `unittest.mock.patch`.

**Tests**

1. RAG report regeneration is deterministic and includes R4/R4 comment-score text.
2. An R4 note combines correctly with an existing warning.
3. Missing comment-label inputs preserve the previous report with a single stale-warning notice.
4. Conflicting comment predictions raise `ValueError` without overwriting the previous report.

**Command**

```powershell
& 'D:\Anaconda\python.exe' -B -m unittest experienced.test_eval_rag
```

## 6. Problems Faced, Root Causes & Solutions

| Problem or trade-off | Root cause | Repository evidence | Solution in the project |
|---|---|---|---|
| Initial document/refusal questions routed to data | The router had insufficient document examples and weak deterministic distinction | Initial 8/15 route: 8/15; Day 4 iteration log | Added document/data terms, JSON examples, sales-metric rules, and a `docs` default for ambiguous or unavailable routing |
| Wrong SQL from Oracle annual-report questions | Oracle Corporation revenue questions were interpreted as sales from a year | Iteration log: K1 generated 2026 sales SQL and returned NULL | Improved routing before SQL generation and preserved `docs` for Oracle 10-K questions |
| Model returned SQL prose or multiple statements | Free-form generation did not guarantee a single executable statement | Iteration 1 rejected R1/R4/K5-style responses | Added `clean_sql`, a one-time SQL-only retry, and clear second-failure exceptions |
| NULL aggregate could look like an answer | SQL `SUM`/other aggregates can return no numeric value | Iteration log and `ask_data()` implementation | For exactly one row containing a null and an aggregate-name match, return `NOT FOUND: no value` |
| R4 refused despite retrieved evidence | The generation layer refused after successful retrieval; the cause is not proven | `outputs/rag_eval_report.md`, `docs/day3_r4_debugging_log.md` | The stricter grounding prompt may have helped; refusals are final |
| Unsupported X1-style questions could be invented | The old literal fictional/SH/CEO branch bypassed evidence | X1 golden and old `assistant.py` patch | Removed the literal check; unsupported questions now go through normal RAG grounding and citation validation |
| Web fallback could be accidentally enabled | `allow_web_fallback=True` needs a real implementation | Current `assistant.ask()` guard | It raises `ValueError`; no live fallback call is made |
| No key-to-web-search bridge | The prompt supplied no verified endpoint or result schema; no provider helper exists in the kit | Repo search and current source | Do not connect the local IT Ops Azure client; it is separate and does not expose web search |
| Dense embeddings unavailable offline or on a machine | Ollama or the embedding model may be absent | `rag.py` catches Ollama transport errors | BM25 remains usable and the RAG evaluator records fallback |
| Chat unavailable | Ollama chat may be offline or missing `llama3.2` | `rag.py` catches chat transport errors | Return the best BM25 passage with a search-only prefix |
| Embedding cache stale or corrupt | Documents or chunk parameters change; cache files can be invalid | `DocIndex` cache signature and validation | Rebuild and write a temporary `.npz`, validate fields, then atomically replace |
| Ungrounded answer or invented numbers | A model answer can cite unavailable IDs or state numbers absent from cited text | `rag.answer()` validation logic | Correct invalid citations or numbers once, or raise `ValueError`; never retry output containing `NOT FOUND` |
| BM25 misses semantic wording | Exact keywords do not always represent meaning | Saved RAG report: embedding/hybrid differences | Use embedding retrieval or hybrid RRF |
| Embedding-only retrieval underperforms on identifiers | Dense embeddings can miss exact terms and identifiers | Saved hybrid 1,200 result: 10/10 retrieval hit | Default the application to hybrid |
| Report could be overwritten by missing-label errors | Comment-label files are optional generated inputs | `test_eval_rag.py` | Preserve previous report and add a stale-warning notice |
| Conflicting comment labels could silently overwrite data | Duplicate comments could receive incompatible predictions | `test_eval_rag.py` | Raise `ValueError` before report overwrite |
| Grading could imply semantic correctness | Substring and numeric match checks are shallow | README and Day 4 iteration log | Clearly label it as substring-based, not semantic or citation-quality grading |

### The offline boundary

The `experienced/` application is offline for all included data and retrieval once dependencies and Ollama models are available. It does not make an external web-search request. If Ollama is unavailable:

- BM25 retrieval can still run.
- The RAG answer function can return the best local passage.
- Embeddings and written answers require Ollama.
- SQL generation and `eval_assistant.py` require the chat model.

### The Azure SDK in the parent repo

The parent `it_opps` directory, not `Oracle_AI_Bootcamp_Kit/experienced`, contains an Azure OpenAI SDK client. It uses environment variables for endpoint, key, deployment, and API version. It is for a separate IT incident chatbot and does not pass web-search tools to chat completions.

**Not verified in repo:** any Azure web-search endpoint, deployment capability, response JSON schema, result-array key, or live provider contract.

## 7. Evaluation & Testing Guide

### Prerequisites

From the kit directory, ensure:

- `outputs/sh.duckdb` exists.
- Ollama is running.
- `llama3.2` is available.
- `nomic-embed-text` is available for embedding-based RAG.
- Experienced requirements are installed.

### Run the 15-question assistant evaluation

```powershell
Set-Location 'C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit'
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py
```

How to read the output:

- `PASS` means the route and expected answer checks both passed.
- `wrong route` means the expected and actual route differ.
- `answer mismatch` means the generated text did not contain the expected substring.
- `execution error` means Python raised an exception.
- The final score is `passed/15`.
- `elapsed_s` is the measured time for `ask()`.

The file is overwritten progressively and at end. Inspect:

```powershell
Get-Content .\outputs\assistant_eval.csv
```

### Run the RAG benchmark

```powershell
& 'D:\Anaconda\python.exe' -B experienced\eval_rag.py
```

This runs 99 cases: 3 modes × 3 chunk sizes × 11 questions. It writes:

- `outputs/rag_eval.csv`.
- `outputs/rag_eval_report.md`.

The report separates:

- Retrieval hit@5.
- Answer accuracy.
- Citation rate.
- Refusal rate.
- Ollama or retrieval unavailable cases.

### Run the RAG unit tests

```powershell
& 'D:\Anaconda\python.exe' -B -m unittest experienced.test_eval_rag
```

Expected test categories:

- Report generation and deterministic R4 text.
- Warning preservation.
- Missing input preservation.
- Conflicting prediction rejection.

These tests use temporary directories and do not test a live LLM.

### Run comment classification

```powershell
& 'D:\Anaconda\python.exe' -B experienced\classify_comments.py
```

This compares baseline and refined prompts on 12 hand labels and writes `outputs/comments_labelled.csv`.

### Run the RAG CLI directly

```powershell
& 'D:\Anaconda\python.exe' -B experienced\rag.py --mode hybrid --chunk-size 1200 --question "Which SH tables are partitioned?"
```

To rebuild the embedding cache:

```powershell
& 'D:\Anaconda\python.exe' -B experienced\rag.py --mode hybrid --chunk-size 1200 --rebuild-cache
```

### Run the Streamlit application

```powershell
& 'D:\Anaconda\python.exe' -B -m streamlit run experienced\app.py
```

### Retry vs no retry experiment (experiment only)

The shipped code does not retry **NOT FOUND**. A temporary out-of-repo refusal-retry variant was run once per set: no retry was accepted, no answer changed, and no fabricated answer was observed. This does not cover the separate citation/number correction for non-refusals.

| Question set | Retries tried / accepted | Answers changed | Made-up answers observed | Mean seconds: without → with |
|---|---:|---:|---:|---:|
| Dev (15) | 1 / 0 | 0 | 0 | 17.3 → 18.0 |
| Held-out (12) | 3 / 0 | 0 | 0 | 22.4 → 26.4 |
| User (5) | 5 / 0 | 0 | 0 | 38.8 → 52.2 |

**Details** (no-retry / retry):

| Set | Answerable correct | Still refused | Should-refuse correct | Fabricated | Retries tried / accepted | Mean / max seconds |
|---|---|---|---|---|---|---|
| Dev | 14/14 / 14/14 | 0 / 0 | 1/1 / 1/1 | 0 / 0 | 0/0 / 1/0 | 17.27 / 38.88 → 17.96 / 45.07 |
| Held-out | 8/9 / 8/9 (H4 partial) | 0 / 0 | 3/3 / 3/3 | 0 / 0 | 0/0 / 3/0 | 22.41 / 35.21 → 26.38 / 56.03 |
| User | 0/3 / 0/3 | 3 / 3 | 2/2 / 2/2 | 0 / 0 | 0/0 / 5/0 | 38.84 / 72.42 → 52.17 / 71.09 |

Scores were unchanged: dev 15/15, held-out 11/12 (H4 partial), user 2/5. Caveats: user set already seen, small sets, agent-written expected answers, substring grading, one run each. Method and commands: `experienced/TARGETED_PATCHES_HISTORY.md`, section "Retry vs no retry experiment".

### Independent user-written check (experiment only)

Five questions (U1-U5) were written by the agent from the source text, with agent-written expected answers, and run once before any tuning. Recorded result: 2/5 (`outputs/assistant_user_eval.csv`). Verified review in `eval/assistant_user_verify.md` (companion note `eval/assistant_user_questions_REVIEW.md`; label "agent-classified from source search; spot-check the cited passages"): U1 retrieval miss, expected NOT FOUND partly wrong; U2 defensible refusal; U3 genuine miss (revenue chunks #267/#204 outside the top five; grader expects "12%" while the source has "12 %"); U4 and U5 correct refusals. Caveats: five questions, agent-written expected answers, substring grading, one run each. No fabricated answers were observed in these runs, but this is not a claim of zero hallucinations.

## 8. Current Limitations, Open Risks & Next Steps

### Current limitations

1. **Live web search is absent.** No HTTP endpoint, search-provider SDK, or web-result parser is wired into `experienced/`.
2. **Azure coordinates are absent from the kit.** The separate parent-repo chat client exists, but there are no verified Azure web-search contract details for this kit.
3. **The SQL guard is syntax-oriented.** It rejects semicolons and requires a SELECT/WITH prefix, but it is not a complete SQL parser or authorization engine.
4. **SQL execution uses a table-only scope by convention.** The connection is read-only and external access is disabled, but the guard is still text-based.
5. **The 200-row cap is UI safety.** It does not guarantee a semantically complete answer.
6. **`NOT FOUND` is final.** A separate citation/number correction never retries output containing those words and does not prove semantic grounding or identify every possible natural-language refusal.
7. **The comment comparison is not causal.** It describes affinity-card versus other surveyed rows only.
8. **The golden and held-out sets are small.** They are suitable for regression checks, not broad generalization claims.
9. **The evaluator overwrites CSV output.** Historical 8/15 and 14/15 rows cannot be reconstructed from the latest CSV.
10. **No independent semantic grader is present.** Substrings, numeric checks, route values, and citation presence are measurable but limited.

### Open risks

- Ollama availability may change the route or answer.
- Model output may vary despite temperature set to 0.
- A cached embedding vector may be invalidated by a document or chunk-setting change.
- The RAG answer check can reject valid prose with an invalid or missing citation.
- Data SQL can be semantically wrong even if the SQL guard accepts it.
- An answer could cite the correct source ID but fail to support the claim semantically.
- The 10-K and SH README may change when data is re-downloaded.

### Recommended next steps

1. Create a separately named web-fallback module or helper only after the web contract is complete.
2. Add explicit endpoint, HTTP method, auth header format, timeout, proxy/TLS behavior, result array key, title/URL/snippet mapping, and error/rate-limit handling.
3. Keep fallback disabled in the 15-case baseline until live tests have a fail-closed contract.
4. Add unit tests for fallback enablement, empty results, malformed JSON, timeout, and source mapping.
5. Add a larger independent evaluation set for routes and document answers.
6. Add semantic evidence validation or human review instead of relying only on substrings.
7. Capture one SQL result and one RAG answer as stable smoke-test fixtures.
8. Expand R4 into a controlled prompt/temperature/context-format ablation before changing its prompt.

### Not verified in repo

- A live web-search endpoint.
- A web-search API key, token format, or Azure deployment.
- Bing, Tavily, SerpAPI, or another external provider integration.
- Web-search response JSON field names.
- Live web-search timeout or rate-limit behavior.
- Independent semantic correctness of the 15/15 result.
