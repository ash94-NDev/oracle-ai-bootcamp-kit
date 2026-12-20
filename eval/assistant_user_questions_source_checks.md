# User-question source checks

Expected answers below were grounded directly in `docs/sh_README.md` and
`docs/oracle_10k_fy2026.htm`; they were not authored from assistant responses.
The pipe-separated expected fragments are all required by the evaluator.

| ID | Source check and expected-answer basis |
| --- | --- |
| U1 | The 10-K discusses capital expenditures in forward-looking risk language and states that Oracle has flexibility in timing certain discretionary capital expenditures. It does not report a change in cloud-infrastructure capex guidance or identify such guidance as historical-only. Because the asked-for guidance change is not established by the source, expected answer is `NOT_FOUND`; this does not assert that the report contains only historical figures. |
| U2 | `sh_README.md`, “Install Instruction” and “Dependencies and Requirements” (lines 19–35): Oracle Database 19c and higher; SQLcl is required; scripts require a privileged user with rights to create and drop another user. If `SH` already exists, installation removes/drops it and installs a fresh schema (lines 21–35). Expected fragments: `19c`, `SQLcl`, `privileged user`, and `drop`. |
| U3 | The 10-K section “Remaining Performance Obligations from Contracts with Customers” reports $638 billion as of May 31, 2026. Its consolidated results report fiscal 2026 total revenues of $67,357 million. These figures imply RPO was about 9.5 times fiscal 2026 revenue (derived from the two reported figures). Note 1’s RPO discussion says approximately 12% is expected to be recognized as revenue over the next 12 months, 34% over months 13–36, 34% over months 37–60, and the remainder thereafter. It also notes RPO changes over time and that foreign-exchange fluctuations and other factors influence the amount reported at a point in time. Expected fragments use the reported values and recognition schedule. |
| U4 | `sh_README.md`, “Dependencies and Requirements” (lines 30–35), requires Oracle Database 19c or higher, SQLcl, and a privileged user with rights to create and drop another user. The install instructions say the default database tablespace is used if no tablespace is entered and that an existing `SH` schema is dropped/replaced (lines 21–27). The README does not state whether Autonomous/cloud database deployments are supported or whether paths need modification. Expected answer uses the documented setup caveat; it does not claim support for those scenarios. |
| U5 | The 10-K’s “Recent Financing Activities: Revolving Credit Agreement” says that in March 2026 Oracle terminated an existing $6.0 billion five-year agreement and entered a new $10.0 billion five-year agreement. The source does not identify a “third amendment” or give its exact effective date. Therefore expected answer is `NOT_FOUND`; the month of the new agreement is not substituted for the requested amendment date. |

## Evaluator schema inspected

`eval/assistant_test_questions.csv` header: `id,question,route,expected`.
The new CSV preserves these exact column names and order. The evaluator treats
pipe-separated expected fragments as required substrings and recognizes
`NOT_FOUND` as an exact refusal expectation.
