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

**Evidence anchors:** `experienced/app.py:27-42`; `experienced/assistant.py:134-145`; `README.md:139-153`.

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

Place a thin red strip above the router: "Local guard: no web fallback". Grounded refusal occurs in the document path. Use blue `#2563EB` only on `S` and `D`, green `#16A34A` only on `G`, and neutral `#374151` for the router and central labels.

**Speaker notes:**
- Talk track: "The visible hard problem is not the SQL or RAG implementation alone. It is choosing which implementation receives the question."
- Talk track: "Before routing, the fallback guard blocks external fallback; unsupported document questions are refused only through normal grounding, not a CEO keyword rule."
- Talk track: "Routing uses deterministic document/sales rules first. Ambiguous cases ask Ollama for exactly `data` or `docs`; invalid or unavailable routing defaults to `docs`."
- Talk track: "The data path uses `sales_enriched`, validates one SQL statement, and caps returned rows at 200; RAG uses hybrid retrieval and the 1,200-character chunk configuration."
- Likely question: "Why default uncertain routing to documents?" Answer: "It reduces the chance of treating an unsupported document or outside-sales question as a sales metric."

**Evidence anchors:** `experienced/assistant.py:62-97`; `experienced/assistant.py:110-145`; `README.md:93-108`.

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
- Talk track: "The saved sales run took about 11 seconds; the 10-K example takes about 40 seconds locally."
- Likely question: "Can the model execute arbitrary SQL?" Answer: "The connection is read-only with external access disabled, and text guardrails limit the response shape; however, the guard is syntax-based rather than a full SQL parser."

**Evidence anchors:** `experienced/assistant.py:23-38`; `experienced/assistant.py:100-127`; `experienced/app.py:29-42`; `experienced/eval_assistant.py:61-80`.

**Fallback:** Show the D1 saved CSV row with generated SQL and `elapsed_s=11.104`, labeled as a saved run.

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
- Talk track: "The 10-K example takes about 40 seconds locally; timings vary."
- Presenter note (not spoken): the latest saved K1 took 38.875 seconds and X1 took 29.073 seconds; the preceding run took 35.481 and 45.959 seconds. Confirm K1 still returns $67,357 million with `[10-K-FY2026#267]` in a live rehearsal; otherwise use the fallback. Warm Ollama and keep saved screenshots ready.
- Likely question: "Is the source citation proof of truth?" Answer: "It is citation and text evidence in this harness, but not independent semantic proof."

**Evidence anchors:** `eval/assistant_test_questions.csv:12`; `outputs/assistant_eval.csv:38-39`; `outputs/assistant_eval.csv:46-47`; `experienced/app.py:29-42`.

**Fallback:** Show the K1 saved row from `outputs/assistant_eval.csv`, including the passed status and saved `elapsed_s=38.875`.

---

### Slide 5: R4 refused despite correct evidence; a stricter grounding prompt likely fixed it

**Goal:** Contrast the historical R4 refusal with the cited answer and explain the final-refusal rule without claiming proven causation.

**On-slide text:**
- Historical R4: evidence, then refusal
- Stricter grounding may have helped
- `NOT FOUND` is final

**Visual:** ONE four-step strip: green retrieval hit `SH-README#1` → amber `NOT FOUND` (historical run) → neutral "stricter grounding instruction" → green cited answer "Oracle Database 19c or higher + SQLcl · [SH-README#1]" (historical new-prompt run). Label it as a comparison, not a proven causal sequence.

Footer: mini-map, green path highlighted.

**Speaker notes:**
- Talk track: "The historical hybrid/1,200 run retrieved `SH-README#1`, but generation returned `NOT FOUND`; retrieval succeeded while the answer refused."
- Talk track: "The historical A and B new-prompt runs passed R4 with and without retry; C with the old prompt failed despite an accepted incomplete retry. One run per variant suggests, but does not prove, a prompt contribution."
- Likely question: "Does the system retry when it says NOT FOUND?" Answer: "No. A NOT FOUND is final; the course rule is to refuse when unsure. An earlier retry added nothing measurable and was removed."

**Evidence anchors:** `experienced/assistant.py:130-145`; `experienced/eval_rag.py:316-332`; `experienced/TARGETED_PATCHES_HISTORY.md:223-244`.

**Fallback:** Show the R4 historical report section and the four-step text strip, not a live rerun.

