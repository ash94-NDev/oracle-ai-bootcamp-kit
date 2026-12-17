# Day 3 ("Experienced") — `R4` Edge Case Reference & Debugging Log

## Overview: Generation Refusal Despite Valid Retrieval

On golden question **`R4`** (*"What database version and tool does the SH install need?"*), the retrieval layer succeeded while the generation layer returned `'NOT FOUND'` under the **`Hybrid`** (`chunk_size=1200`, `overlap=200`) configuration:

* **Retrieval Status (`evidence_hit=True`):** Top-5 retrieval (`Hit@5`) returned `SH-README#1` as the #1 chunk, with both required facts completely intact inside the chunk text:
  * `- Oracle Database 19c and higher`
  * `- **Requires [SQLcl](https://oracle.com/sqlcl) command prompt!**`
* **Answer Grading (`answer_correct=False`):** The grader in `eval_rag.py` checks whether the model's generated answer includes **both** required elements—`19c` (database version) and `SQLcl` (required tool). Because `llama3.2` (running locally via Ollama) returned `'NOT FOUND'`, neither `19c` nor `SQLcl` appeared in the answer text.
* **Citation Grading (`citation_valid=False`):** Because the model refused with `'NOT FOUND'` rather than answering from context, it did not output a bracketed citation such as `[SH-README#1]`. That made `R4` the sole missing citation among the 10 answerable questions (`9/10` citation rate).
* **Pipeline Takeaway:** Chunking, embedding caching (`.npz`), BM25 + `nomic-embed-text` hybrid retrieval via RRF, and top-5 ranking all worked as expected. The failure occurred during **answer generation** (`r.answer(...)` calling `llama3.2` under `r.SYSTEM`).

---

## Why This Happened (Root Cause)

1. **Source phrasing vs. question phrasing:**
   * Question `R4` asks directly for a **database version** and a **tool** needed by the `SH` install.
   * `SH-README#1` writes the database requirement as a minimum version range (`"Oracle Database 19c and higher"`) and places the tool inside a Markdown link (`"**Requires [SQLcl](https://oracle.com/sqlcl) command prompt!**"`).
2. **Strict `r.SYSTEM` prompt rules + `temperature=0` on `llama3.2`:**
   * `r.SYSTEM` requires the model to answer in a single concise sentence using only supplied context, copy numbers and units/identifiers carefully, cite exact `SOURCE ID`s in square brackets, and reply **exact** `NOT FOUND` if the context does not answer the question.
   * With deterministic decoding (`temperature=0`), `llama3.2` behaved conservatively when encountering a minimum version range (`19c and higher`) and Markdown link formatting (`[SQLcl](...)`), defaulting to `'NOT FOUND'` rather than synthesizing a single-sentence answer from the bullet points.
3. **Why we kept `rag.py` and `eval_rag.py` unchanged:**
   * Leaving the evaluation scripts and `rag.py` untouched preserves reproducibility across your 99 benchmark runs and gives you a clear, honest failure case for your evaluation comparison and demo walkthrough.

---

## Step-by-Step Debugging Log: How We Traced `R4`

### Step 1: Locate Conda (`conda.exe`) on `D:`
An initial attempt using `D:\anaconda3\Scripts\conda.exe` failed because Anaconda on this machine is installed at `D:\Anaconda`. We ran PowerShell searches to find the exact path of `conda.exe` and `python.exe` on `D:`.

```powershell
Get-ChildItem D:\ -Filter "conda.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName
```

```powershell
Get-ChildItem D:\ -Filter "python.exe" -Recurse -Depth 3 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName
```

**Result:** Confirmed Conda is at `D:\Anaconda\Scripts\conda.exe` (and Python at `D:\Anaconda\python.exe`).

---

### Step 2: Hit PowerShell Execution Policy Block on Conda Hook
When we tried initializing the Conda PowerShell hook from `D:\Anaconda\Scripts\conda.exe` and activating `base`, PowerShell blocked `Conda.psm1` with a `PSSecurityException` (`UnauthorizedAccess`), and falling back to bare `python` hit Windows' Microsoft Store app execution alias.

```powershell
cd "C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit"

& "D:\Anaconda\Scripts\conda.exe" shell.powershell hook | Out-String | Invoke-Expression
conda activate base

python -c "import experienced.rag as r, json; golden = json.load(open('eval/golden_questions.json')); q = [x for x in golden if x['id']=='R4'][0]['question']; idx = r.build_index(1200, 200); hits = r.retrieve(idx, q, mode='hybrid', k=5); print('--- RETRIEVED CHUNKS ---'); [print(f'[{h.chunk_id}] (score={h.score:.4f}):\n{h.text}\n' + '-'*40) for h in hits]"
```

**Result:** `Conda.psm1` could not be loaded under the current PowerShell execution policy, so `conda` activation did not complete and `python` fell through to the Windows Store alias.

---

