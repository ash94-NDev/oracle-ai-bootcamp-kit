# Data-quality log: TEMPLATE

*Fill in one row per issue. Reference the ID in your code comments, e.g. `# DQ-04: drop sales without a cost row`.*

# Data-quality log

| ID | Table.column | What is wrong (with numbers) | How I found it (code) | Decision | Impact on results |
|---|---|---|---|---|---|
| DQ-01 | `sales.AMOUNT_SOLD` | All 918,843 lines in `sales.csv` end with trailing spaces, so DuckDB loads `AMOUNT_SOLD` as `VARCHAR` | `DESCRIBE sales` and `SELECT amount_sold FROM sales LIMIT 1` | Trim whitespace and cast to `DECIMAL(10, 2)` during load | Enables exact decimal math; total `AMOUNT_SOLD` is `$98,205,831.21` |
| DQ-02 | `sales.QUANTITY_SOLD` | Every row in `sales` has `QUANTITY_SOLD = 1` (0 rows with `<> 1`) | `SELECT COUNT(*) FROM sales WHERE quantity_sold <> 1` | Treat row count as units sold | Quantity aggregations equal row counts in `sales` |
| DQ-03 | `sales.PROMO_ID` / `promotions` | `PROMO_ID = 999` ("NO PROMOTION") appears on 887,837 of 918,843 rows (~96.6%) with `9999-01-01` placeholder dates | `SELECT COUNT(*) FROM sales WHERE promo_id = 999` | Keep rows; never use `9999-01-01` in date math or tenure calculations | Avoids distorted date ranges and artificial promo comparisons |
| DQ-04 | `sales` vs. `costs` | 2,804 sales rows (`$366,554.96`) have no matching cost row; 916,039 rows match | `SELECT COUNT(*) FROM sales ANTI JOIN costs USING (prod_id, time_id, promo_id, channel_id)` | Keep inner join in `profits` (`916,039` rows); use `LEFT JOIN` in `sales_enriched` (`918,843` rows) | `profits` gives `$20.12M` profit on 916,039 rows; `sales_enriched` keeps all sales rows with `NULL` profit where cost is missing |
| DQ-05 | `customers.CUST_MARITAL_STATUS`, `customers.CUST_INCOME_LEVEL` | `CUST_MARITAL_STATUS` missing/blank on 17,506 rows; `CUST_INCOME_LEVEL` missing/blank on 41 rows (out of 55,500) | `COUNT(*) FILTER (WHERE col IS NULL OR TRIM(CAST(col AS VARCHAR)) = '')` on `customers` | Map null/blank values to `'unknown'` in `customers_clean` | Prevents dropped rows and separate null/blank buckets in grouping |
| DQ-06 | `customers.CUST_SRC_ID`, `customers.CUST_EFF_TO` | Both columns are completely empty/null across all 55,500 customer rows | Null/blank count check across all `customers` columns | Drop `CUST_SRC_ID` and `CUST_EFF_TO` in `customers_clean` | Cleaner schema with no dead columns |
| DQ-07 | `sales.CUST_ID` vs. `customers.CUST_ID` | Only 7,059 distinct `CUST_ID` values appear in `sales` out of 55,500 customers (~12.7%) | `SELECT COUNT(DISTINCT cust_id) FROM sales` | Distinguish total customers (55,500) from active buyers (7,059) | Prevents mislabeling all customers as buyers |
| DQ-08 | `channels` / `countries.COUNTRY_REGION` | Catalog channel has 0 sales; Middle East region totals `$903.83` | Channel and region sales sums (`ROUND(SUM(amount_sold), 2)`) | Report raw counts/dollars alongside percentages | Avoids misleading percentage spikes on tiny or zero segments |
| DQ-09 | `supplementary_demographics.HOUSEHOLD_SIZE` | Stored as text categories (`1`, `2`, `3`, `4-5`, `6-8`, `9+` — 6 distinct values), not numbers | `SELECT COUNT(DISTINCT household_size) FROM supplementary_demographics WHERE household_size IS NOT NULL` | Keep as a categorical text dimension | Prevents invalid numeric averages or ordering assumptions |
| DQ-10 | `supplementary_demographics.COMMENTS` | 4,295 comments exist with only 44 unique comment texts | `SELECT COUNT(DISTINCT comments) FROM supplementary_demographics WHERE comments IS NOT NULL AND TRIM(comments) <> ''` | Label the 44 unique texts once and join back | Faster, consistent comment classification without manual row-by-row tagging |

## Control totals after cleaning

| Check | Expected | Mine | OK? |
|---|---|---|---|
| Sales rows | 918,843 | 918,843 | OK |
| Total `AMOUNT_SOLD` | $98,205,831.21 | $98,205,831.21 | OK |
| Buyers | 7,059 | 7,059 | OK |