---

### Slide 6: Historical routing improved from 8/15 to 15/15; patches-removed results are separate

**Goal:** The audience should see routing improvement across the three runs and understand the 15/15 result is a same-set regression check, not proof of generalization.

**On-slide text:**
- Initial: 8/15 correct · 8/15 routes
- Checkpoint: 14/15 correct · 15/15 routes
- Final (with patches): 15/15 correct · 15/15 routes

**Visual:** ONE grouped bar or two-line chart across three historical stages: "Initial run", "Routing/SQL checkpoint", "Document follow-up". Series: "Correct answers" and "Correct routes". Values: 8/15 and 8/15 initial; 14/15 and 15/15 checkpoint; 15/15 and 15/15 follow-up. Use `#374151` for Correct answers and `#9CA3AF` for Correct routes. Mark the initial-run points with amber `#D97706`. Add a neutral dark-gray `#374151` callout at the Routing/SQL checkpoint: "Routing fixed: 8 → 15". Do not use blue or green. Add a compact subtitle: "Same 15 questions used for fixes", plus a side card: "Patches removed: dev 15/15 · held-out 11/12 (11 full, 1 partial) · 12/12 routes."

**Speaker notes:**
- Talk track: "In the first run, all 8 data questions passed, but all 7 document/refusal questions were routed to `data`, which is why routing produced the largest jump."
- Talk track: "The routing/SQL checkpoint improved answer correctness to 14/15 and routing to 15/15. The final follow-up recovered R4 and X1 was refused with the two targeted patches, since removed."
- Talk track: "The final no-refusal-retry dev run scored 15/15; the held-out run scored 11/12 with 12/12 routes. Its prior manual review remains 11 full and 1 partial because answers did not change. The held-out questions were written by the same agent as the changes, and grading uses substrings. Dev prompt examples include exact or near-exact dev questions."
- Likely question: "Why call this a regression baseline instead of a general evaluation?" Answer: "The same 15 questions informed and measured the fixes, so the run proves regression behavior but not independent generalization."

**Evidence anchors:** `eval/assistant_test_questions.csv:1-16`; `README.md:140-180`; `experienced/TARGETED_PATCHES_HISTORY.md:171-183`.

**Fallback:** Show the saved evaluation table or CSV, not a rerun.

---

### Slide 7: Guardrails are enforced; independent proof is not yet complete

**Goal:** The audience should distinguish implemented guards from gaps that still require independent verification.

**On-slide text:**
- Enforced: no web fallback · read-only DuckDB · citation/number checks
- Not yet: independent semantic evaluation · small agent-written held-out set graded by substrings · web-search provider contract

**Visual:** ONE two-column table with exactly three items in each column:

Left column "Enforced": no web fallback (raises `ValueError`); read-only DuckDB with external access disabled; citation-ID and number checks.

Right column "Not yet": independent semantic evaluation; small agent-written held-out set graded by substrings; web-search provider contract.

Use red `#DC2626` for the Enforced column and markers. Use amber `#D97706` for the Not yet column and markers. Keep path names neutral unless they are SQL/RAG process badges.

**Speaker notes:**
- Talk track: "Fallback is blocked, the database is read-only, and citation IDs and numbers are checked. Grounded refusal is model-dependent, not a guaranteed CEO policy."
- Talk track: "The SQL guard is syntax-based, not a full parser, so it does not prove semantic correctness."
- Talk track: "Independent semantic/citation evaluation and a complete web-provider contract remain future verification work; the small held-out set was written by the code-changing agent."
- Likely question: "Could an accepted SQL answer still be wrong?" Answer: "Yes; read-only and syntax guards reduce risk but do not prove SQL semantics."

**Evidence anchors:** `experienced/assistant.py:18-19`; `experienced/assistant.py:100-127`; `experienced/assistant.py:134-136`; `experienced/rag.py:225-262`; `experienced/TARGETED_PATCHES_HISTORY.md:183`.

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
- Talk track: "15/15 on the dev set, 11/12 on held-out. Route accuracy rose from 8/15 to 15/15."
- Likely question: "How should we read the 15/15 result?" Answer: "As a same-set regression baseline for this repo, not proof of behavior on unseen questions."

**Evidence anchors:** `README.md:112-153`; `experienced/eval_assistant.py:38-111`; runtime anchor: `git log --oneline -5`; runtime anchor: `git status -s`.

