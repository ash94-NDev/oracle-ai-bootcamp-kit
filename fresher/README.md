# Day 4: One Assistant — Fresher

## What It Does

`ask(question)` lowercases the question and checks for documentation keywords first, in this order: `table`, `column`, `schema`, `view`, `install`, `mean`, `version`. If any appears, it calls `answer(question)`.

Otherwise, it checks these data rules in order: `year`, `channel`, `country`, `category`, `product`, `region`. They group `AMOUNT_SOLD` by the matching field, convert totals to millions, and—for country and product—return the top five and top ten respectively. Anything not matched by those rules goes to `answer(question)`.

`answer(question)` searches sections of `docs/sh_README.md` with TF-IDF and uses up to three matching sections as sources. It asks Ollama’s `llama3.2` model to answer using those sources. If no sections match, it says it could not find the answer in the documents. If the model does not return a reply, it shows the matching sources in search-only mode.

## How to Run It

1. In VS Code, choose **File → Open Folder…** and open the `Oracle_AI_Bootcamp_Kit` project folder.
2. Select the local Python interpreter at `D:\Anaconda\python.exe`. In the notebook’s kernel picker, choose the matching local environment; the notebook metadata currently shows the kernel name `base`.
3. Open `fresher/04_assistant.ipynb`.
4. If packages are missing, run `D:\Anaconda\python.exe -m pip install -r requirements-fresher.txt` from the project folder.
5. Choose **Run All** and run the notebook top-to-bottom, including its 10-question test suite. The recorded result is `Score (both right path & right answer): 10 / 10`.

## Key Insights

- Yearly sales totals (millions): **2019 24.08**, **2020 22.22**, **2021 23.77**, **2022 28.14**.
- Channel sales totals (millions): **Direct Sales 57.88**, **Partners 26.35**, **Internet 13.71**, **Tele Sales 0.28**.
- The 10-question suite passed both its route and answer checks for all **10 / 10** questions.

## Limitation

Routing uses fixed keyword rules rather than interpreting the request. For example, `ask()` has no general `sales` or `total` data rule, so a broad “total sales” question without a recognized breakdown keyword falls through to document search. The notebook’s test helper recognizes broader data words than `ask()` does.
