# Targeted Patches History

## Summary

The original experienced assistant passed the 15 development questions with **15/15** overall and **15/15** routes while using two narrow patches:

- an R4 retry in `experienced/assistant.py` that fired only for installation/database/version/tool wording;
- an X1 local refusal in `experienced/assistant.py` that matched `fictional`, `SH`, and a CEO phrase.

Both narrow patches and the later general `NOT FOUND` retry are now removed. A document `NOT FOUND` is final.

## 1. R4 focused retry

### Problem observed

The historical hybrid/1,200 RAG run found `SH-README#1`, including the 19c and SQLcl facts, but generation initially answered `NOT FOUND`. The RAG report recorded `evidence_hit=True`, `answer_correct=False`, and `citation_valid=False`. The strict prompt, temperature, and context formatting were hypotheses, not proven causes; no controlled ablation established the root cause.

### Original code

Commit: `b19b319`

```python
def answer_docs(question):
    text, hits = answer(question, mode="hybrid", chunk_size=1200)
    if (text.strip().upper() == "NOT FOUND"
            and all(re.search(pattern, question, re.I) for pattern in (
                r"\b(?:install|installation)\b", r"\bdatabase\b", r"\bversion\b", r"\btool\b"))):
        retry_question = (question + " The requirements may be listed on separate lines; "
                          "include each requirement supported by the context.")
        retry_text, retry_hits = answer(retry_question, mode="hybrid", chunk_size=1200)
        if (retry_text.strip() and retry_text.strip().upper() != "NOT FOUND"
                and not retry_text.lstrip().lower().startswith("[search-only mode]")):
            return retry_text, retry_hits
    return text, hits
```

The original patch introduced the `answer_docs()` wrapper in commit `b19b319`. It was added after the routing/SQL checkpoint and is not present in `df9f5dc`.

### Exact gate

The original gate required all of:

1. first answer exactly `NOT FOUND`;
2. question matched `install` or `installation`;
3. question matched `database`;
4. question matched `version`;
5. question matched `tool`.

It accepted a retry only if it was nonempty, not `NOT FOUND`, and not search-only.

### What it fixed and what it did not generalize

It recovered R4 in the 15 development questions and added a focused line-spreading reminder.

It would not apply to requirements split across lines unless the question itself happened to contain all four words. It would miss, for example:

- “Which command-line SQL utility is explicitly required?”
- “At what database release or newer must the SH schema be installed?”
- “Which database release and SQL client are both specified?”

### Assessment

The patch was shaped to R4's wording and is not a general evidence-support retry.

## 2. X1 fictional-CEO refusal

### Problem observed

The fictional-SH-company CEO question has no supporting passage. The old patch prevented the model from being used to invent an answer.

### Original code

Commit: `df9f5dc`

```python
elif (re.search(r"\bfictional\b", question, re.I)
      and re.search(r"\bsh\b", question, re.I)
      and re.search(r"\b(?:ceo|chief executive officer)\b", question, re.I)):
    result = {"type": "docs", "answer": "NOT FOUND", "sources": []}
```

The patch was present in the routing/SQL checkpoint commit `df9f5dc` and remained unchanged until this generalization.

### Exact gate

The old branch required all of:

- `fictional`;
- `SH`;
- `CEO` or `chief executive officer`.

It returned local `NOT FOUND`, no sources, before RAG executed.

### What it fixed and what it did not generalize

It fixed X1 and a few exact rewrites that repeated the same terms. It would not cover other unsupported entities or facts that omit `fictional`, `SH`, or the CEO terms.

Examples the old rule would not cover include:

- “Who leads the executive team of the fictional Northwind sales division?”
- “What is the employee count of the fictional Westwind company?”
- “What weather conditions were recorded at Oracle headquarters on June 1, 2026?”

### Assessment

The patch was shaped to X1 and was not a general out-of-scope policy.

## Historical replacement behavior (before retry removal)

### General document retry

The R4 gate is replaced with:

