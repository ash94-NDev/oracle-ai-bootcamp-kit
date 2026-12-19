# Deck at a glance

**Audience:** Technical evaluators, project reviewers, and learners.

**One-sentence story arc:** Two engines are easy; choosing the right engine reliably is the hard part, and the router is the main system story measured from 8/15 routing to 15/15.

**Color legend:**

- SQL path: `#2563EB` — blue
- RAG path: `#16A34A` — green
- Red = guardrails working as designed: `#DC2626`
- Amber = failure, problem, or not-yet-complete state: `#D97706`
- Neutral text and non-path charts: `#374151` dark gray; `#9CA3AF` light gray

Blue and green are reserved for the SQL and RAG paths. Amber marks failures and not-yet-complete states.

---

## Reusable footer: mini-map

Use a small version of the Slide 2 diagram as a footer element on slides 3, 4, and 5. It is not a second visual. Highlight the active path: blue `#2563EB` for the SQL path on slide 3, green `#16A34A` for the RAG path on slides 4 and 5. Leave the inactive path neutral.

---

### Slide 1: One question box answers numbers and documents, and shows its evidence

**Goal:** The audience should understand the product outcome: the same local interface handles numeric sales questions and cited document questions without exposing mixed answer types.

**On-slide text:**
- Sales numbers or document facts?
- Two kinds of questions, one local-only box
- Each answer shows its own evidence

**Visual:** ONE screenshot-style frame with the actual question-box label "Ask about 2019-2022 sales or the Oracle documents" at the top. Split the frame into two side-by-side answer cards: the left card is blue and shows a numeric sales question, SQL, and a result table; the right card is green and shows a document question, a concise answer, and a source ID. Make the answer types visibly different. Placeholder name: "Insert screenshot: Streamlit UI - one numeric, one document question".

**Speaker notes:**
- Talk track: "The app does not turn every question into the same kind of answer. Numeric questions return SQL and a table; document questions return a grounded answer and source IDs."
- Talk track: "The question box is local to the application and never makes a web fallback available."
- Likely question: "Why show both answer types together?" Answer: "The router determines whether the result should be a table or a cited passage, and this makes that separation visible."

**Evidence anchors:** `experienced/app.py:27-42`; `experienced/assistant.py:146-160`; `README.md:137-149`.

**Fallback:** Use a static split frame labeled "Data: SQL + table" and "Docs: answer + source" rather than claiming a live run.

---

### Slide 2: Choosing the right path is the hard part, so a router decides first

**Goal:** The audience should see the router as the central decision point and understand the simplified data/RAG split.

**On-slide text:**
- The router has to choose reliably
- Question → router → SQL or RAG
- Sales numbers → SQL; documents → RAG

**Visual:** ONE simplified Mermaid diagram, with the router neutral and the two paths distinct:

```mermaid
flowchart LR
    Q["Question"] --> R{"Router"}
    R -->|sales numbers| S["Question -> SQL"]
    S --> D[("DuckDB<br/>read-only")]
    R -->|documents| G["Hybrid retrieval<br/>-> cited answer"]
    D --> U["Answer + evidence<br/>+ elapsed_s"]
    G --> U
```

Place a thin red strip above the router: "Local guards run first: no web fallback · fictional-CEO refusal". Use blue `#2563EB` only on `S` and `D`, green `#16A34A` only on `G`, and neutral `#374151` for the router and central labels.

**Speaker notes:**
- Talk track: "The visible hard problem is not the SQL or RAG implementation alone. It is choosing which implementation receives the question."
- Talk track: "Before routing, the fallback guard blocks external fallback and the fictional-SH-CEO guard refuses locally."
- Talk track: "Routing uses deterministic document/sales rules first. Ambiguous cases ask Ollama for exactly `data` or `docs`; invalid or unavailable routing defaults to `docs`."
- Talk track: "The data path uses `sales_enriched`, validates one SQL statement, and caps returned rows at 200; RAG uses hybrid retrieval and the 1,200-character chunk configuration."
- Likely question: "Why default uncertain routing to documents?" Answer: "It reduces the chance of treating an unsupported document or outside-sales question as a sales metric."

**Evidence anchors:** `experienced/assistant.py:63-96`; `experienced/assistant.py:112-142`; `experienced/assistant.py:146-160`; `README.md:93-107`.