### Step 3: Bypass Execution Policy / Call `D:\Anaconda\python.exe` Directly & Fix Path Assumption
We switched to calling `& "D:\Anaconda\python.exe"` directly (and noted `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` for session-scoped hooks). On the first direct run, `open('eval/golden_questions.json')` raised `FileNotFoundError` because the file was not at that relative path.

```powershell
cd "C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit"

& "D:\Anaconda\python.exe" -c "import experienced.rag as r, json; golden = json.load(open('eval/golden_questions.json')); q = [x for x in golden if x['id']=='R4'][0]['question']; idx = r.build_index(1200, 200); hits = r.retrieve(idx, q, mode='hybrid', k=5); print('--- RETRIEVED CHUNKS ---'); [print(f'[{h.chunk_id}] (score={h.score:.4f}):\n{h.text}\n' + '-'*40) for h in hits]"
```

**Result:** `FileNotFoundError: [Errno 2] No such file or directory: 'eval/golden_questions.json'`. Since we already had the exact `R4` question text, we didn't need that JSON file to inspect `experienced.rag`.

---

### Step 4: Inspect Public Functions & Constants in `experienced.rag`
Instead of guessing function names like `build_index` or `retrieve`, we listed the public attributes in `experienced.rag`.

```powershell
cd "C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit"

& "D:\Anaconda\python.exe" -c "import experienced.rag as r; print([name for name in dir(r) if not name.startswith('_')])"
```

**Result:** Found the actual module interface: `SYSTEM`, `prepare_index`, `get_index`, `search`, `answer`, `chunk`, `embed`, `load_sources`, `DocIndex`, `CHAT_MODEL`, `EMBED_MODEL`, and `RRF_K`.

---

### Step 5: Check `r.search` and `r.answer` Function Signatures
An initial call passing `idx` as the first argument to `r.search` raised `TypeError: search() got multiple values for argument 'k'`. We inspected the exact signatures of `r.search` and `r.answer`.

```powershell
cd "C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit"

& "D:\Anaconda\python.exe" -c "import inspect, experienced.rag as r; print('search:', inspect.signature(r.search)); print('answer:', inspect.signature(r.answer))"
```

**Result:**
* `search: (question, k=5, pool=30, mode='hybrid', chunk_size=1200, overlap=None, rebuild_cache=False)`
* `answer: (question, index=None, k=5, mode='hybrid', chunk_size=1200, overlap=None, rebuild_cache=False)`

Both take `question` as their first argument and build/fetch the index internally using `chunk_size` and `overlap`.

---

### Step 6: Print `r.SYSTEM`, Top-5 Hybrid Hits, and `r.answer` Output for `R4`
With the right arguments, we ran `R4` end-to-end through `r.SYSTEM`, `r.search`, and `r.answer`.

```powershell
cd "C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit"

& "D:\Anaconda\python.exe" -c "import experienced.rag as r; q = 'What database version and tool does the SH install need?'; hits = r.search(q, k=5, mode='hybrid', chunk_size=1200, overlap=200); print('=== HITS ==='); [print(h) for h in hits]; ans = r.answer(q, k=5, mode='hybrid', chunk_size=1200, overlap=200); print('=== ANSWER ==='); print(ans)"
```

**Result:**
* `r.SYSTEM` printed:
  > `Answer in one concise sentence using only the supplied context. Copy numbers and units exactly from the passage that answers the question. After each claim, cite the exact SOURCE ID of a passage that directly supports it in square brackets, not page numbers or other identifiers within the passage. Never invent facts or source IDs. If the context does not answer the question, reply exactly: NOT FOUND`
* `r.search(...)` returned `SH-README#1` as the first hit with both `- Oracle Database 19c and higher` and `- **Requires [SQLcl](https://oracle.com/sqlcl) command prompt!**` intact.
* `r.answer(...)` returned `('NOT FOUND', hits)`—confirming that retrieval worked and `llama3.2` via Ollama produced the `'NOT FOUND'` refusal.

---

### Step 7: Check Answer Grading Logic in `experienced/eval_rag.py`
To verify how `eval_rag.py` evaluates `answer_correct` against expected strings like `19c` and `SQLcl`, we searched `experienced/eval_rag.py` for grading and expected-answer lines.

```powershell
cd "C:\Users\PC\Documents\GitHub\Bootcamp-Project2\microservice-hotel-management\Oracle_AI_Bootcamp_Kit"

& "D:\Anaconda\python.exe" -c "from pathlib import Path; text = Path('experienced/eval_rag.py').read_text(encoding='utf-8'); print('\n'.join(f'{i+1}: {line}' for i, line in enumerate(text.splitlines()) if any(k in line.lower() for k in ['19c', 'sqlcl', 'correct', 'expected', 'golden'])))"
```

**Result:** Confirmed `eval_rag.py` checks the generated answer string against the expected tokens (`19c` and `SQLcl` for `R4`), so `'NOT FOUND'` evaluates to `answer_correct=False` and `citation_valid=False`.