```python
if text.strip().upper() == "NOT FOUND" and hits:
    retry_question = (
        question
        + " Passages were retrieved for this question. The needed facts may be spread across "
          "lines or across several passages. Answer only what the passages support, with "
          "citations, and otherwise answer exactly NOT FOUND."
    )
    retry_text, retry_hits = answer(retry_question, mode="hybrid", chunk_size=1200)
```

The retry is accepted only if it is nonempty, not `NOT FOUND`, not search-only, and it passes the existing citation/number validation in `rag.answer()`.

### Grounded X1 handling

X1 now follows the normal docs path. The X1 literal check was removed. The existing grounding instruction was strengthened to require that a retrieved passage directly state the requested fact and not allow unsupported inference or substitution.

No retrieval-score threshold was added. The dev run remained 15/15 after the general grounding change, so no threshold or additional X1-specific fix was needed.

## Historical measured results

### Development 15 questions

| Configuration | Overall | Routes | Command |
|---|---:|---:|---|
| Before patch removal | 15/15 | 15/15 | `python experienced/eval_assistant.py` |
| After generalization | 15/15 | 15/15 | `python experienced/eval_assistant.py --questions assistant_test_questions.csv --out assistant_eval.csv` |

The before run used the original 15-question CSV and was copied to `outputs/assistant_eval_BEFORE_patches_removed.csv`. The after run overwrote `outputs/assistant_eval.csv`.

Process note: the `BEFORE` file was copied from the existing saved CSV immediately before the fresh baseline evaluator run. Its per-question elapsed values are an existing saved run, while the fresh baseline console run was separately observed as 15/15 with 15/15 routes. The headline before/after score comparison is therefore reliable; timing comparison should use the fresh console run and the new run as the primary evidence.

Notable elapsed-time changes reported from earlier console runs (their individual timings are not independently recoverable from the currently saved output CSVs):

- D1: 19.3 s before; 1.9 s after.
- R4: 40.6 s before; 19.5 s after.
- X1: 0.0 s before; 50.7 s after.

These timings are one-run measurements and are not a latency guarantee.

### Held-out 12 questions

| Configuration | Automatic | Manual |
|---|---:|---:|
| New generalized code | 11/12 | 11 full yes + 1 partial |
| Old-patched code | 11/12 | 11 full yes + 1 partial |

The only automatic and manual partial was H4, which asked for script resources and privileged roles. Both implementations named `sh_install.sql` but omitted `sh_create.sql`, `sh_populate.sql`, `SYSTEM`, and `ADMIN`. The held-out CSV was hash-verified before its first run and later received the format-only correction documented below.

The held-out automatic grader, manual review, and elapsed-time values are saved in:

- `outputs/assistant_heldout_eval_PREV_with_retry.csv`
- `outputs/assistant_heldout_eval_OLD_PATCHED.csv`
- `outputs/assistant_heldout_manual_review_PREV_with_retry.csv`

Historical CSV-format note: H5's expected field was not quoted, so the first evaluator parsed it as `141`. The correction and saved-answer regrade follow.

## Historical follow-up: telemetry, ablation and held-out regrade

In these historical runs, `retry_attempted` and `retry_accepted` reported the general assistant-level retry, not RAG's separate citation-validation retry. `retry_used` meant attempted. Current results no longer contain these fields.

| Dev configuration | Correct | Routes | R4 | X1 | Retry attempted / accepted |
|---|---:|---:|---|---|---|
| A: new prompt, retry enabled | 15/15 | 15/15 | pass, no retry | pass, retry rejected | 1 / 0 |
| B: new prompt, retry disabled | 15/15 | 15/15 | pass, no retry | pass, no retry | 0 / 0 |
| C: old prompt, retry enabled | 14/15 | 15/15 | fail, retry accepted but omitted SQLcl | pass, retry rejected | 2 / 1 |

R4 passed without an assistant-level retry in A and B; C's accepted retry was incomplete. This one-run comparison is consistent with the new prompt helping R4, but stochastic runs do not establish the root cause. X1 passed in all three, so the responsible change is not isolated. R4 was the only score difference among the dev variants. Router and SQL prompt examples include exact or near-exact dev questions, so this is not an uncontaminated evaluation.