**Fallback:** Present the static Mermaid diagram and guard strip; no live route call is needed.

---

### Slide 3: A sales question becomes read-only SQL

**Goal:** The audience should see how a natural-language sales question becomes inspectable SQL, a table, and measurable latency.

**On-slide text:**
- Question: “What is the total amount sold across all years?”
- Show path · SQL · table · `elapsed_s`
- Read-only and bounded

**Visual:** Live Streamlit frame. Insert screenshot: "Streamlit UI - sales query" showing `Path: data`, generated SQL, a table containing `98205831.21`, and the `elapsed_s` caption. Color the SQL panel blue and place a red guardrail strip below labeled "Read-only · external access disabled · 200-row cap".

Footer: mini-map, blue path highlighted.

**Speaker notes:**
- Talk track: "The app routes this question to `ask_data()`, which uses four explicit question-to-SQL examples and a schema-aware prompt."
- Talk track: "The SQL guard rejects a response unless it begins with `SELECT` or `WITH` and contains no internal semicolon. It permits one corrected retry."
- Talk track: "Execution uses a fresh cursor, caps results at 200 rows, and reports elapsed time in the result dictionary and UI."
- Likely question: "Can the model execute arbitrary SQL?" Answer: "The connection is read-only with external access disabled, and text guardrails limit the response shape; however, the guard is syntax-based rather than a full SQL parser."

**Evidence anchors:** `experienced/assistant.py:24-39`; `experienced/assistant.py:99-128`; `experienced/app.py:29-42`; `experienced/eval_assistant.py:61-86`.

**Fallback:** Show the D1 saved CSV row with generated SQL and `elapsed_s=12.297`, labeled as a previously saved run.

---

### Slide 4: A document question gets a cited answer from the 10-K

**Goal:** The audience should see a successful document route from the 10-K while reserving R4's failure story for slide 5.

**On-slide text:**
- Question: “What were Oracle's total revenues in fiscal 2026?”
- Answer: $67,357 million
- Citation: `[10-K-FY2026#267]`

**Visual:** Live Streamlit frame. Insert screenshot: "Streamlit UI - 10-K revenue question" showing `Path: docs`, the $67,357 million answer, `[10-K-FY2026#267]`, and `elapsed_s`. Draw a green source arrow from the answer to the cited 10-K passage. Add a green badge: "Hybrid RAG · 1,200-character chunks".

Footer: mini-map, green path highlighted.

**Speaker notes:**
- Talk track: "This question asks what Oracle's total revenues were in fiscal 2026. The answer comes from the FY2026 10-K and includes the source ID `[10-K-FY2026#267]`."
- Talk track: "This is the second document source in the demo: the first document source is the SH README, while this slide demonstrates the 10-K."
- Talk track: "This run takes about 37 seconds locally."
- Presenter note (not spoken): confirm this question still returns $67,357 million with `[10-K-FY2026#267]` in a live rehearsal; otherwise use the fallback. Warm Ollama before presenting and keep the screenshot ready.
- Likely question: "Is the source citation proof of truth?" Answer: "It is citation and text evidence in this harness, but not independent semantic proof."

**Evidence anchors:** `eval/assistant_test_questions.csv:12-13`; `outputs/assistant_eval.csv:38-39`; `experienced/app.py:29-42`; `experienced/assistant.py:132-142`.

**Fallback:** Show the K1 saved row from `outputs/assistant_eval.csv`, including the passed status and saved `elapsed_s=36.697`.

---

### Slide 5: A failed answer is fixed with one focused retry

**Goal:** The audience should understand the R4 retrieval hit, generation refusal, narrow retry, and preserved fallback behavior.

**On-slide text:**
- Retrieved `SH-README#1`
- Initial failure: `NOT FOUND`
- Focused retry recovered 19c or higher + SQLcl

**Visual:** ONE four-step horizontal strip:

1. Green passage card: `SH-README#1`.
2. Amber failure card: `NOT FOUND`.
3. Amber-outlined retry card: "requirements may be on separate lines".
4. Green answer card: "Oracle Database 19c or higher + SQLcl · [SH-README#1]".

Connect the four cards with arrows `1→2→3→4`.

Footer: mini-map, green path highlighted.

