# Demo deck: Experienced-track assistant (27-slide working deck)

Source of truth for the deck. `deck/build_deck.py` builds `deck/demo_deck.pptx` from the slide text and notes below. Keep the on-slide text and notes in sync with the builder.

Audience: business reviewers and technical evaluators. Each slide states the business point in plain words on the slide; the technical detail (file and line anchors, numbers) is in the speaker notes.

## Visual theme

- Source file: `Oracle_AI_Data_Docs_Bootcamp.html` (dark theme). Token table and font substitutions: [THEME.md](./THEME.md).
- Fonts: Segoe UI Semibold for titles, Segoe UI for body, Consolas for code. Segoe UI is the substitution for Inter, which is not installed.
- Reserved semantic colors (paths and status only, do not reuse for decoration):
  - SQL path blue `#2563EB`
  - RAG path green `#16A34A`
  - Red `#DC2626`: guardrails working as designed
  - Amber `#D97706`: failure or not yet complete
  - Neutrals `#374151` and `#9CA3AF`
- Mini-map footer on slides 2, 3 and 4: "Router | SQL path | RAG path", active path filled (blue on 3, green on 4), inactive gray outline.
- Screenshot placeholders on slides 3 and 4 are dashed rectangles, labeled exactly as given, sized for a 16:9-ish screenshot.
- Rebuild: `D:\Anaconda\python.exe deck\build_deck.py` from the kit root. It writes `deck/demo_deck.pptx`. Close PowerPoint first if a `~$demo_deck.pptx` lock file exists.

## Slide-by-slide

### Slide 1 · Cover (dark)

- Title: "Ask once. Get the right answer, with proof."
- Sub: "A local AI assistant that answers sales questions from data and company questions from documents, and shows its evidence every time."
- Line: "918,843 sales rows · 2 documents"
- Pills: "Sales numbers → SQL" (blue border), "Documents → cited answers" (green border)
- Footer: "Presented by the AI Data Analyst · Oracle Sales History bootcamp capstone, Experienced track"

**Notes**

- Talk track: I am the AI Data Analyst for this capstone. I answer sales questions from the Oracle sales data and company questions from documents, and I show the evidence for each answer. The data side is 918,843 sales rows; the document side is 2 documents: the SH schema README and Oracle's FY2026 10-K. The router picks the SQL or the document path before any answer is written (`experienced/assistant.py:62`).
- Likely question: Does the assistant search the internet? No. There is no web fallback: a web request raises ValueError (`experienced/assistant.py:135-136`).
- Fallback: present from the slides and the saved `outputs/assistant_eval.csv` rows.

### Slide 2 · Router: choosing the path is the hard part

- Title: "Choosing the right path is the hard part, so a router decides first"
- On-slide: "Local guard runs first: no web fallback. Unsupported document questions are refused by grounding."
- Visual: native diagram. Question → Router (dark) → SQL branch (blue: "Question → SQL", "sales numbers" → "DuckDB", "read-only") and RAG branch (green: "Hybrid retrieval → cited answer", "documents") → "Answer + evidence + elapsed_s". Red-outlined guard strip above the router. Amber callout: "In the first run, all 7 document questions were sent to SQL. Fixing that was the biggest gain."
- Mini-map: Router active.

**Notes**

- Talk track: Every question goes through the router first. It decides whether this is a sales number, which goes to SQL, or a document question, which goes to hybrid retrieval, so the wrong engine is never asked. The router output must be a valid route object (`experienced/assistant.py:94`), and the local guard refuses any web path before either engine runs (`experienced/assistant.py:135-136`).
- Likely question: What happens when the router is wrong? That is what the first run showed: all 7 document questions went to SQL. The routing checkpoint went from 8/15 to 15/15 routes (`README.md:164-168`); slide 6 shows the chart.
- Fallback: show the route results in `README.md:164-180` rather than a live router call.

### Slide 3 · Sales question → read-only SQL

- Title: "A sales question becomes read-only SQL you can inspect"
- Left card: Question "What is the total amount sold across all years?"; Answer "$98,205,831.21"; "Saved run: about 11 seconds".
- Right: placeholder "Insert screenshot: Streamlit UI – sales query" (note: Path: data, SQL, result table, elapsed_s).
- Red strip: "Read-only · external access disabled · 200-row cap".
- Mini-map: SQL path active (blue).

**Notes**

- Talk track: I turn a plain sales question into one read-only SQL query, and I show you the SQL, the rows and the time it took. The saved D1 run totals all years to $98,205,831.21 in 11.104 seconds (`outputs/assistant_eval.csv`, row D1); the slide says about 11 seconds.
- Enforced list (in code):
  - Read-only DuckDB, with external access disabled and the configuration locked (`experienced/assistant.py:18-19`).
  - One SELECT or WITH statement only (`experienced/assistant.py:100-107`).
  - 200-row cap on results (`experienced/assistant.py:121`).
- Likely question: Can it change the data? No. The connection is opened read-only with external access disabled (`experienced/assistant.py:18-19`).
- Fallback: if the live app fails, show the saved D1 row in `outputs/assistant_eval.csv` and the SQL card. The app caption reads "Path: ... | Time: ... s" (`experienced/app.py:37`); the timing field is `elapsed_s` (`experienced/assistant.py:144`).

### Slide 4 · Document question → cited 10-K answer

- Title: "A document question gets a cited answer from the 10-K"
- Left card: Question "What were Oracle's total revenues in fiscal 2026?"; Answer "$67,357 million"; "Source ID [10-K-FY2026#267] · about 39 seconds locally".
- Right: placeholder "Insert screenshot: Streamlit UI – 10-K revenue question".
- Green badge: "Hybrid RAG · 1,200-character chunks".
- Mini-map: RAG path active (green).

**Notes**

