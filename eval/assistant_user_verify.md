# U1/U3 source-text verification

## Method and cleaned-text preparation

I used `experienced/rag.py` directly, without calling the assistant or any retrieval/ranking method. Its `html_text()` cleanup parses the filing with BeautifulSoup, removes `script`, `style`, and `ix:header` tags, calls `get_text(" ")`, then collapses whitespace. I wrote that result to the temporary file `%TEMP%\oracle_user_verify\oracle_10k_fy2026.txt`; it is 418,937 characters. I mapped offsets to chunks using the repo's `rag.chunk(text, "10-K-FY2026", 1200, 200)` and the corpus order in `load_sources()` (SH README first, then the 10-K). These are source chunk memberships, not retrieval results.

The raw filing contains Inline XBRL spans. For example, the RPO amount is split across a `$` text span, an XBRL numeric span containing `638`, and a following ` billion` span. The percent values are likewise numeric XBRL spans followed by text containing `%`. The repo's `get_text(" ")` inserts a space between those text nodes, giving `$ 638 billion`, `12 %`, and `34 %` in cleaned text. The raw markup does not put a literal space between the numeric value and `%`; the inserted separator is from the repo's text extraction. The helper also retains text in hidden inline spans (including `13 to month 36`).

Offsets below are zero-based character offsets in the cleaned text. Snippets are exact excerpts from that text and are at most 25 words each.

## U3 — remaining performance obligations and revenue

| Claim | Verified | Snippet | Surrounding section heading | Cleaned-text offset | Chunk ID |
|---|---|---|---|---:|---|
| RPO total in MD&A | Yes | “Remaining performance obligations were $638 billion and $138 billion as of May 31, 2026 and 2025, respectively.” | MD&A — Remaining Performance Obligations from Contracts with Customers | 241945 | `10-K-FY2026#241` |
| RPO total repeated in Note 1 | Yes | “As of May 31, 2026, our remaining performance obligations were $ 638 billion” | Note 1 — Revenue Recognition — Remaining Performance Obligations from Contracts with Customers | 292462 | `10-K-FY2026#292` |
| Expected recognition over the first periods | Yes | “approximately 12 % as revenues over the next twelve months, 34 % over the subsequent month 13 to month 36” | Note 1 — Revenue Recognition — Remaining Performance Obligations from Contracts with Customers | 292573 | `10-K-FY2026#292` |
| Later period and thereafter | Yes | “34 % over the subsequent month 37 to month 60 and the remainder thereafter.” | Note 1 — Revenue Recognition — Remaining Performance Obligations from Contracts with Customers | 292682 | `10-K-FY2026#292` |
| Recognition caveat: seasonality and large-contract timing | Yes | “The volumes and amounts of customer contracts that we book and total revenues that we recognize are impacted by a variety of seasonal factors” | Note 1 — Revenue Recognition — Remaining Performance Obligations from Contracts with Customers | 291734 | `10-K-FY2026#291` |
| Recognition caveat: measurement changes over time | Yes | “These seasonal impacts and the timing of booking of large contracts influence how our remaining performance obligations change over time” | Note 1 — Revenue Recognition — Remaining Performance Obligations from Contracts with Customers | 292159 | `10-K-FY2026#291`, `10-K-FY2026#292` |
| Variable-consideration disclosure caveat | Yes | “We have elected the optional exemption to not disclose the variable consideration” | Note 1 — Revenue Recognition — Remaining Performance Obligations from Contracts with Customers | 291471 | `10-K-FY2026#291` |
| FY2026 total revenue | Yes | “Total revenues 67,357 57,399 52,961” (in millions) | Consolidated Statements of Operations | 267743 | `10-K-FY2026#267` |

**Chunk comparison:** the RPO total appears in `#241` (MD&A) and again in `#292` (Note 1); the timing percentages are in `#292`; the seasonality/variable-consideration caveats are in `#291`; and the consolidated-statement revenue figure is in `#267`. Thus revenue is in a different chunk from both RPO passages. The diagnosis file's named IDs `#267`, `#292`, and `#241` match the source chunks. `#267` is the consolidated statement; `#204` also contains the $67,357 million total in the MD&A geography/business tables. Neither revenue chunk was among U3's recorded top-five first-pass sources.