**Speaker notes:**
- Talk track: "The historical hybrid/1,200 run had an evidence hit for `SH-README#1`, but generation returned `NOT FOUND`; retrieval and answer generation failed as separate stages."
- Talk track: "The assistant retries only this installation/database/version/tool pattern and accepts a nonempty answer that is not `NOT FOUND` or search-only."
- Talk track: "The root cause was not proven. The repository records prompt strictness, temperature, and context formatting as hypotheses, not proven causes from a controlled ablation."
- Likely question: "What happens if the retry also refuses?" Answer: "The original answer and original hits are preserved; the system does not invent a result or switch to web search."

**Evidence anchors:** `experienced/assistant.py:132-142`; `experienced/eval_rag.py:316-332`; `README.md:158-168`.

**Fallback:** Show the R4 historical report section and the four-step text strip, not a live rerun.

---

### Slide 6: Routing was the biggest fix, 8/15 to 15/15, and this is a regression baseline

**Goal:** The audience should see routing improvement across the three runs and understand the 15/15 result is a same-set regression check, not proof of generalization.

**On-slide text:**
- Initial: 8/15 correct · 8/15 routes
- Checkpoint: 14/15 correct · 15/15 routes
- Final: 15/15 correct · 15/15 routes

**Visual:** ONE grouped bar or two-line chart across three stages: "Initial run", "Routing/SQL checkpoint", "Document follow-up". Series: "Correct answers" and "Correct routes". Values: 8/15 and 8/15 initial; 14/15 and 15/15 checkpoint; 15/15 and 15/15 final. Use `#374151` for Correct answers and `#9CA3AF` for Correct routes. Mark the initial-run points with amber `#D97706`. Add a neutral dark-gray `#374151` callout at the Routing/SQL checkpoint: "Routing fixed: 8 → 15". Do not use blue or green. Add a compact subtitle: "Same 15 questions used for fixes".

**Speaker notes:**
- Talk track: "In the first run, all 8 data questions passed, but all 7 document/refusal questions were routed to `data`, which is why routing produced the largest jump."
- Talk track: "The routing/SQL checkpoint improved answer correctness to 14/15 and routing to 15/15. The final follow-up recovered R4 and retained the local X1 refusal."
- Likely question: "Why call this a regression baseline instead of a general evaluation?" Answer: "The same 15 questions informed and measured the fixes, so the run proves regression behavior but not independent generalization."

**Evidence anchors:** `eval/assistant_test_questions.csv:1-16`; `README.md:137-168`; `experienced/eval_assistant.py:38-103`.

**Fallback:** Show the saved evaluation table or CSV, not a rerun.

---

### Slide 7: Guardrails are enforced; independent proof is not yet complete

**Goal:** The audience should distinguish implemented guards from gaps that still require independent verification.

**On-slide text:**
- Enforced: no web fallback · read-only DuckDB · fictional-CEO refusal
- Not yet: independent semantic/citation-quality evaluation · web-search provider contract · SQL guard is syntax-based, not a full parser

**Visual:** ONE two-column table with exactly three items in each column:

Left column "Enforced": no web fallback (raises `ValueError`); read-only DuckDB with external access disabled; fictional-SH-CEO local refusal.

Right column "Not yet": independent semantic/citation-quality evaluation; web-search provider contract; SQL guard is syntax-based, not a full parser.

Use red `#DC2626` for the Enforced column and markers. Use amber `#D97706` for the Not yet column and markers. Keep path names neutral unless they are SQL/RAG process badges.

**Speaker notes:**
- Talk track: "The enforced side contains real behavior: fallback is blocked, the database is read-only, and X1 is refused locally."
- Talk track: "The SQL guard is syntax-based, not a full parser, so it does not prove semantic correctness."
- Talk track: "Independent semantic/citation evaluation and a complete web-provider contract remain future verification work."
- Likely question: "Could an accepted SQL answer still be wrong?" Answer: "Yes; read-only and syntax guards reduce risk but do not prove SQL semantics."

**Evidence anchors:** `experienced/assistant.py:99-128`; `experienced/assistant.py:146-160`; `README.md:137-153`.

**Fallback:** Show the README limitations and evaluation-caveat text, with no live run.

---

### Slide 8: Routing was the hard part, the baseline is measured, independent evaluation is next

**Goal:** The audience should leave with the routing lesson, the reproducible run sequence, and the next verification target.

**On-slide text:**
- Routing was the hard part
- The baseline is measured
- Independent evaluation is next