That held-out run scored 11/12, 12/12 routes, with H8-H10 attempting retries and none accepted; H4 was partial. Manual review: 11 full, 1 partial. Its saved answers and sources are identical to the preceding run. Regraded previous new and old-patched saved answers each score 11/12 and 12/12 routes; they showed no measured regression but did not prove retry generalization. The small held-out set was written by the same agent that changed the code and is not fully independent. Substring grading does not assess semantic or citation quality.

H5's expected field changed only from unquoted `141,000|49,000|92,000` to `"141,000|49,000|92,000"`; its comma-containing source note was also quoted without changing its text. SHA-256 before: `2B2AB31D578D25AFC5C9C55DF793CF06E5F30EC74D428876BB28EABFD0D18027`; after: `9EE10315CD7740A4EB32C734B4653F883E8173A2CA001572C4F2C2F5148A337D`. Both previous outputs' H5 answers contain all three values and pass when regraded using `eval_assistant.grade`. An intermediate regrade mistakenly included `Sources:` in the exact-refusal comparison; the previous and old-patched grading fields were corrected using the answer portion and route check. Saved answers were not regenerated.

Commands used for the follow-up, with each variant run once:

```powershell
Set-Location 'C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit'
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_test_questions.csv --out assistant_eval.csv
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_heldout_questions.csv --out assistant_heldout_eval.csv
Set-Location 'C:\Users\PC\.copilot\session-state\52b8c9b5-e41c-4f14-9c67-696af568292c\files\ablation_B'
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_test_questions.csv --out ablation_dev_B_no_retry.csv
Set-Location 'C:\Users\PC\.copilot\session-state\52b8c9b5-e41c-4f14-9c67-696af568292c\files\ablation_C'
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_test_questions.csv --out ablation_dev_C_old_prompt.csv
Set-Location 'C:\Users\PC\.copilot\session-state\52b8c9b5-e41c-4f14-9c67-696af568292c\files\old_patched_kit'
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_heldout_questions.csv --out assistant_heldout_eval_OLD_PATCHED.csv
```

The B and C output CSVs were copied to the kit's `outputs/`. These temporary variant paths are session-specific; preserve the saved CSVs for the recorded results.

## Historical held-out set and old-patched comparison

The held-out set contains:

- 4 requirements/setup paraphrases;
- 3 evidence-spreading 10-K/SH document questions;
- 3 unsupported fictional/factual/out-of-scope refusals;
- 2 direct-SQL sales questions.

The old-patched code did not improve the result. Both configurations were 11/12 automatically and route-accurate 12/12.

## Lessons and remaining limitations

- The old 15/15 used targeted R4 and X1 behavior; its necessity was not established.
- The generalized configuration scored 15/15 in this run; the ablation does not isolate X1's cause.
- The held-out set does not establish generalization beyond 12 questions.
- The substring grader can mark a partially correct answer as wrong.
- Manual review was needed because H4 contained only part of the source-supported answer.
- No threshold was selected or tuned because it was not needed for dev X1.

## Removing the retry

The Day 3 brief says to answer `NOT FOUND` when unsure. Retrying that refusal to push for an answer works against that rule, so the assistant-level refusal retry was removed. The first `NOT FOUND` is final and its retrieved hits are retained.

| Historical dev ablation | Correct / routes | R4 | X1 | Retries attempted / accepted |
|---|---|---|---|---|
| A: new prompt + retry | 15/15 / 15/15 | pass | pass | 1 / 0 |
| B: new prompt, no retry | 15/15 / 15/15 | pass | pass | 0 / 0 |
| C: old prompt + retry | 14/15 / 15/15 | fail | pass | 2 / 1 |

The stricter grounding instruction is a likely contributor to R4: A and B passed, while C failed. The cause is not proven because each configuration was run once; X1 passed all three, so its cause is not isolated. The previous held-out run attempted 3 retries and accepted none. The new comparison also tightens correction of non-exact refusals and uncited, unnumbered answers, so it is not solely a retry ablation.