**Answerability and correct answer content:** U3 is answerable from the 10-K. It should state $638 billion RPO versus $67,357 million FY2026 revenue (about 9.47 times, calculated from those filing amounts), the expected recognition schedule (approximately 12% in the next 12 months, 34% in months 13–36, 34% in months 37–60, and the remainder thereafter), and that the schedule/point-in-time RPO amount is affected by seasonality, large-contract timing, foreign exchange, and other factors. Note 1 also says Oracle elected not to disclose certain variable consideration. The source phrases this as an expectation (“we expect to recognize”), not a guarantee.

**How to check U3 yourself (Ctrl+F in `docs/oracle_10k_fy2026.htm`):**
- `Remaining performance obligations were $638 billion` — MD&A, “Remaining Performance Obligations from Contracts with Customers”.
- `approximately` — Note 1, “Remaining Performance Obligations from Contracts with Customers”; inspect the XBRL spans around the percentages.
- `remainder thereafter` — same Note 1 subsection.
- `seasonal factors and the timing of booking of large contracts` — same Note 1 subsection.
- `optional exemption to not disclose the variable consideration` — same Note 1 subsection.
- `CONSOLIDATED STATEMENTS OF OPERATIONS` or `Total revenues` — consolidated statements; the statement labels amounts in millions.

## U1 — capex statements and guidance