**Visual:** ONE horizontal command-card pipeline—"1. Loader", "2. 15-question evaluator", "3. Streamlit"—followed by a small neutral "Next verification" card. Use no blue or green on the command cards; reserve blue and green for SQL/RAG paths elsewhere.

**Speaker notes:**
- Talk track: "Run the loader only when `sh.duckdb` is missing, then run the 15-question evaluator once and start Streamlit."
- Talk track: "The local baseline is already measured; the next delivery should preserve it while adding independent route and semantic evidence tests."
- Talk track: "Before a web fallback exists, define the provider contract, auth, timeout, result mapping, and error handling and make fallback tests fail closed."
- Talk track: "The measured score is 15/15 overall and route accuracy rose from 8/15 to 15/15."
- Likely question: "How should we read the 15/15 result?" Answer: "As a same-set regression baseline for this repo, not proof of behavior on unseen questions."

**Evidence anchors:** `README.md:113-149`; `experienced/eval_assistant.py:38-103`; runtime anchor: `git log --oneline -5`; runtime anchor: `git status -s`.

**Fallback:** Show the README run block and 15/15 evaluation table from a static capture.

---

## Appendix

### README architecture, run steps, and evaluation-table reference

- Architecture: `README.md:79-109`
- Run steps: `README.md:113-135`
- Evaluation table and iteration history: `README.md:137-180`

### Guard order (detail)

```mermaid
flowchart TD
    A["ask(question, allow_web_fallback=False)"] --> B{"allow_web_fallback=true?"}
    B -->|Yes| C["Red guard: raise ValueError"]
    B -->|No| D["Start elapsed timer"]
    D --> E{"Fictional SH CEO?"}
    E -->|Yes| F["Red refusal: NOT FOUND / no sources"]
    E -->|No| G["route(question)"]
    G --> H["Deterministic document/sales rules"]
    H -->|matched| I["data or docs"]
    H -->|ambiguous| J["Ollama JSON: exactly data or docs"]
    J -->|valid| I
    J -->|invalid/unavailable| K["Default docs"]
    I --> L{"SQL or RAG?"}
    K --> L
    L -->|SQL| M["Blue: clean SQL + 200-row cap"]
    L -->|RAG| N["Green: hybrid retrieval + cited answer"]
```

- This full guard order is the detail behind slide 2:
  1. fallback guard,
  2. X1/local refusal,
  3. deterministic rules,
  4. Ollama JSON for ambiguity,
  5. `docs` default.
- SQL guards: single `SELECT` or `WITH`, no internal semicolon, one invalid-SQL retry, 200-row cap.
- RAG configuration: hybrid retrieval, 1,200-character chunks, 200-character overlap.

Evidence: `experienced/assistant.py:63-96`; `experienced/assistant.py:99-142`; `experienced/assistant.py:146-160`.

### R4 retrieval and grading audit

- Historical hybrid/1,200 run: `SH-README#1` was retrieved (`evidence_hit=True`) but the generated answer was `NOT FOUND`: `experienced/eval_rag.py:316-332`.
- R4 expected answer and citation: Oracle Database 19c or higher + SQLcl, `[SH-README#1]`: `README.md:137-149`; `eval/assistant_test_questions.csv:11-12`.
- The report states that strict prompt, temperature, and context formatting are hypotheses, not proven causes without controlled ablation: `experienced/eval_rag.py:326-332`.

### Comment-classification audit

- Invalid comment JSON receives one retry; after two invalid responses, the comment is left unlabelled: `experienced/classify_comments.py:47-73`.
- Missing label inputs preserve the previous comment section and add a stale-scores notice: `experienced/eval_rag.py:147-160`.
- Comment classification and hand-label scores are not independent validation: `experienced/EXPERIENCED_PROJECT_GUIDE.md:797-821`.

### Git state (as of this audit)

- `git log --oneline -5`: `ab4d32b`, `f55dae6`, `b19b319`, `df9f5dc`, `ddcc40d`.
- `git status -s`: `?? Oracle_AI_Bootcamp_Kit/deck/`; `?? Oracle_AI_Bootcamp_Kit/experienced/EXPERIENCED_DECK_SKELETON.md`.
- No existing files were modified as part of this deck revision.
- `ab4d32b` is the latest commit and describes the experienced project-guide commit.