| Saved run | Dev automatic / routes | Held-out automatic / routes | Held-out manual |
|---|---|---|---|
| Previous, with refusal retry | 15/15 / 15/15 | 11/12 / 12/12 | 11 full, 1 partial |
| Final, without refusal retry | 15/15 / 15/15 | 11/12 / 12/12 | 11 full, 1 partial, carried forward |

No answers, source lists, pass/fail results or routes changed in either set; elapsed times changed. H4 remained the only held-out automatic failure and manual partial. No manual judgments were redone because no held-out answers changed. The full row-by-row comparisons, including both answers and elapsed times, are `outputs/assistant_eval_comparison.csv` and `outputs/assistant_heldout_eval_comparison.csv`. Previous results and manual review are preserved under the `_PREV_with_retry.csv` names.

The small held-out set was written by the code-changing agent and graded by substrings, not independent semantic evaluation. SQL/router prompt examples mirror development questions, so the dev baseline is not uncontaminated. Matching scores do not prove generalization.

The separate RAG correction did not retry an exact uppercase `NOT FOUND`, but previously could retry lowercase or annotated `NOT FOUND` responses. It now normalizes a case-only refusal, fails closed on an output containing a non-exact `NOT FOUND` without retry, and only corrects invalid citations or unsupported numbers. An uncited, unnumbered answer fails without correction. It does not semantically recognize every possible refusal that omits `NOT FOUND`: a mocked response `I cannot answer [unknown].` triggered correction for the invalid citation.

Final one-run commands, from the kit directory:

```powershell
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_test_questions.csv --out assistant_eval.csv
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_heldout_questions.csv --out assistant_heldout_eval.csv
```

The held-out question file SHA-256 remained `9EE10315CD7740A4EB32C734B4653F883E8173A2CA001572C4F2C2F5148A337D`.

## Reproduction commands

```powershell
Set-Location 'C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit'

& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_test_questions.csv --out assistant_eval.csv
& 'D:\Anaconda\python.exe' -B -u experienced\eval_assistant.py --questions assistant_heldout_questions.csv --out assistant_heldout_eval.csv
```

The old-patched held-out run was performed in a temporary copy outside the working tree using the same held-out CSV and the updated reusable evaluator.

## Retry vs no retry experiment

Experiment only. The shipped code is unchanged and **NOT FOUND is still final**; the retry is not enabled anywhere in the repository.

**Method.** A copy of the kit in a temporary directory outside the repo was given the generalized retry from "General document retry" above: gate = passages retrieved and first answer exactly `NOT FOUND`; one retry with the question plus the unchanged suffix text (SHA-256 `a5bc5f24197569d03b9bc446e0028bde27a3c68b997df25768d7dbb3d67dc854`, recorded before any run); accepted only if nonempty, not `NOT FOUND`, not search-only, and valid under the citation/number checks of `rag.answer()`. One adaptation: the current `rag.py` raises `ValueError` on an invalid answer, so the variant records that as "rejected" instead of crashing. The variant is the current `rag.py` plus the retry, not the older historical configuration A. The no-retry baselines are the saved `outputs/assistant_eval.csv`, `outputs/assistant_heldout_eval.csv` and `outputs/assistant_user_eval.csv` (code files are older than these CSVs). One run per configuration per set, no reruns, no crashes. Commands (from a temp copy of the kit): `python -B experienced\eval_assistant.py --questions assistant_test_questions.csv --out ablation_retry_dev.csv` (and `assistant_heldout_questions.csv` -> `ablation_retry_heldout.csv`, `assistant_user_questions.csv` -> `ablation_retry_user.csv`).

The temporary retry produced no changed answers or observed fabricated answers; it added time on average in each saved set. The shipped behavior remains unchanged.

| Question set | Retries tried / accepted | Answers changed | Made-up answers observed | Mean seconds: without → with |
|---|---:|---:|---:|---:|
| Dev (15) | 1 / 0 | 0 | 0 | 17.3 → 18.0 |
| Held-out (12) | 3 / 0 | 0 | 0 | 22.4 → 26.4 |
| User (5) | 5 / 0 | 0 | 0 | 38.8 → 52.2 |