- Talk track: For a company question I search the Oracle 10-K and return a cited answer. For fiscal 2026 revenues, the answer is $67,357 million, cited as [10-K-FY2026#267]. The saved K1 run took 38.875 seconds locally (`outputs/assistant_eval.csv`, row K1), which the slide rounds to about 39. The answer uses hybrid retrieval with 1,200-character chunks (`experienced/assistant.py:130-131`; `experienced/rag.py:57`). The overlap defaults to size divided by 6, which is 200 (`experienced/rag.py:89`).
- Guardrails on this path:
  - No web fallback: a web request raises ValueError (`experienced/assistant.py:135-136`).
  - Citation and number correction: the correction prompt is at `experienced/rag.py:254`; an answer that is not an exact match raises ValueError (`experienced/rag.py:230-231`).
  - NOT FOUND is final: the model must reply NOT FOUND (`experienced/rag.py:228-229`), and the assistant does not retry it (`README.md:205`).
- Likely question: What if the document does not contain the answer? The assistant returns NOT FOUND and does not retry it. The retry experiment is on slide 7.
- Fallback: show the saved K1 row in `outputs/assistant_eval.csv` and the 10-K screenshot placeholder, not a live rerun.

### Slide 5 · Two test-shaped patches removed

- Title: "Two test-shaped patches removed"
- Card R4: "R4 · retry gate removed". Retry gate for install, database, version and tool questions. Replaced by a stricter general grounding prompt: "NOT FOUND is final".
- Card X1: "X1 · keyword refusal removed". Fictional + SH + CEO keyword refusal, removed. X1 is now refused through normal RAG grounding.
- Result strip: "Result: dev 15/15 · held-out 11/12 (11 full, 1 partial) · routes 12/12"

**Notes**

- Talk track: Two patches were written to pass specific test questions, which is the wrong reason to add a rule. Both are gone now. R4 had a retry gate for install, database, version and tool questions; it was replaced by a stricter general grounding prompt, and NOT FOUND is final. X1 had a keyword refusal for fictional, SH and CEO wording; it was removed, and X1 is now refused through the normal RAG grounding. The result is dev 15/15, held-out 11/12 (11 full, 1 partial) and routes 12/12 (`experienced/TARGETED_PATCHES_HISTORY.md`, R4 and X1 sections).
- Why they were wrong: each rule was written against a known test, so it would not generalize. The removal is the honest version.
- Ablation, one run per configuration (`experienced/TARGETED_PATCHES_HISTORY.md:171-182` and `:223-232`):
  - A: new prompt + retry: dev 15/15, 1 retry attempted, 0 accepted.
  - B: new prompt, no retry (shipped): dev 15/15.
  - C: old prompt + retry: dev 14/15, with R4 failing.
  - A stricter grounding prompt likely fixed R4. That is a comparison, one run per configuration, not a proven cause.
- Likely question: Why did you remove the retry? It was tested and did not change any answer: 9 retries attempted, 0 accepted (slide 7).
- Fallback: read the R4 and X1 sections of `experienced/TARGETED_PATCHES_HISTORY.md` instead of a live rerun.

### Slide 6 · Routing: the biggest fix, measured on the same 15 questions

- Title: "Routing was the biggest fix: 8/15 to 15/15, measured on the same 15 questions"
- Native clustered column chart. Categories: "Initial run", "Routing/SQL checkpoint", "Document follow-up (with patches)". Series "Correct answers" 8, 14, 15 (`#374151`) and "Correct routes" 8, 15, 15 (`#9CA3AF`). Value axis 0-15, data labels on. The two initial-run bars are amber (`#D97706`, `#F3C98B`).
- Dark callout at the checkpoint: "Routing fixed: 8 → 15".
- Side card "Patches removed": "dev 15/15 · held-out 11/12 (11 full, 1 partial) · 12/12 routes".
- Side card "Same 15 questions guided the fixes": "A regression baseline, not proof of generalization. Held-out set: small, agent-written, substring-graded."
- Mini-map: none (footer is on slides 2-4 only).

**Notes**

- Talk track: Routing was the biggest lever. On the same 15 questions, correct answers went from 8 to 14 at the routing checkpoint, and correct routes went from 8 to 15. The final result is 15 of 15 on dev, with the two targeted patches since removed (slide 5), and 11 of 12 on the held-out set. The chart values come from the README iteration history (`README.md:164-168`).
- Likely question: Does 15/15 prove it generalizes? No. The same 15 questions guided the fixes, so this is a regression baseline. The held-out set is small, agent-written and graded by substrings (`experienced/eval_assistant.py:23-26` and `:106`).
- Fallback: show the chart and the README iteration table at `README.md:164-180`, and the saved `outputs/assistant_heldout_eval.csv`.

### Slide 7 · Retry vs no retry

- Title: "Retry vs no retry: nine retries attempted, none accepted"
- Table (measured cells only; unmeasured cells say "not measured separately"):

| Configuration | Dev (15) | Held-out (12) | User (5) |
|---|---|---|---|
| A · New prompt + retry | 15/15 | not measured separately | not measured separately |
| B · New prompt, no retry (shipped) | 15/15 | not measured separately | not measured separately |
| C · Old prompt + retry | 14/15 (R4 fails) | not measured separately | not measured separately |
| Shipped prompt, retry on (temp copy) | 15/15 | 11/12 | 2/5 |
| Shipped prompt, retry off | 15/15 | 11/12 | 2/5 |

- Decision line: "9 retries attempted, 0 accepted, no answer changed. Mean elapsed rose 0.7 s (dev), 4.0 s (held-out), 13.3 s (user). Retry stays off."

**Notes**

- Talk track: The retry was tested as a temporary variant and left off. Nine retries were attempted across the three sets and none was accepted: no answer changed, no fabrication was observed, and the assistant still refuses with NOT FOUND. The retry cost time. The measured mean elapsed time rose by 0.7 s on dev, 4.0 s on held-out and 13.3 s on the user set (`README.md:182-190`). The only per-question retry pair on dev is X1, which took about 44 s more with the retry (`outputs/ablation_dev_B_no_retry.csv` and `outputs/ablation_retry_dev.csv`).
- The table shows only measured cells. "Not measured separately" means the run was not recorded per configuration, so no number is implied.
- Pre-stated rule: the Day 3 rule was "NOT FOUND when unsure" (`experienced/TARGETED_PATCHES_HISTORY.md:225`). The pre-stated retry rule failed on clause (a), so the retry was not kept. The retry variant was tested on a temp copy outside the repo; the shipped code was not changed.
- Likely question: Does the system retry on NOT FOUND? No. The retry was tested and not shipped, so NOT FOUND is final (`README.md:205`).
- Fallback: show the ablation rows in `experienced/TARGETED_PATCHES_HISTORY.md:267-288` and the CSVs in `outputs/ablation_*.csv`.

### Slide 8 · Independent check: 5 questions I wrote

- Title: "Independent check: 5 questions I wrote"
- Table (5 rows):

| Question (short) | Recorded (2/5) | Reviewed reading |
|---|---|---|
| U1 · Capex guidance trend | Pass | Retrieval miss; expected answer partly wrong |
| U2 · SH schema limits | Fail | Defensible refusal; expected answer too strict |
| U3 · RPO vs revenue | Fail | Genuine miss; evidence split across chunks |
| U4 · SH on cloud as-is | Fail | Correct refusal (premise absent) |
| U5 · Credit facility date | Pass | Correct refusal |

- Amber strip: "Not yet: multi-passage retrieval recall · all-or-nothing refusal · independent semantic grading"
- Closing line: "Routing was the hard part; the baseline is measured; independent evaluation is the next step."

**Notes**

- Talk track: I wrote five questions myself, from the source text, and ran them once before any tuning. The recorded result is 2 of 5. On review, the picture is more specific: U1 and U3 are misses, U2, U4 and U5 are refusals that hold up. The reviewed classification is "agent-classified from source search; spot-check the cited passages" (`eval/assistant_user_questions_REVIEW.md`).
- Source passages and chunk IDs (`eval/assistant_user_verify.md`):
  - U1: the 10-K has historical capex and a qualitative statement that the upward trend continues, but no numeric future-year guidance. Retrieval missed those chunks (#240, #241). The recorded expected NOT FOUND was partly wrong.
  - U2: the README has no limitations section, so the refusal is defensible; the expected answer is too strict.
  - U3: RPO evidence was retrieved (#241, #292, #291), but the revenue figure in #267 and #204 was outside the top five, so the assistant refused instead of giving the supported part. The grader also needs the literal "12%", while the source text has "12 %".
  - U4 and U5: correct refusals (premise absent in the source).
- Not yet: multi-passage retrieval recall, all-or-nothing refusal, and independent semantic grading. No fabricated answers were observed in these runs; do not call the system hallucination-free.
- Likely question: Why only 5 independent questions? They were written by the agent and run once, so this is a small check. It is a next step, not a finished evaluation.
- Fallback: show `eval/assistant_user_questions_REVIEW.md` and `outputs/assistant_user_eval.csv`.

## Appended working slides

These slides are candidates, not an additional 7-minute script. Slides 1–8 remain unchanged. The on-slide words and the full talk track, sources, likely question and fallback are also embedded in the presentation's editable shapes and speaker notes.

### Slide 9 · Leadership needed a sales review and an assistant by Friday
**Part A1 / FINAL-CUT PRIORITY: Keep.** Visual: cards “Sales review — Explain sales and profit across 2019–2022.” and “Assistant — Answers with evidence; aim for no invented facts.” Strip: “918,843 sales rows · 55,500 customers · four channels with sales.”

**Notes:** This is the fictional Oracle Sales History sample; Catalog is a fifth channel with no recorded sales. The brief sets no invented facts as a goal; evidence and refusals do not establish that the assistant can never invent a fact. Sources: `course/01_Project_Brief.md:3-16`, `README.md:20`, `outputs/analysis/09_dq08_channels_regions.csv`, `solutions/reports/data_quality_report.md`. Likely question: Is the company real? No. Fallback: use the cards and quality report.

### Slide 10 · Sales dipped in 2020, then 2022 rose 18.4% to $28.14M
**Part A2 / FINAL-CUT PRIORITY: Keep.** Visual: native yearly sales column chart: 2019 $24.08M, 2020 $22.22M, 2021 $23.77M, 2022 $28.14M. Strip: “So what: investigate whether the rebound was broad-based.”

**Notes:** Changes: −7.7%, +7.0%, +18.4%; total $98,205,831.21. The dataset does not establish why sales fell or rebounded. Sources: `outputs/analysis/01_yoy_growth.csv`, `outputs/fresher/reports/insights.md`, `outputs/sh.duckdb` (`sales_enriched`). Likely question: Why did 2020 fall? The data does not establish why. Fallback: read the chart.

### Slide 11 · Direct Sales and Partners account for 85.8% of sales
**Part A3 / FINAL-CUT PRIORITY: Keep.** Visual: native channel bars: Direct Sales 58.9%, Partners 26.8%, Internet 14.0%, Tele Sales 0.3%, Catalog 0.0%. Strip: “So what: check channel concentration and the missing Catalog sales.”

**Notes:** The combined share is calculated from unrounded amounts: ($57,875,260.60 + $26,346,342.32) / $98,205,831.21 = 85.7603%, rounded to 85.8%. Adding the individually rounded 58.9% and 26.8% instead gives 85.7%. Catalog's zero may be a capture gap. Sources: `outputs/analysis/09_dq08_channels_regions.csv`, `outputs/fresher/reports/insights.md`. Likely question: Is Catalog discontinued? Not established. Fallback: show the saved channel output.

### Slide 12 · Sales are concentrated in the USA and one leading product
**Part A4 / FINAL-CUT PRIORITY: Keep.** Visual: cards “USA · 53.9% / $52.91M of total sales”, “Top product · 15.3% / Lithium Electric Golf Caddy · $15.01M” and “Top category / Baseball · $31.16M”. Strip: “So what: monitor dependence on one market and one product.”

**Notes:** Exact amounts are USA $52,910,773.15, product $15,011,642.52 and Baseball $31,163,988.41. Concentration is descriptive, not proof of risk. Sources: `outputs/sh.duckdb` (`sales_enriched`), `outputs/fresher/reports/insights.md`. Likely question: Is concentration dangerous? Compare trends and demand stability. Fallback: show the insights report.

### Slide 13 · Profit is $20.12M on sales with a known cost
**Part A5 / FINAL-CUT PRIORITY: Optional.** Visual: profit $20.12M, margin 20.6%, costed rows 916,039. Amber strip: “Caveat: 2,804 rows ($366,555) have no cost.”

**Notes:** Profit is $20,121,994.87; margin uses only costed sales. The 2,804 rows amount to $366,554.96; missing cost is not zero cost. Sources: `solutions/reports/data_quality_report.md` DQ-04, `outputs/sh.duckdb` (`sales_enriched`). Likely question: Does margin cover all sales? No. Fallback: show DQ-04.

### Slide 14 · Most sales rows had no promotion
**Part A6a / FINAL-CUT PRIORITY: Optional.** Visual: native bars, 96.6% no promotion and 3.4% promotion. Strip: “So what: assess real campaigns separately from non-promotional sales.”

**Notes:** The counts are 887,837 and 31,006 rows. This does not establish campaign effectiveness. Sources: `outputs/analysis/04_promo_vs_nopromo.csv`, `docs/cleaning_log.md`. Likely question: Did promotions cause higher sales? Not established. Fallback: saved promotion output.

### Slide 15 · Only 7,059 of 55,500 customers made a purchase
**Part A6b / FINAL-CUT PRIORITY: Optional.** Visual: native bars: Champions 1,910, Loyal 2,596, At risk 2,134, Promising 419. Strip: “So what: check registration dates before treating non-buyers as dormant.”

**Notes:** RFM means recency (how recently), frequency (how often) and monetary value (how much spent). The segment labels are descriptive; registration timing is unknown. Sources: `outputs/analysis/05_rfm_segments.csv`, `outputs/fresher/reports/insights.md`. Likely question: Why so few buyers? Registration dates and conversion context need checking. Fallback: saved segment output.

### Slide 16 · Three findings point to focused follow-up, not instant decisions
**Part A7 / FINAL-CUT PRIORITY: Optional.** Visual: “Growth / Break down the rebound by channel and product.”; “Channel mix / Check whether Catalog is a reporting gap.”; “Concentration / Track the leading product's share over time.” Strip: “Analyst recommendations · descriptive findings do not establish causes.”

**Notes:** These are recommendations based on the management report, not proven impacts. Source: `outputs/fresher/reports/insights.md`, Five insights. Likely question: Are these actions proven to improve sales? No. Fallback: read the report's recommendations.

### Slide 17 · Checks reproduce the total, but missing costs limit margin
**Part A8 / FINAL-CUT PRIORITY: Optional.** Visual: “PASS · totals / 918,843 rows and $98,205,831.21 agree.”, “PASS · checks / 31 automated checks passed.”, “CAVEAT · costs / 2,804 rows have no cost.” Strip: “So what: trust the reconciled total; qualify the margin.”

**Notes:** Trailing spaces made amounts appear as text. The quality report records 31/31 checks, and the answer key reports agreement between pandas and DuckDB; a fresh pandas sum and read-only DuckDB query both reproduce the count and total. Checks do not prove source completeness. Sources: `solutions/reports/data_quality_report.md`, `solutions/ANSWER_KEY.md`, `data/oracle_sh/sales.csv`, `outputs/sh.duckdb`. Likely question: Is the source complete? Not proven. Fallback: quality report.

### Slide 18 · Classifying repeated comments once makes analysis manageable
**Part B1 / FINAL-CUT PRIORITY: Optional.** Visual: “1 · Classify / 44 unique nonempty comments” → “2 · Join / Labels returned to 4,500 rows” → “3 · Compare / Sentiment by affinity card”. Strip: “So what: repeated text is classified once, then reused.”

**Notes:** 4,295 rows have comments; blanks are not labelled. The local model returns fixed JSON fields for sentiment and theme; repeated texts reuse a prediction. Sources: `outputs/comments_labelled.csv`, `experienced/classify_comments.py:154-209`, `solutions/reports/data_quality_report.md` DQ-10. Likely question: Are all 4,500 comments nonempty? No. Fallback: saved classification output.

### Slide 19 · Negative labels were common in both card groups
**Part B2 / FINAL-CUT PRIORITY: Optional.** Visual: native clustered chart, no card versus card: negative 65.3% / 57.2%, positive 31.6% / 38.0%, neutral 3.1% / 4.8%. Amber strip: “Caveat: sentiment 11/12 on the same small hand-labelled selection set.”

**Notes:** No-card denominators 3,275 (negative 2,138; positive 1,036; neutral 101); card denominator 1,020 (583; 388; 49). This is not a causal estimate. The audit has **12**, not 10, hand labels: sentiment 11/12 (91.7%), theme 11/12 (91.7%), pair 10/12 (83.3%), missing 0/12. The same labels selected the prompt, so the results are not independent validation. Sources: `outputs/comments_labelled.csv`, `eval/comment_hand_labels.csv`, `outputs/rag_eval_report.md`, `experienced/classify_comments.py:188-209`. Likely question: Did cards cause sentiment differences? Not established. Fallback: saved report and counts.

### Slide 20 · Combined search found the most evidence; citations were tied
**Part C1 / FINAL-CUT PRIORITY: Optional.** Visual: native 3 × 3 table with violet outline on medium / both combined. Strip: “Each cell: evidence found / answer correct / source tag valid”. Each cell reports evidence found / answer correct / source tag valid:

| Passages | Keyword search | Meaning search | Both combined |
|---|---|---|---|
| Small · 600 | 80 / 72.7 / 80% | 30 / 27.3 / 50% | 80 / 72.7 / 90% |
| Medium · 1,200 | 90 / 81.8 / 90% | 70 / 72.7 / 90% | 100 / 90.9 / 90% |
| Large · 2,000 | 90 / 81.8 / 90% | 80 / 81.8 / 80% | 80 / 72.7 / 80% |

**Notes:** Retrieval means finding relevant text; a chunk is a short passage. BM25 is keyword ranking; embeddings are numeric representations used for meaning search; hybrid combines both; RRF (reciprocal rank fusion) merges their rankings. Evidence found is a hit in the top five. Correctness is case-insensitive expected-text/value matching, including the refusal; a valid citation means a retrieved ID appears, not that it semantically supports the answer. There are 11 golden questions, 10 answerable; evidence and citation denominators are 10, correctness uses 11. One saved run per configuration; the same small set was used for selection. BM25/2,000 R4 had an unavailable/failed answer. Source: the saved `outputs/rag_eval_report.md` comparison and `outputs/rag_eval.csv`, evaluated by `experienced/eval_rag.py:24-25,64-127`; this is not a new run. Likely question: Was the chosen setting best on every rate? Its citation rate tied several alternatives. Fallback: show the saved report table.

### Slide 21 · Two special rules were written around known test questions
**Part D1 / FINAL-CUT PRIORITY: Optional.** Visual: “R4 · retry gate / Retried refusals for installation wording.” and “X1 · keyword rule / Refused a fictional-company CEO question.” Amber strip: “Caveat: question-specific patches can distort the measured score.”

**Notes:** R4 refused despite retrieving SH-README#1; the historical gate targeted install/database/version/tool wording. X1 was refused by fictional/SH/CEO keywords. Both were removed. Sources: `experienced/TARGETED_PATCHES_HISTORY.md:1-106`, `outputs/rag_eval_report.md`. Likely question: Did retry reliably fix R4? Later evidence does not establish that. Fallback: patch history.

### Slide 22 · Removing special cases makes the evaluation more honest
**Part D2 / FINAL-CUT PRIORITY: Optional.** Visual: “Before / Special rules for known question shapes.” and “After / One evidence rule for document questions.” Strip: “So what: measure general behavior rather than test-shaped shortcuts.”

**Notes:** Such rules may affect similarly worded questions but do not establish generalization. The Day 3 brief says NOT FOUND when unsure, and refusal retry conflicts with that rule. Sources: `experienced/TARGETED_PATCHES_HISTORY.md`, Removing the retry; `course/01_Project_Brief.md`. Likely question: Can special rules affect other questions? Yes, but not proof of generalization. Fallback: patch history.

### Slide 23 · The assistant answers from passages or returns NOT FOUND
**Part D3 / FINAL-CUT PRIORITY: Optional.** Visual: “Find / Search finds passages.” → “Ground / Answer only from them; cite sources.” → “Refuse / Unsupported: NOT FOUND.” → “Stop / No refusal retry or keyword rule.” Amber strip: “Caveat: a valid source tag is not proof of semantic support.”

**Notes:** The prompt requires source-supported facts, exact numbers and units, and a supporting source ID per claim; it forbids unsupported inference. An exact NOT FOUND returns immediately. The code checks citation IDs and cited numbers and can retry a *non-refusal* for citation/number correction. It does not retry NOT FOUND. A valid ID or number does not prove semantic support. Retrieval means finding passages; a chunk is one passage. Sources: `experienced/rag.py:30-39,201-259`, `experienced/eval_rag.py:24-25,64-127`. Likely question: Does it ever retry? Only separate citation/number correction for certain non-refusals. Fallback: prompt and correction code.

### Slide 24 · The general prompt retained the measured scores
**Part D4 / FINAL-CUT PRIORITY: Optional.** Visual: “Dev regression / 15/15 after removing patches.”; “Held-out / 11/12 · 11 full, 1 partial · 12/12 routes.”; “R4 comparison / New prompt 15/15; old prompt 14/15.” Amber strip: “Caveat: one run per configuration; R4 cause not proven.”

**Notes:** A new prompt + retry 15/15; B new prompt without retry 15/15; C old prompt + retry 14/15, R4 failed. A stricter prompt likely helped R4, but causation is not proven. X1 is now refused through ordinary grounding; its cause was not isolated. Sources: `experienced/TARGETED_PATCHES_HISTORY.md:145-181,223-238`, `outputs/assistant_heldout_eval.csv`. Likely question: Is the cause proven? No. Fallback: historical comparison.

### Slide 25 · Retrying refusals added time but no correct answers
**Part D5 / FINAL-CUT PRIORITY: Optional.** Visual: editable table:

| Question set | Tried / accepted | Answers changed | Made-up answers | Mean time without → with |
|---|---:|---:|---:|---:|
| Dev · 15 | 1 / 0 | 0 | 0 | 17.3 → 18.0 s |
| Held-out · 12 | 3 / 0 | 0 | 0 | 22.4 → 26.4 s |
| User · 5 | 5 / 0 | 0 | 0 | 38.8 → 52.2 s |

Amber strip: “9 retries tried, 0 accepted. Retry stays off.”

**Notes:** In a temporary out-of-repo copy, one run per set was compared with saved no-retry runs. Answerable correct: 14/14, 8/9, 0/3; should-refuse correct: 1/1, 3/3, 2/2. Max seconds without/with: 38.88/45.07, 35.21/56.03, 72.42/71.09. Clause (a), recovering a fully correct answer, failed. The user set was already seen; sets were small, expectations agent-written, grading by substring, and there was one run. These are per-set means, not per-retry latency. No fabrication observed is not a zero-hallucination guarantee. Sources: the three `outputs/ablation_retry_*.csv` files, the three saved no-retry `outputs/assistant*_eval.csv` files, and `experienced/TARGETED_PATCHES_HISTORY.md`, Retry vs no retry experiment; full details remain in Appendix A2. Likely question: Does shipped code retry NOT FOUND? No. Fallback: saved experiment.

### Slide 26 · The next improvements target evidence gaps and over-refusal
**Part D6 / FINAL-CUT PRIORITY: Keep.** Visual: “Find more evidence / Join passages for complete answers.”; “Answer supported parts / Preserve useful partial answers.”; “Grade independently / Make accuracy claims more credible.” Amber strip: “Not yet: these are proposed improvements, not shipped fixes.”

**Notes:** U1 missed the supporting passage; U3 retrieved part but not all required evidence and refused the whole answer. The review is “agent-classified from source search; spot-check the cited passages”. Sources: `eval/assistant_user_verify.md`, `eval/assistant_user_questions_REVIEW.md`. Likely question: Are these already fixed? No. Fallback: user-question review.

### Slide 27 · Use evidence as a starting point, and check complex answers
**Part D7 / FINAL-CUT PRIORITY: Optional.** Visual: “Use as a starting point / Inspect SQL, source tags and refusals.” versus “Check yourself / Multi-part questions, split evidence or missing sources.” Strip: “So what: evidence supports review; it is not a correctness guarantee.”

**Notes:** The app exposes sales SQL and source IDs; exact NOT FOUND is final. Citation IDs and number checks do not prove semantic support. U3 demonstrates split evidence and a whole-answer refusal. Sources: `experienced/assistant.py:100-144`, `experienced/rag.py:201-259`, `eval/assistant_user_verify.md` U3. Likely question: Can a cited answer still be wrong? Yes; inspect its source. Fallback: U3 review.

## Suggested final order for a 7-minute demo

Proposed cut: slide 9 (business question), slides 10, 11 and 12 (three visual insights), slide 3 (live data question), slide 4 (live document question), an unsupported question refused live using the existing assistant and a saved fallback from slide 23, then slide 8 or 26 (one measured failure and lesson). If time permits, use slide 17 for data-quality context. This is a proposed selection, not a claim that the 27-slide working deck fits seven minutes.

## Q&A

- **Does the system retry on NOT FOUND?** No. Nine retries were tested on temp copies and none was accepted. Retry stays off; NOT FOUND is final (`README.md:205`). See slide 7.
- **Why only 5 independent questions?** They were written by the agent, from the source text, and run once before tuning. Five is a small check and a next step, not an evaluation. See slide 8.
- **Is the system hallucination-free?** No claim is made. No fabricated answers were observed in these runs, but the measured weaknesses are multi-passage retrieval recall and all-or-nothing refusal.
- **Does 15/15 prove generalization?** No. The same 15 questions guided the fixes; it is a regression baseline.
- **Can it change the data?** No. Read-only DuckDB, external access disabled, configuration locked (`experienced/assistant.py:18-19`).

## Appendix

### A1 · Independent check U1-U5

Recorded result (`outputs/assistant_user_eval.csv`): 2/5 (U1 pass, U2 fail, U3 fail, U4 fail, U5 pass). Reviewed reading: see slide 8 and `eval/assistant_user_questions_REVIEW.md`. Review label: "agent-classified from source search; spot-check the cited passages" (not yet confirmed).

| ID | Recorded | Reviewed reading | Anchor |
|---|---|---|---|
| U1 | Pass (NOT_FOUND, 33.841 s) | Retrieval miss; expected answer partly wrong | `eval/assistant_user_verify.md` (chunks #240, #241) |
| U2 | Fail (72.422 s) | Defensible refusal; expected answer too strict | `eval/assistant_user_verify.md` |
| U3 | Fail (32.579 s) | Genuine miss; RPO evidence retrieved, revenue chunks #267/#204 outside top five; grader needs "12%" | `eval/assistant_user_verify.md` |
| U4 | Fail (24.701 s) | Correct refusal (premise absent) | `eval/assistant_user_verify.md` |
| U5 | Pass (NOT_FOUND, 30.655 s) | Correct refusal | `eval/assistant_user_verify.md` |

### A2 · Retry vs no retry

Measured per set (`experienced/TARGETED_PATCHES_HISTORY.md:275-280`; `README.md:182-190`). Columns: answerable correct / still refused / should-refuse correct / fabricated / retries attempted/accepted / mean s / max s.

| Set | Variant | Answerable correct | Still refused | Should-refuse correct | Fabricated | Retries att./acc. | Mean / max s |
|---|---|---|---|---|---|---|---|
| Dev (14 answerable + X1) | No retry | 14/14 | 0 | 1/1 | 0 | 0/0 | 17.27 / 38.88 |
| Dev | Retry | 14/14 | 0 | 1/1 | 0 | 1/0 | 17.96 / 45.07 |
| Held-out (9 answerable + H8-H10) | No retry | 8/9 (H4 partial) | 0 | 3/3 | 0 | 0/0 | 22.41 / 35.21 |
| Held-out | Retry | 8/9 | 0 | 3/3 | 0 | 3/0 | 26.38 / 56.03 |
| User (3 answerable + U1, U5) | No retry | 0/3 | 3 (U2-U4) | 2/2 | 0 | 0/0 | 38.84 / 72.42 |
| User | Retry | 0/3 | 3 | 2/2 | 0 | 5/0 | 52.17 / 71.09 |

Totals: 9 retries attempted, 0 accepted, no answer changed.

Dev ablation A/B/C (`experienced/TARGETED_PATCHES_HISTORY.md:175-181` and `:227-231`): A new prompt + retry 15/15 (1 attempted, 0 accepted); B new prompt, no retry 15/15 (shipped); C old prompt + retry 14/15 with R4 failing (2 attempted, 1 accepted). Held-out and user cells for A/B/C were not measured separately.

### A3 · Guard order flowchart

```
Question
  -> Router (experienced/assistant.py:62): valid route object (:94)
       -> SQL path: clean_sql (:100-107) -> read-only DuckDB (:18-19) -> LIMIT 200 (:121) -> answer + elapsed_s (:144)
       -> RAG path: answer_docs, chunk 1200 (:130-131) -> grounded answer or NOT FOUND (experienced/rag.py:228-229)
  -> Web request: local guard raises ValueError (experienced/assistant.py:135-136); no web fallback
  -> NOT FOUND is final: no retry (README.md:205)
```

### A4 · R4 audit

- R4 retry gate (install, database, version and tool questions) was removed and replaced by a stricter general grounding prompt, "NOT FOUND is final" (`experienced/TARGETED_PATCHES_HISTORY.md`, R4 section).
- Ablation A/B/C: see A2 and `experienced/TARGETED_PATCHES_HISTORY.md:223-238`. A stricter grounding prompt likely fixed R4; one run per configuration, not a proven cause.

### A5 · Git state

`git log --oneline -5` on `day4-experienced` (checked after the user's commit; this work did not commit):

```
bbdf116 chore(experienced): finalize post-patch evals, deck updates, and local docs
4778397 feat(experienced): generalize retry/refusal, add held-out eval, and update docs
b2a20d9 docs: add Experienced demo deck markdown
ab4d32b docs(experienced): add comprehensive project guide
f55dae6 Docs: finalize Day 4 README summary
```

`git status -s` was empty at the check, so the deck and doc changes are included in `bbdf116`.

### A6 · Known inconsistencies

- `course/06_Demo_and_Rubric.md:18` ("X1 refused") and `course/05_RAG_Eval_Report_TEMPLATE.md:21` ("X1 (must refuse)"), `solutions/ANSWER_KEY.md:57` and `:59`, and `solutions/reports/rag_eval_report.md:36` and `:54` present X1 as a must-refuse golden question.
- `solutions/SOLUTION_GUIDE.md:96` ("The CEO question needs the AI step to refuse") and `solutions/experienced/app.py:13` (fictional SH CEO example) refer to the same question.
- `solutions/fresher/03_doc_qa.ipynb:173` says "X1 still fails in search-only mode"; it is a different (fresher) pipeline, so it is recorded here, not as a shipped-code claim.
- `course/06_Demo_and_Rubric.md:8` asks for the live demo to show an unsupported question refused "without a keyword-specific X1 branch", which matches shipped code (no X1 keyword branch) but the course text still names X1 as the golden must-refuse case. Not edited; code, solutions and course were out of scope.
- The unchanged original slides retain earlier `README.md:205` references. The retry-table expansion moved the relevant NOT FOUND statement; see `README.md:180` and `README.md:184` instead.

## Fact sheet

| Figure | Value | Source |
|---|---|---|
| Sales rows | 918,843 | `README.md:20`, `:252-254` |
| Customers | 55,500 | `README.md:252-254` |
| Documents | 2 (SH README, Oracle FY2026 10-K) | this deck, slide 1 |
| D1 total | $98,205,831.21 | `outputs/assistant_eval.csv` row D1 |
| D1 elapsed | 11.104 s (about 11 s) | `outputs/assistant_eval.csv` row D1 |
| K1 revenue | $67,357 million, [10-K-FY2026#267] | `outputs/assistant_eval.csv` row K1 |
| K1 elapsed | 38.875 s (about 39 s) | `outputs/assistant_eval.csv` row K1 |
| Chunk size | 1,200 characters; overlap default 200 | `experienced/rag.py:57`, `:89`; `experienced/assistant.py:130-131` |
| Router chart | 8/8 initial; 14/15 correct and 15/15 routes at checkpoint; 15/15 and 15/15 final | `README.md:164-168` |
| Routing fixed | 8 → 15 | `README.md:164-168` |
| Dev final | 15/15 | `README.md:182-190`; `experienced/TARGETED_PATCHES_HISTORY.md` |
| Held-out | 11/12 automatic (11 full, 1 partial); routes 12/12 | `README.md:153`, `:164-168` |
| Ablation A/B/C (dev) | A 15/15, B 15/15, C 14/15 (R4 fails) | `experienced/TARGETED_PATCHES_HISTORY.md:175-181`, `:227-231` |
| Retry attempts | 9 attempted, 0 accepted (dev 1, held-out 3, user 5) | `README.md:182-190`; `experienced/TARGETED_PATCHES_HISTORY.md:275-280` |
| Mean elapsed delta (retry on vs off) | dev +0.7 s, held-out +4.0 s, user +13.3 s | `experienced/TARGETED_PATCHES_HISTORY.md:275-280` (per-set means, computed from the table) |
| X1 retry pair | 0.66 s → 45.07 s (+44.4 s) | `outputs/ablation_dev_B_no_retry.csv`, `outputs/ablation_retry_dev.csv` |
| User independent check | 2/5 recorded | `outputs/assistant_user_eval.csv` |
| Shipped NOT FOUND rule | final, no retry | `README.md:205`; `experienced/rag.py:228-229` |
| Substring grading | exact NOT FOUND check | `experienced/eval_assistant.py:23-26`, `:106` |

Latency note: the figure "about 16 s average per retried question (range −1 to +23 s)" could not be reproduced from the CSVs (the only per-question retry pair in dev is X1, +44.4 s). The per-set mean deltas above are used instead.

## Appendix: appended-slide audit

### Comment classification and hand-label audit

`outputs/comments_labelled.csv` contains 4,500 demographic rows, of which 4,295 have a nonempty comment and 44 distinct nonempty comments. The chart excludes blanks. Card 0: 3,275 labelled rows (2,138 negative, 1,036 positive, 101 neutral). Card 1: 1,020 (583 negative, 388 positive, 49 neutral). Shares are computed within each card group and do not establish an effect of cards.

The saved audit in `outputs/rag_eval_report.md`, section 3, compares `outputs/comments_labelled.csv` to **12** hand-labelled entries in `eval/comment_hand_labels.csv`, not 10: sentiment 11/12 (91.7%), theme 11/12 (91.7%), exact pair 10/12 (83.3%), missing 0/12. The same hand labels selected the prompt, so the scores are not independent validation. The report lists two disagreements: a positive documentation comment had theme “other” in the hand label versus “service” in the prediction; a card request was neutral in the hand label versus positive in the prediction. The requested earlier comment-audit appendix was not present in the existing deck; this entry records the saved audit instead.

### Search comparison

Slide 20 transcribes the nine saved configurations in `outputs/rag_eval_report.md`, section 1, whose underlying rows are in `outputs/rag_eval.csv`. No new evaluator was run. Evidence hit@5 and citation validity use the 10 answerable questions; answer accuracy includes the unanswerable question, for 11. The report warns that matching and source-ID validity are not semantic grading. BM25 at 2,000 characters has an unavailable/failed R4 answer. The hybrid 1,200-character selection has the highest reported evidence hit and answer accuracy; its citation rate is tied, not uniquely best. See slide 20 notes for plain-language definitions of BM25, embedding, hybrid and RRF.

### Retry comparison

Slide 25 is a compact rendering of Appendix A2. The baseline files are `outputs/assistant_eval.csv`, `outputs/assistant_heldout_eval.csv`, and `outputs/assistant_user_eval.csv`; the retry files are `outputs/ablation_retry_dev.csv`, `outputs/ablation_retry_heldout.csv`, and `outputs/ablation_retry_user.csv`. The experiment's full method, prespecified decision and caveats remain in `experienced/TARGETED_PATCHES_HISTORY.md`, Retry vs no retry experiment. No retry is shipped for NOT FOUND; citation/number correction for certain non-refusals is separate.

## Fact sheet: appended slides

| Figure | Value | Source |
|---|---|---|
| Leadership brief, business dates and four active channels | Friday; 2019–2022; four channels with recorded sales; Catalog zero | `course/01_Project_Brief.md:3-16`; `outputs/analysis/09_dq08_channels_regions.csv` |
| Sales, customer and buyer counts | 918,843 rows; 55,500 customers; 7,059 buyers | `solutions/reports/data_quality_report.md`; `outputs/sh.duckdb` (`sales_enriched`); `outputs/fresher/reports/insights.md` |
| Sales total | $98,205,831.21 | `data/oracle_sh/sales.csv` pandas sum; `outputs/sh.duckdb` read-only query; `solutions/reports/data_quality_report.md` |
| Annual sales and changes | $24.08M, $22.22M, $23.77M, $28.14M; −7.7%, +7.0%, +18.4% | `outputs/analysis/01_yoy_growth.csv`; `outputs/sh.duckdb` |
| Channel dollars, shares and combined share | $57,875,260.60 + $26,346,342.32 = 85.7603% of total, rounded 85.8%; individual shares 58.9%, 26.8%, 14.0%, 0.3%, 0.0% | `outputs/analysis/09_dq08_channels_regions.csv`; arithmetic on unrounded dollars; 85.7% in `outputs/fresher/reports/insights.md` adds individually rounded shares |
| Market, product and category | USA $52,910,773.15, 53.9%; Lithium Electric Golf Caddy $15,011,642.52, 15.3%; Baseball $31,163,988.41 | `outputs/sh.duckdb` (`sales_enriched`); `outputs/fresher/reports/insights.md` |
| Cost, profit and margin | Profit $20,121,994.87 ($20.12M); 20.6% on 916,039 costed rows; 2,804 uncosted rows total $366,554.96 ($366,555 rounded) | `solutions/reports/data_quality_report.md` DQ-04; `outputs/sh.duckdb` |
| Promotion counts and percentages | 887,837 no-promotion rows (96.6%); 31,006 promotion rows (3.4%) | `outputs/analysis/04_promo_vs_nopromo.csv` |
| RFM segments | Champions 1,910; Loyal 2,596; At risk 2,134; Promising 419 | `outputs/analysis/05_rfm_segments.csv` |
| Automated checks | 31/31 | `solutions/reports/data_quality_report.md` |
| Comment data | 4,500 rows; 4,295 nonempty; 44 unique nonempty | `outputs/comments_labelled.csv`; `solutions/reports/data_quality_report.md` DQ-10 |
| Comment group counts and sentiment | No card: 3,275 = 2,138 negative / 1,036 positive / 101 neutral, 65.3% / 31.6% / 3.1%; card: 1,020 = 583 / 388 / 49, 57.2% / 38.0% / 4.8% | calculated from nonempty rows in `outputs/comments_labelled.csv` |
| Hand-label audit | 12 labels; sentiment 11/12 (91.7%); theme 11/12 (91.7%); pair 10/12 (83.3%); missing 0/12 | `eval/comment_hand_labels.csv`; `outputs/rag_eval_report.md` section 3 |
| Search comparison, all nine cells | 600, 1,200, 2,000 characters; all 27 rates transcribed in slide 20 table above | `outputs/rag_eval_report.md` section 1; `outputs/rag_eval.csv` |
| Golden search set | 11 total, 10 answerable; evidence measured in top 5 | `outputs/rag_eval_report.md` sections 1–2; `eval/golden_doc_questions.csv` |
| R4 and X1; ablation and held-out | A 15/15, B 15/15, C 14/15; held-out 11/12, 11 full/1 partial, routes 12/12 | `experienced/TARGETED_PATCHES_HISTORY.md:145-181,223-238`; `outputs/assistant_heldout_eval.csv`; `outputs/assistant_heldout_manual_review.csv` |
| Retry counts, changes, fabrication and averages | 1/0, 3/0, 5/0 attempts/accepted; 0 changed, 0 fabricated observed; means 17.27→17.96, 22.41→26.38, 38.84→52.17 s | `outputs/ablation_retry_dev.csv`, `outputs/ablation_retry_heldout.csv`, `outputs/ablation_retry_user.csv`; `outputs/assistant_eval.csv`, `outputs/assistant_heldout_eval.csv`, `outputs/assistant_user_eval.csv`; `experienced/TARGETED_PATCHES_HISTORY.md` |
| Retry correctness and maximum seconds | 14/14 and 1/1; 8/9 and 3/3; 0/3 and 2/2; max 38.88→45.07, 35.21→56.03, 72.42→71.09 s | `experienced/TARGETED_PATCHES_HISTORY.md`, Retry vs no retry experiment; corresponding saved CSVs |