---

## Fact sheet

| Fact | Value | Source |
|---|---|---|
| Overall assistant score | 15/15 | `README.md:137-149`; `experienced/eval_assistant.py:96-103` |
| Route accuracy | 15/15 | `README.md:137-149`; `experienced/eval_assistant.py:96-103` |
| Assistant test split | 8 data / 6 document / 1 refusal | `eval/assistant_test_questions.csv:1-16`; `README.md:137-149` |
| Iteration history | 8/15 initial; 14/15 second; 15/15 final | `README.md:158-168` |
| Initial correct routes | 8/15 | `README.md:158-168` |
| Routing/SQL checkpoint routes | 15/15 | `README.md:162-165` |
| Routing/SQL checkpoint score | 14/15 | `README.md:162-165` |
| Final routes | 15/15 | `README.md:166-168` |
| Same-set baseline caveat | 15 questions informed and measured the fixes | `README.md:158-168`; `experienced/eval_assistant.py:38-103` |
| App question-box label | "Ask about 2019-2022 sales or the Oracle documents" | `experienced/app.py:29` |
| Sales demo question | What is the total amount sold across all years? | `eval/assistant_test_questions.csv:2-3` |
| D1 saved SQL total | 98205831.21 | `outputs/assistant_eval.csv:2`; `eval/assistant_test_questions.csv:2-3` |
| D1 saved elapsed_s | 12.297 seconds | `outputs/assistant_eval.csv:2` |
| 10-K demo question | What were Oracle's total revenues in fiscal 2026? | `eval/assistant_test_questions.csv:12-13` |
| K1 saved answer | $67,357 million | `outputs/assistant_eval.csv:38` |
| K1 saved citation | `[10-K-FY2026#267]` | `outputs/assistant_eval.csv:38` |
| K1 saved elapsed_s | 36.697 seconds | `outputs/assistant_eval.csv:39` |
| R4 expected answer | Oracle Database 19c or higher + SQLcl | `README.md:148-149`; `eval/assistant_test_questions.csv:11-12` |
| R4 citation | `[SH-README#1]` | `README.md:148-149`; `experienced/eval_rag.py:316-332` |
| R4 historical result | Retrieved evidence hit, then `NOT FOUND` | `experienced/eval_rag.py:316-332` |
| X1 expected result | `NOT FOUND` | `eval/assistant_test_questions.csv:15-16`; `experienced/assistant.py:153-156` |
| Fallback guard | `allow_web_fallback=True` raises `ValueError` | `experienced/assistant.py:146-148` |
| Routing model behavior | Deterministic rules first; Ollama JSON for ambiguity; invalid/unavailable route defaults to docs | `experienced/assistant.py:63-96` |
| SQL result cap | 200 rows | `experienced/assistant.py:112-128` |
| SQL guard | `SELECT` or `WITH` prefix and no internal semicolon | `experienced/assistant.py:99-105` |
| SQL retry limit | One corrected retry | `experienced/assistant.py:112-119` |
| DuckDB read-only setting | `read_only=True` | `experienced/assistant.py:8-10` |
| DuckDB external-access setting | `enable_external_access=False` | `experienced/assistant.py:8-10` |
| R4 retry condition | Exact install/database/version/tool pattern | `experienced/assistant.py:132-142` |
| R4 retry preservation | Preserve original answer/hits if retry fails or is search-only | `experienced/assistant.py:132-142` |
| RAG fallback guard | Keep original refusal if R4 retry does not qualify | `experienced/assistant.py:132-142` |
| Grading method | Case-insensitive substrings; exact refusal | `experienced/eval_assistant.py:23-25`; `experienced/eval_assistant.py:96-103` |
| Comment carry-forward | Missing inputs preserve the prior comment section and mark scores stale | `experienced/eval_rag.py:147-160` |
| Comment invalid-response behavior | One retry, then leave comment unlabelled | `experienced/classify_comments.py:47-73` |
| Latest commit at audit | `ab4d32b` | `git log --oneline -5` |
| Latest five commits at audit | `ab4d32b`, `f55dae6`, `b19b319`, `df9f5dc`, `ddcc40d` | `git log --oneline -5` |
| Current Git status | `?? deck/` and `?? experienced/EXPERIENCED_DECK_SKELETON.md` under the kit | `git status -s` |
