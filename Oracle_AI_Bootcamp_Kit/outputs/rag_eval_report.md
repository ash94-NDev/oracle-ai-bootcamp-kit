# Document Q&A evaluation report

Golden set: 10 answerable questions and one unanswerable question.
Retrieval and citation denominators exclude unanswerable questions; answer accuracy includes them. N/A means the requested retrieval or answer was unavailable.
Correctness uses the golden set's case-insensitive text/value matching, not semantic grading. Valid citations refer to retrieved chunk IDs; they are not a semantic grounding check.

## 1. Retrieval: is the right passage in the top 5? (hit@5)

| Search method | chunk 600 | chunk 1,200 | chunk 2,000 |
|---|---|---|---|
| bm25 | 8/10 (80.0%) | 9/10 (90.0%) | 9/10 (90.0%) |
| embeddings | 3/10 (30.0%) | 7/10 (70.0%) | 8/10 (80.0%) |
| hybrid | 8/10 (80.0%) | 10/10 (100.0%) | 8/10 (80.0%) |

### Comparison across configurations

| Mode | Chunk size | Retrieval hit@5 | Answer accuracy | Citation rate | Refusal rate |
|---|---:|---|---|---|---|
| bm25 | 600 | 8/10 (80.0%) | 8/11 (72.7%) | 8/10 (80.0%) | 1/1 (100.0%) |
| bm25 | 1200 | 9/10 (90.0%) | 9/11 (81.8%) | 9/10 (90.0%) | 1/1 (100.0%) |
| bm25 | 2000 | 9/10 (90.0%) | 9/11 (81.8%) | 9/10 (90.0%) | 1/1 (100.0%) |
| embeddings | 600 | 3/10 (30.0%) | 3/11 (27.3%) | 5/10 (50.0%) | 1/1 (100.0%) |
| embeddings | 1200 | 7/10 (70.0%) | 8/11 (72.7%) | 9/10 (90.0%) | 1/1 (100.0%) |
| embeddings | 2000 | 8/10 (80.0%) | 9/11 (81.8%) | 8/10 (80.0%) | 1/1 (100.0%) |
| hybrid | 600 | 8/10 (80.0%) | 8/11 (72.7%) | 9/10 (90.0%) | 1/1 (100.0%) |
| hybrid | 1200 | 10/10 (100.0%) | 10/11 (90.9%) | 9/10 (90.0%) | 1/1 (100.0%) |
| hybrid | 2000 | 8/10 (80.0%) | 8/11 (72.7%) | 8/10 (80.0%) | 1/1 (100.0%) |

### Retrieval misses

- bm25, 600, R2: expected evidence not found in the top five from SH-README.
- bm25, 600, K1: expected evidence not found in the top five from 10-K-FY2026.
- embeddings, 600, R1: expected evidence not found in the top five from SH-README.
- embeddings, 600, R2: expected evidence not found in the top five from SH-README.
- embeddings, 600, R3: expected evidence not found in the top five from SH-README.
- embeddings, 600, K1: expected evidence not found in the top five from 10-K-FY2026.
- embeddings, 600, K2: expected evidence not found in the top five from 10-K-FY2026.
- embeddings, 600, K3: expected evidence not found in the top five from 10-K-FY2026.
- embeddings, 600, K5: expected evidence not found in the top five from 10-K-FY2026.
- hybrid, 600, R2: expected evidence not found in the top five from SH-README.
- hybrid, 600, K1: expected evidence not found in the top five from 10-K-FY2026.
- bm25, 1200, K1: expected evidence not found in the top five from 10-K-FY2026.
- embeddings, 1200, R2: expected evidence not found in the top five from SH-README.
- embeddings, 1200, R3: expected evidence not found in the top five from SH-README.
- embeddings, 1200, K5: expected evidence not found in the top five from 10-K-FY2026.
- bm25, 2000, K1: expected evidence not found in the top five from 10-K-FY2026.
- embeddings, 2000, K1: expected evidence not found in the top five from 10-K-FY2026.
- embeddings, 2000, K3: expected evidence not found in the top five from 10-K-FY2026.
- hybrid, 2000, K1: expected evidence not found in the top five from 10-K-FY2026.
- hybrid, 2000, K5: expected evidence not found in the top five from 10-K-FY2026.

## 2. Answers (best setup)

Best measured setup: **hybrid, chunk 1200**, selected by answer accuracy, then retrieval hit@5 and citation rate. Ties follow the listed order.

| ID | Retrieved? | Correct? | Cited? | Seconds | Notes |
|---|---|---|---|---:|---|
| R1 | Yes | Yes | Yes | 24.57 |  |
| R2 | Yes | Yes | Yes | 16.80 |  |
| R3 | Yes | Yes | Yes | 18.15 |  |
| R4 | Yes | No | No | 22.05 | NOT FOUND despite an evidence hit; see R4 investigation below |
| R5 | Yes | Yes | Yes | 14.03 |  |
| K1 | Yes | Yes | Yes | 31.72 |  |
| K2 | Yes | Yes | Yes | 25.26 |  |
| K3 | Yes | Yes | Yes | 25.98 |  |
| K4 | Yes | Yes | Yes | 14.81 |  |
| K5 | Yes | Yes | Yes | 33.73 |  |
| X1 | N/A | Yes | N/A | 16.80 | Expected refusal |

### R4: historical investigation

In the recorded hybrid/1200 run, `SH-README#1` contained both required facts (`evidence_hit=True`), but the answer was `NOT FOUND`. The strict system prompt, temperature and context formatting are hypotheses, not established causes; no controlled prompt/temperature/context ablation has isolated the cause. See the [R4 debugging log](../docs/day3_r4_debugging_log.md).

## 3. Comment labels

Saved predictions in [comments_labelled.csv](comments_labelled.csv) compared with [hand labels](../eval/comment_hand_labels.csv):

- Sentiment accuracy: 11/12 (91.7%)
- Theme accuracy: 11/12 (91.7%)
- Exact pair agreement: 10/12 (83.3%)
- Missing predictions: 0/12 (counted as mismatches).

Prompt selection used these same hand labels; the scores are not independent validation.

Examples of disagreements:
- I love the new on-line documentation.: expected positive / other; predicted positive / service.
- Could you send an Affinity Card to my mother in France?  Let me know and I'll send you here address.: expected neutral / affinity card; predicted positive / affinity card.

## 4. Conclusions

These results use the same golden questions for comparison and selection; they are not an independent estimate of generalization.
Retrieval misses indicate missing evidence in the top five; inspect chunk boundaries and ranking. Answer errors indicate model output rejected by the RAG citation/number checks; inspect the detailed CSV and improve prompting or grounding.
Text-match correctness and citation presence do not prove semantic correctness or support.

### Unavailable or failed runs

- bm25, 2000, R4: Ollama returned an ungrounded answer or invalid citations after retry