| Claim / classification | Verified | Snippet (cleaned text) | Surrounding section heading | Cleaned-text offset | Chunk ID |
|---|---|---|---|---:|---|
| Historical capex figures | Yes — historical | “Cash used for capital expenditures increased from $21.2 billion in fiscal 2025 to $55.7 billion in fiscal 2026” | MD&A — Other Matters — Capital Expenditures | 240852 | `10-K-FY2026#240` |
| Forward-looking direction | Yes — qualitative, not a numeric forecast | “We expect this upward trend to continue during fiscal 2027 and in the following fiscal years as we increase our existing data center capacity” | MD&A — Other Matters — Capital Expenditures | 241015 | `10-K-FY2026#240`, `10-K-FY2026#241` |
| Continued cloud capacity buildout | Yes — qualitative, not a numeric forecast | “and establish data centers in new geographic locations in order to meet current and expected customer demand for our cloud offerings.” | MD&A — Other Matters — Capital Expenditures | 241015 | `10-K-FY2026#240`, `10-K-FY2026#241` |
| Liquidity for committed capex | Yes — forward-looking liquidity statement | “will be sufficient to meet our working capital, committed capital expenditures and contractual obligations for at least the next twelve months.” | MD&A — Other Matters — Capital Expenditures | 241291 | `10-K-FY2026#241` |
| Discretionary capex timing | Yes — flexibility caveat | “we have flexibility in managing the timing of certain discretionary capital expenditures.” | MD&A — Other Matters — Capital Expenditures | 241782 | `10-K-FY2026#241` |
| Conditional data-center commitments and capex risk | Yes — risk disclosure, not guidance | “we could be locked into multi-year commitments for excess data center space and related capital expenditures” | Risk Factors — data-center capacity/customer-demand risk | 81679 | `10-K-FY2026#81` |
| Retrofit/incremental capex risk | Yes — risk disclosure, not guidance | “evolving customer requirements and technological changes in data center design and equipment may require retrofits or other incremental capital expenditures” | Risk Factors — data-center technology and infrastructure risk | 87128 | `10-K-FY2026#86`, `10-K-FY2026#87` |
| Expected future data-center leases and supplier commitments | Yes — qualitative forward-looking commitment, not guidance | “we have entered, and expect to continue to enter, into long-term lease commitments with third-party data center providers” | Risk Factors — data-center capacity and infrastructure | 81062 | `10-K-FY2026#80`, `10-K-FY2026#81` |
| Cloud buildout risk | Yes — qualitative risk, not capex guidance | “If our cloud infrastructure buildout takes longer than expected, our cloud revenue forecasts will be affected.” | Risk Factors — cloud infrastructure buildout | 146024 | `10-K-FY2026#145`, `10-K-FY2026#146` |
| Capex timing/amount uncertainty | Yes — risk disclosure, not guidance | “changes in the timing and amount of our capital expenditures, which may vary materially from changes to supplier pricing, tariffs and supply chain and construction timelines.” | Risk Factors — quarterly-results variability | 146565 | `10-K-FY2026#146` |
| Possible financing for future capex | Yes — conditional financing statement, not guidance | “We may incur additional indebtedness from time to time to finance capital expenditures, future investments or acquisitions” | Risk Factors — liquidity and financing | 151929 | `10-K-FY2026#151` |
| Debt proceeds could fund capex | Yes — potential use of proceeds, not guidance | “We issued the Mandatory Convertible Preferred Stock and the senior notes for general corporate purposes, which may include capital expenditures” | Debt and preferred-securities disclosure | 238020 | `10-K-FY2026#237`, `10-K-FY2026#238` |
| Future repurchase cash needs may include capex | Yes — capital-allocation caveat, not guidance | “the pace of any future repurchase activity will depend on factors such as our working capital needs, our cash requirements for capital expenditures” | Stock repurchase disclosure | 176722; 239062; 361510 | `10-K-FY2026#176`; `#238`, `#239`; `#361` |
| Discretionary capex timing also depends on liquidity | Yes — timing caveat | “For discretionary capital expenditures, the timing of such expenditures can be adjusted based on our liquidity position and access to additional financing.” | Note 1 — Concentrations of Risk | 303281 | `10-K-FY2026#303` |
| Preferred-stock proceeds could fund capex | Yes — potential use of proceeds, not guidance | “The proceeds from the issuance of Mandatory Convertible Preferred Stock will be used for general corporate purposes, which may include capital expenditures” | Notes to Consolidated Financial Statements — preferred stock | 357354 | `10-K-FY2026#357` |
| ATM proceeds could fund capex | Yes — conditional use of proceeds, not guidance | “The proceeds from offerings under the ATM Program, if any, will be used for general corporate purposes, which may include capital expenditures” | Notes to Consolidated Financial Statements — ATM Program | 360666 | `10-K-FY2026#360` |
| Higher hardware purchases for cloud infrastructure | Yes — purchasing/availability risk, not guidance | “we have in some instances responded to such shortages by committing to higher purchases and balances of hardware products” | Risk Factors — supplier capacity and cloud infrastructure | 89128 | `10-K-FY2026#88`, `10-K-FY2026#89` |
| Resulting excess/obsolescence risk and future impacts | Yes — risk disclosure, not guidance | “While this permits us to secure cloud infrastructure capacity, it has increased excess and obsolescence risk” | Risk Factors — supplier capacity and cloud infrastructure | 89627 | `10-K-FY2026#89` |
| Future data-center lease commitments | Yes — numeric commitments, not guidance | “we had $ 260 billion of additional lease commitments, substantially all related to data center arrangements” | Note 9 — Leases, Other Commitments and Certain Contingencies — Leases | 354526 | `10-K-FY2026#354` |
| Lease commencement window | Yes — future timing, not guidance | “expected to commence between the first quarter of fiscal 2027 and fiscal 2029” | Note 9 — Leases, Other Commitments and Certain Contingencies — Leases | 354654 | `10-K-FY2026#354` |
| Future power-related obligations | Yes — numeric obligations, not guidance | “primarily related to data center power arrangements” | Note 9 — Leases, Other Commitments and Certain Contingencies — Unconditional Obligations | 355500 | `10-K-FY2026#355` |
| Power-related obligations total | Yes — numeric obligations, not guidance | “Total $ 13,309” (in millions) | Note 9 — Leases, Other Commitments and Certain Contingencies — Unconditional Obligations | 355689 | `10-K-FY2026#355` |
| Future cloud-infrastructure commitment | Yes — numeric commitment, not guidance | “we entered into an additional $ 19 billion of unconditional purchase commitments for cloud infrastructure assets” | Note 9 — Leases, Other Commitments and Certain Contingencies — Unconditional Obligations | 355936 | `10-K-FY2026#355` |
| Commitment timing and term | Yes — contractual commitment, not guidance | “that commence in fiscal 2027 and have a term of five years.” | Note 9 — Leases, Other Commitments and Certain Contingencies — Unconditional Obligations | 356077 | `10-K-FY2026#355`, `10-K-FY2026#356` |