**Fallback:** Show the README run block and 15/15 evaluation table from a static capture.

---

## Appendix

### README architecture, run steps, and evaluation-table reference

- Architecture: `README.md:79-109`
- Run steps: `README.md:112-135`
- Evaluation table and iteration history: `README.md:141-180`

### Guard order (detail)

```mermaid
flowchart TD
    A["ask(question, allow_web_fallback=False)"] --> B{"allow_web_fallback=true?"}
    B -->|Yes| C["Red guard: raise ValueError"]
    B -->|No| D["Start elapsed timer"]
    D --> G["route(question)"]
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
  2. deterministic routing rules,
  3. Ollama JSON for ambiguity,
  4. `docs` default for invalid or unavailable routing,
  5. dispatch into SQL or RAG.
- SQL guards: single `SELECT` or `WITH`, no internal semicolon, one invalid-SQL retry, 200-row cap.
- RAG configuration: hybrid retrieval, 1,200-character chunks, 200-character overlap.

Evidence: `experienced/assistant.py:62-97`; `experienced/assistant.py:100-145`.

### R4 retrieval and grading audit

- Historical hybrid/1,200 run: `SH-README#1` was retrieved (`evidence_hit=True`) but the generated answer was `NOT FOUND`: `outputs/rag_eval.csv:79`.
- R4 expected answer and citation: Oracle Database 19c or higher + SQLcl, `[SH-README#1]`: `README.md:151`; `eval/assistant_test_questions.csv:11`.
- The report states that strict prompt, temperature, and context formatting are hypotheses, not proven causes without controlled ablation: `experienced/eval_rag.py:326-332`.
- Current behavior: `NOT FOUND` is final and retains its retrieved hits; a separate correction is limited to invalid citations or numbers and does not retry output containing `NOT FOUND`.
- In the historical new-prompt dev run R4 passed without retry; with the old prompt it failed despite an accepted retry that omitted SQLcl. One run per variant does not prove causation.

### Historical dev ablation

| Variant | Score | Routes | R4 | X1 | Retries attempted / accepted |
|---|---:|---:|---|---|---|
| New prompt + retry | 15/15 | 15/15 | pass, none | pass, rejected | 1 / 0 |
| New prompt, no retry | 15/15 | 15/15 | pass | pass | 0 / 0 |
| Old prompt + retry | 14/15 | 15/15 | fail, accepted | pass, rejected | 2 / 1 |

Source and run commands: `experienced/TARGETED_PATCHES_HISTORY.md`.

### Comment-classification audit

- Invalid comment JSON receives one retry; after two invalid responses, the comment is left unlabelled: `experienced/classify_comments.py:57-96`.
- Missing label inputs preserve the previous comment section and add a stale-scores notice: `experienced/eval_rag.py:147-160`.
- Comment classification and hand-label scores are not independent validation: `experienced/EXPERIENCED_PROJECT_GUIDE.md:355-362`.

### Git state (as of this audit)

- `git log --oneline -5`: `b2a20d9`, `ab4d32b`, `f55dae6`, `b19b319`, `df9f5dc`.
- `git status -s`: modified README, course rubric, deck, Day 4 log, experienced guide/assistant/evaluator/rag, and solution assistant/evaluator/rag; plus untracked held-out CSV, patches-history report, and retry test.
- Working tree is uncommitted; output CSVs are mostly ignored.
- `b2a20d9` is the latest commit and describes the Experienced demo deck markdown.

---

## Fact sheet

