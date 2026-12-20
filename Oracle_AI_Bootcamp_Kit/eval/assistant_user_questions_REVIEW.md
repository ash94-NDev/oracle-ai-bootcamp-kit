# Independent user-written check: review note

Companion note for `eval/assistant_user_questions.csv`. The CSV is **not edited**. This note records how the five user-written questions (U1-U5) read against the source text.

Label: **agent-classified from source search; spot-check the cited passages.** The reviewer (the agent) has not yet confirmed these passages by hand. The chunk IDs and offsets come from [assistant_user_verify.md](./assistant_user_verify.md).

Scope and caveats: five questions, the set was already seen before any tuning, expected answers were written by an agent from the source text, grading is by case-insensitive substrings (`experienced/eval_assistant.py:23-26`), and each question was run once.

## Tally side by side

| Measure | Recorded (original CSV) | Reviewed reading (this note) |
|---|---|---|
| Pass / total | 2/5 (U1 and U5 passed) | Not a re-grade. Recorded passes stand. U1 and U5 are correct refusals or partly correct. U2, U3, U4 failed the substring grader. |
| Substantive reading | n/a | U1 retrieval miss, expected answer partly wrong. U2 defensible refusal, expected answer too strict. U3 genuine miss. U4 correct refusal. U5 correct refusal. |

## Per question

| ID | Original expected answer | Recorded result | Verified source finding (locations and chunk IDs) | Reviewed classification | Grader issue |
|---|---|---|---|---|---|
| U1 | `NOT_FOUND` (capex guidance) | pass | The 10-K has historical capex figures and the qualitative sentence "We expect this upward trend to continue during fiscal 2027" (chunks #240/#241). It has no numeric future-year capex guidance. | Retrieval miss. Expected `NOT_FOUND` is partly wrong: the qualitative statement exists. | The pass comes from a refusal that does not match the source. |
| U2 | `19c\|SQLcl\|privileged user\|drop` (limitations) | fail | `SH-README#0` and `#1` were retrieved at ranks 1-2 and hold the install facts. The README has no limitations section. | Defensible refusal. The expected answer asks for all four substrings and is too strict. | Requires all four substrings; the refusal does not match the expected answer. |
| U3 | `638 billion\|67,357\|12%\|34%\|thereafter` | fail | RPO $638 billion: #241 and #292. "12 %" and "34 %" with "thereafter": #292. Caveats: #291/#292. Revenue "67,357": #267 and #204 (different chunk from the RPO passages). | Genuine miss. Evidence split across chunks beyond the top five. The assistant refused instead of giving the supported part. | The source writes `12 %` with a space, so the literal `12%` cannot match. |
| U4 | `19c\|SQLcl\|privileged user` (autonomous or cloud run) | fail | `SH-README#1` and `#0` were retrieved at ranks 1-2. The README has no autonomous, cloud or path statement, so the premise is absent. | Correct refusal (premise absent). Expected answer is questionable. | Expects README text that does not exist. |
| U5 | `NOT_FOUND` (third amendment) | pass | No "third amendment" in the sources. Credit agreement chunks #342/#340 were retrieved. | Correct refusal. | None. |

## Checks against the stated expectations

- U1: "We expect this upward trend to continue" exists and sits in #240/#241: **confirmed** (verify file, offset 241015). No numeric FY2027 capex guidance: **confirmed**.
- U3: revenue figure is not in the same chunk as the RPO passages: **confirmed** (#267/#204 vs #241/#292).

## Source for each number

- Chunk IDs and offsets: [assistant_user_verify.md](./assistant_user_verify.md).
- Recorded 2/5: `outputs/assistant_user_eval.csv`.
- Retry diagnosis per question: `outputs/ablation_retry_diagnosis.csv`.
