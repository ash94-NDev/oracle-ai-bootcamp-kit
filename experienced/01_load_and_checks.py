"""Day 1 (experienced) - STARTER: load Oracle's SH data into DuckDB and check its quality.

    python experienced/01_load_and_checks.py

TODO (see the bootcamp plan, Day 1):
  1. Add a check for every data quirk DQ-01 ... DQ-10 (README "Data quirks" table).
  2. Create a view customers_clean (drop the two empty columns, 'unknown' for missing values).
  3. Create a view sales_enriched: one wide row per sale with year, product, channel, country and profit.
     The Day 4 assistant writes its SQL against this view.
"""
from pathlib import Path

import duckdb

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DATA, OUT = ROOT / "data" / "oracle_sh", ROOT / "outputs"
OUT.mkdir(exist_ok=True)
con = duckdb.connect(str(OUT / "sh.duckdb"))

TABLES = ["sales", "costs", "customers", "products", "channels", "countries",
          "promotions", "times", "supplementary_demographics"]
for t in TABLES:
    con.execute(f"CREATE OR REPLACE TABLE {t} AS SELECT * FROM read_csv_auto('{(DATA / f'{t}.csv').as_posix()}')")

print(con.sql("DESCRIBE sales").df())    # AMOUNT_SOLD is VARCHAR - why?
print(con.execute("SELECT amount_sold FROM sales LIMIT 1").fetchall())   # trailing spaces!

con.execute("""CREATE OR REPLACE TABLE sales AS
    SELECT * REPLACE (CAST(TRIM(amount_sold) AS DECIMAL(10, 2)) AS amount_sold) FROM sales""")


def one(sql):
    # fetchall() finishes the result; DuckDB 2.x refuses new work while a fetchone() result is open
    return con.execute(sql).fetchall()[0][0]


checks = {
    "sales rows":                  (one("SELECT COUNT(*) FROM sales"), 918843),
    "total amount_sold":           (float(one("SELECT SUM(amount_sold) FROM sales")), 98205831.21),
    "duplicate customer ids":      (one("SELECT COUNT(*) - COUNT(DISTINCT cust_id) FROM customers"), 0),
    "sales with unknown customer": (one("SELECT COUNT(*) FROM sales ANTI JOIN customers USING (cust_id)"), 0),
    "sales with no cost row":      (one("SELECT COUNT(*) FROM sales ANTI JOIN costs "
                                        "USING (prod_id, time_id, promo_id, channel_id)"), 2804),
    "rows where quantity != 1":    (one("SELECT COUNT(*) FROM sales WHERE quantity_sold <> 1"), 0),
    # TODO 1: add checks for DQ-03 and DQ-05 ... DQ-10
    "DQ-03 promo 999 rows":        (one("SELECT COUNT(*) FROM sales WHERE promo_id = 999"), 887837),
    "DQ-05 missing marital":       (one("SELECT COUNT(*) FROM customers WHERE cust_marital_status IS NULL OR TRIM(CAST(cust_marital_status AS VARCHAR)) = ''"), 17506),
    "DQ-05 missing income":        (one("SELECT COUNT(*) FROM customers WHERE cust_income_level IS NULL OR TRIM(CAST(cust_income_level AS VARCHAR)) = ''"), 41),
    "DQ-06 empty cust_src_id":     (one("SELECT COUNT(*) FROM customers WHERE cust_src_id IS NULL OR TRIM(CAST(cust_src_id AS VARCHAR)) = ''"), 55500),
    "DQ-06 empty cust_eff_to":     (one("SELECT COUNT(*) FROM customers WHERE cust_eff_to IS NULL OR TRIM(CAST(cust_eff_to AS VARCHAR)) = ''"), 55500),
    "DQ-07 distinct buyers":       (one("SELECT COUNT(DISTINCT cust_id) FROM sales"), 7059),
    "DQ-08 middle east sales":     (float(one("SELECT ROUND(SUM(s.amount_sold), 2) FROM sales s JOIN customers cu USING (cust_id) JOIN countries co USING (country_id) WHERE LOWER(co.country_region) LIKE '%middle east%'")), 903.83),
    "DQ-09 distinct hh_size":      (one("SELECT COUNT(DISTINCT household_size) FROM supplementary_demographics WHERE household_size IS NOT NULL"), 6),
    "DQ-10 unique comments":       (one("SELECT COUNT(DISTINCT comments) FROM supplementary_demographics WHERE comments IS NOT NULL AND TRIM(comments) <> ''"), 44),
}
for name, (got, expected) in checks.items():
    print("OK " if got == expected else "BAD", f"{name}: {got} (expected {expected})")

# Same logic as Oracle's PROFITS view (inner join drops the 2,804 rows without cost)
con.execute("""CREATE OR REPLACE VIEW profits AS
    SELECT s.*, c.unit_cost, c.unit_price,
           c.unit_cost * s.quantity_sold                 AS total_cost,
           s.amount_sold - c.unit_cost * s.quantity_sold AS profit
    FROM sales s JOIN costs c USING (prod_id, time_id, promo_id, channel_id)""")
print(con.sql("SELECT COUNT(*) AS n_rows, ROUND(SUM(profit) / 1e6, 2) AS profit_m FROM profits").df())

# TODO 2: CREATE OR REPLACE VIEW customers_clean AS ...
con.execute("""CREATE OR REPLACE VIEW customers_clean AS
    SELECT
        * EXCLUDE (cust_src_id, cust_eff_to, cust_marital_status, cust_income_level),
        COALESCE(NULLIF(TRIM(CAST(cust_marital_status AS VARCHAR)), ''), 'unknown') AS cust_marital_status,
        COALESCE(NULLIF(TRIM(CAST(cust_income_level AS VARCHAR)), ''), 'unknown') AS cust_income_level
    FROM customers""")
# TODO 3: CREATE OR REPLACE VIEW sales_enriched AS ...   (must still have 918,843 rows!)
con.execute("""CREATE OR REPLACE VIEW sales_enriched AS
    SELECT
        s.prod_id,
        s.cust_id,
        s.time_id,
        s.channel_id,
        s.promo_id,
        s.quantity_sold,
        s.amount_sold,
        t.calendar_year,
        t.calendar_quarter_desc,
        t.calendar_month_number,
        p.prod_name,
        p.prod_category,
        p.prod_subcategory,
        ch.channel_desc,
        ch.channel_class,
        co.country_name,
        co.country_region,
        c.unit_cost,
        c.unit_price,
        CASE
            WHEN c.unit_cost IS NOT NULL
            THEN s.amount_sold - (c.unit_cost * s.quantity_sold)
        END AS profit
    FROM sales s
    LEFT JOIN times t
        ON s.time_id = t.time_id
    LEFT JOIN products p
        ON s.prod_id = p.prod_id
    LEFT JOIN channels ch
        ON s.channel_id = ch.channel_id
    LEFT JOIN customers cu
        ON s.cust_id = cu.cust_id
    LEFT JOIN countries co
        ON cu.country_id = co.country_id
    LEFT JOIN costs c
        ON s.prod_id = c.prod_id
       AND s.time_id = c.time_id
       AND s.promo_id = c.promo_id
       AND s.channel_id = c.channel_id""")

print(con.sql("SELECT COUNT(*) AS enriched_rows, COUNT(profit) AS rows_with_profit FROM sales_enriched").df())
con.close()