The 10-K also labels statements about future capital expenditures as forward-looking statements (Ctrl+F `All statements other than statements of historical fact`, offset 6496, `10-K-FY2026#6`). The rows above cover the future-looking capex/cloud-infrastructure investment passages and related risk/funding statements; historical cash-flow table repetitions are not future-looking. Search results for “guidance” and “outlook” did not identify a future-year numeric capex guidance amount or a stated change to such guidance. The $19 billion disclosure is an unconditional purchase commitment made subsequent to May 31, 2026, not a capex guidance figure.

**Check of the two specific claims:**
1. **“We expect this upward trend to continue” exists and is in chunks #240/#241:** verified. Its cleaned-text offset is 241015; the sentence crosses the 1,000-character chunk boundary.
2. **No numeric future-year capex guidance:** verified as phrased. The filing has no numeric FY2027 (or later) capex forecast/guidance in the searched capex discussion; it does have a qualitative expectation of continued increases and the separate $19 billion cloud-infrastructure purchase commitment.

**U1 expected value:** `NOT_FOUND` is **partly wrong**. The filing does not state a numeric future capex forecast or a change to formal capex guidance, but it does not contain only historical figures: it expressly expects the upward capex trend to continue into FY2027 and later, as data-center capacity expands. A correct answer should distinguish the absence of a numeric guidance change from that qualitative forward-looking statement, and should not call the $19 billion commitment “guidance.”

**How to check U1 yourself (Ctrl+F in `docs/oracle_10k_fy2026.htm`):**
- `Capital Expenditures` — MD&A, Other Matters.
- `We expect this upward trend to continue` — the same Capital Expenditures paragraph.
- `committed capital expenditures` and `discretionary capital expenditures` — the same MD&A subsection.
- `multi-year commitments for excess data center space` — Risk Factors, data-center capacity/customer-demand risk.
- `incremental capital expenditures` — Risk Factors, data-center technology/infrastructure risk.
- `cloud infrastructure buildout takes longer than expected` — Risk Factors, cloud infrastructure buildout.
- `expect to continue to enter, into long-term lease commitments` — Risk Factors, data-center capacity/infrastructure.
- `timing and amount of our capital expenditures` — Risk Factors, quarterly-results variability.
- `We may incur additional indebtedness from time to time to finance capital expenditures` — Risk Factors, liquidity and financing.
- `which may include capital expenditures` — Ctrl+F through debt/preferred-stock and ATM disclosures for potential uses of proceeds.
- `cash requirements for capital expenditures` — stock repurchase disclosures (repeated in several sections).
- `For discretionary capital expenditures, the timing of such expenditures can be adjusted` — Notes to Consolidated Financial Statements, infrastructure investments.
- `committing to higher purchases and balances of hardware products` — Risk Factors, supplier capacity/cloud infrastructure.
- `$ 260 billion of additional lease commitments` — Notes to Consolidated Financial Statements, lease commitments.
- `primarily related to data center power arrangements` and `Total $ 13,309` — Notes to Consolidated Financial Statements, Unconditional Obligations.
- `unconditional purchase commitments for cloud infrastructure assets` — Notes to Consolidated Financial Statements, Unconditional Obligations.
- `guidance` and `outlook` — use Ctrl+F to check for any relevant capex/future-year disclosure; the matches in this filing are unrelated to numeric capex guidance.

## Grader detail

The `eval/assistant_user_questions.csv` U3 expected value is exactly:

```text
638 billion|67,357|12%|34%|thereafter
```

In the cleaned text, the source writes `12 %` and `34 %`; therefore the literal substrings `12%` and `34%` do **not** match. The evaluator's `grade()` splits expected values on `|` and requires **all** substrings to occur (`experienced/eval_assistant.py`, lines 23–26). This makes the U3 expected value too strict for its exact-string substring grader.

## Corrections to earlier claims

- **U1:** The earlier diagnosis is confirmed: the qualitative FY2027-and-later trend statement is in `#240/#241`, absent from U1's recorded top-five first-pass sources; the expected `NOT_FOUND` is questionable/partly wrong. There is still no numeric future-year capex guidance in the searched passages.
- **U3:** The diagnosis's cited source chunks are confirmed: `#241` and `#292` contain RPO figures, and `#267` (also `#204`) contains $67,357 million revenue. The revenue chunk is separate and was not in U3's recorded top five. The `12 %` versus `12%` grading mismatch is confirmed.
- No other claim in `outputs/ablation_retry_diagnosis.csv` or the retry-experiment documentation about U1/U3 is contradicted by these source-text checks.