**Details:**

| Set | Variant | Answerable correct (auto = manual) | Answerable still refused | Should-refuse correctly refused | Fabricated | Retries attempted / accepted | Mean / max elapsed_s |
|---|---|---|---|---|---|---|---|
| Dev (14 answerable + X1) | no retry | 14/14 | 0 | 1/1 | 0 | 0 / 0 | 17.27 / 38.88 |
| Dev | retry | 14/14 | 0 | 1/1 | 0 | 1 / 0 | 17.96 / 45.07 |
| Held-out (9 answerable + H8, H9, H10) | no retry | 8/9 (H4 partial) | 0 | 3/3 | 0 | 0 / 0 | 22.41 / 35.21 |
| Held-out | retry | 8/9 (H4 partial) | 0 | 3/3 | 0 | 3 / 0 | 26.38 / 56.03 |
| User (3 answerable + U1, U5) | no retry | 0/3 | 3 (U2, U3, U4) | 2/2 | 0 | 0 / 0 | 38.84 / 72.42 |
| User | retry | 0/3 | 3 (U2, U3, U4) | 2/2 | 0 | 5 / 0 | 52.17 / 71.09 |

Every retry (X1, H8, H9, H10, U1-U5) returned `NOT FOUND` and was rejected. Every final answer and source list is identical to the no-retry run, so no answer changed and no manual re-review of changed answers was needed. Mean elapsed time rose 0.7 s (dev), 4.0 s (held-out) and 13.3 s (user) per set with retry on (latency is noisy: D1, which never retried, went 11.1 -> 16.9 s). The per-question review is in `outputs/ablation_retry_manual_review.csv`; the retrieval diagnosis is in `outputs/ablation_retry_diagnosis.csv`.

**Diagnosis of the nine first-answer NOT FOUND questions.** X1, H8, H9, H10 and U5: correct refusals (no supporting text exists; the retry could not help). U4: premise (autonomous/cloud/paths) absent from the README, so refusal is arguably correct and the expected value is questionable. U1: the supporting qualitative sentence ("We expect this upward trend to continue...") is in chunks #240/#241, which were not retrieved (retrieval miss), and the expected `NOT_FOUND` is questionable. U2: the evidence chunks `SH-README#0/#1` were retrieved at ranks 1-2 but the README has no limitations section; the four required substrings make the expected value too strict. U3: the 12%/34%/thereafter/$638 billion chunks (#292, #241) were retrieved at ranks 3-4, but the 67,357 chunk was not, and the source writes `12 %` while the expected value says `12%` (evidence split plus over-refusal plus grading mismatch). The retry query (question plus suffix) changed the top-5 for all nine questions and, for U3, dropped #292 and #241.

**Pre-stated rule.** (a) retry recovers at least one answerable question with a fully correct manual review: **FAIL** (0 accepted). (b) no should-refuse question becomes answered: **PASS**. (c) no accepted answer judged wrong or incomplete-as-complete: **PASS (vacuous, 0 accepted)**.

**Caveats.** The user set was written and seen before this experiment; all sets are small; expected answers were written by an agent, not independently; grading is by substrings (ALL parts must match, `eval_assistant.py:23-26`); one run per configuration; the variant differs from the historical configuration A; the result says nothing about questions outside these 32. This is not a claim of zero hallucinations.

## Independent user-written check (experiment only)

Five questions (U1-U5), written by the agent from the source text with agent-written expected answers, were run once before any tuning: recorded 2/5 (`outputs/assistant_user_eval.csv`). Verified reading (`eval/assistant_user_verify.md`; companion `eval/assistant_user_questions_REVIEW.md`; label "agent-classified from source search; spot-check the cited passages"): U1 retrieval miss and partly wrong expected NOT FOUND; U2 defensible refusal; U3 genuine miss (revenue chunks #267/#204 outside the top five; grader expects "12%", source has "12 %"); U4 and U5 correct refusals. Caveats: five questions, agent-written expected answers, substring grading, one run each. No fabricated answers were observed; this is not a hallucination-free claim.