| Fact | Value | Source |
|---|---|---|
| Overall assistant score | 15/15 | `README.md:148`; `outputs/assistant_eval.csv` |
| Route accuracy | 15/15 | `README.md:149`; `outputs/assistant_eval.csv` |
| Assistant test split | 8 data / 6 document / 1 refusal | `eval/assistant_test_questions.csv:1-16`; `README.md:142-144` |
| Iteration history | 8/15 initial; 14/15 second; 15/15 final | `README.md:164-180` |
| Initial correct routes | 8/15 | `README.md:164` |
| Routing/SQL checkpoint routes | 15/15 | `README.md:168` |
| Routing/SQL checkpoint score | 14/15 | `README.md:168` |
| Final routes | 15/15 | `README.md:180` |
| Same-set baseline caveat | 15 questions informed and measured the fixes | `README.md:160-180`; `experienced/eval_assistant.py:38-108` |
| App question-box label | "Ask about 2019-2022 sales or the Oracle documents" | `experienced/app.py:29` |
| Sales demo question | What is the total amount sold across all years? | `eval/assistant_test_questions.csv:2-3` |
| D1 saved SQL total | 98205831.21 | `outputs/assistant_eval.csv:2`; `eval/assistant_test_questions.csv:2-3` |
| D1 saved elapsed_s | 11.104 seconds | `outputs/assistant_eval.csv` (D1) |
| 10-K demo question | What were Oracle's total revenues in fiscal 2026? | `eval/assistant_test_questions.csv:12-13` |
| K1 saved answer | $67,357 million | `outputs/assistant_eval.csv:38` |
| K1 saved citation | `[10-K-FY2026#267]` | `outputs/assistant_eval.csv:38` |
| K1 / X1 latest elapsed_s | 38.875 / 29.073 seconds | `outputs/assistant_eval.csv` (K1, X1) |
| K1 / X1 preceding elapsed_s | 35.481 / 45.959 seconds | `outputs/assistant_eval_PREV_with_retry.csv` (K1, X1) |
| R4 expected answer | Oracle Database 19c or higher + SQLcl | `README.md:151`; `eval/assistant_test_questions.csv:11` |
| R4 citation | `[SH-README#1]` | `README.md:151`; `outputs/rag_eval.csv:79` |
| R4 historical result | Retrieved evidence hit, then `NOT FOUND` | `outputs/rag_eval.csv:79` |
| X1 expected result | `NOT FOUND` through normal RAG grounding | `eval/assistant_test_questions.csv:16`; `experienced/assistant.py:134-145` |
| Fallback guard | `allow_web_fallback=True` raises `ValueError` | `experienced/assistant.py:134-136` |
| Routing model behavior | Deterministic rules first; Ollama JSON for ambiguity; invalid/unavailable route defaults to docs | `experienced/assistant.py:63-96` |
| SQL result cap | 200 rows | `experienced/assistant.py:112-128` |
| SQL guard | `SELECT` or `WITH` prefix and no internal semicolon | `experienced/assistant.py:99-105` |
| SQL retry limit | One corrected retry | `experienced/assistant.py:112-119` |
| DuckDB read-only setting | `read_only=True` | `experienced/assistant.py:18-19` |
| DuckDB external-access setting | `enable_external_access=False` | `experienced/assistant.py:18-19` |
| Document refusal | `NOT FOUND` is final and keeps retrieved hits | `experienced/assistant.py:130-145`; `experienced/rag.py:225-260` |
| Citation/number correction | Invalid citations or unsupported numbers only; never on output containing `NOT FOUND` | `experienced/rag.py:225-260` |
| Held-out automatic score | 11/12 for new and old-patched | `outputs/assistant_heldout_eval.csv`; `outputs/assistant_heldout_eval_OLD_PATCHED.csv` |
| Held-out final routes | 12/12 | `outputs/assistant_heldout_eval.csv` |
| Held-out manual review | 11 full yes + 1 partial | `outputs/assistant_heldout_manual_review.csv` |
| Historical ablation and retry counts | A 15/15, 1/0; B 15/15, 0/0; C 14/15, 2/1; held-out 3/0 attempted/accepted | `experienced/TARGETED_PATCHES_HISTORY.md` |
| Held-out caveat | Same agent authored questions and code changes; substring grading | `experienced/TARGETED_PATCHES_HISTORY.md` |
| Grading method | Case-insensitive substrings; exact refusal | `experienced/eval_assistant.py:23-26`; `experienced/eval_assistant.py:106` |
| Comment carry-forward | Missing inputs preserve the prior comment section and mark scores stale | `experienced/eval_rag.py:147-160` |
| Comment invalid-response behavior | One retry, then leave comment unlabelled | `experienced/classify_comments.py:57-96` |
| Latest commit at audit | `b2a20d9` | `git log --oneline -5` |
| Latest five commits at audit | `b2a20d9`, `ab4d32b`, `f55dae6`, `b19b319`, `df9f5dc` | `git log --oneline -5` |
| Current Git status | README/course/deck/docs/experienced/solution files modified; held-out CSV, patches-history report, and retry test untracked | `git status -s` |
