-- Run from the kit root on outputs\sh.duckdb, opened read_only=True.
-- All exports are new files under deck\analysis; source tables remain untouched.

COPY (
    SELECT COUNT(*) AS sales_rows, SUM(amount_sold) AS total_sales,
           COUNT(DISTINCT cust_id) AS buyers,
           COUNT(*) FILTER (WHERE profit IS NULL) AS costless_rows,
           SUM(amount_sold) FILTER (WHERE profit IS NULL) AS costless_sales,
           COUNT(*) FILTER (WHERE profit IS NOT NULL) AS costed_rows,
           SUM(profit) AS costed_profit
    FROM sales_enriched
) TO 'deck\analysis\control.csv' (HEADER, DELIMITER ',');

COPY (
    WITH dimensions AS (
        SELECT 'channel' AS dimension, channel_desc AS name, calendar_year AS yr, amount_sold
        FROM sales_enriched
        UNION ALL
        SELECT 'category', prod_category, calendar_year, amount_sold FROM sales_enriched
        UNION ALL
        SELECT 'country', country_name, calendar_year, amount_sold FROM sales_enriched
    ), yearly AS (
        SELECT dimension, name, yr, SUM(amount_sold) AS sales
        FROM dimensions GROUP BY dimension, name, yr
    ), paired AS (
        SELECT dimension, name, '2019-2020' AS period,
               SUM(sales) FILTER (WHERE yr = 2019) AS before_sales,
               SUM(sales) FILTER (WHERE yr = 2020) AS after_sales
        FROM yearly WHERE yr IN (2019, 2020) GROUP BY dimension, name
        UNION ALL
        SELECT dimension, name, '2021-2022',
               SUM(sales) FILTER (WHERE yr = 2021),
               SUM(sales) FILTER (WHERE yr = 2022)
        FROM yearly WHERE yr IN (2021, 2022) GROUP BY dimension, name
    ), changes AS (
        SELECT dimension, name, period, COALESCE(before_sales, 0) AS before_sales,
               COALESCE(after_sales, 0) AS after_sales,
               COALESCE(after_sales, 0) - COALESCE(before_sales, 0) AS change_dollars
        FROM paired
    )
    SELECT *, SUM(change_dollars) OVER (PARTITION BY dimension, period) AS total_change,
           100.0 * change_dollars /
               NULLIF(SUM(change_dollars) OVER (PARTITION BY dimension, period), 0)
               AS share_of_total_change_pct
    FROM changes ORDER BY period, dimension, change_dollars
) TO 'deck\analysis\sales_changes.csv' (HEADER, DELIMITER ',');

COPY (
    WITH costed AS (
        SELECT 'category' AS dimension, prod_category AS name, amount_sold, profit
        FROM sales_enriched WHERE profit IS NOT NULL
        UNION ALL
        SELECT 'channel', channel_desc, amount_sold, profit
        FROM sales_enriched WHERE profit IS NOT NULL
        UNION ALL
        SELECT 'year', CAST(calendar_year AS VARCHAR), amount_sold, profit
        FROM sales_enriched WHERE profit IS NOT NULL
    )
    SELECT dimension, name, COUNT(*) AS costed_rows, SUM(amount_sold) AS costed_sales,
           SUM(profit) AS profit, 100.0 * SUM(profit) / NULLIF(SUM(amount_sold), 0) AS margin_pct
    FROM costed GROUP BY dimension, name ORDER BY dimension, name
) TO 'deck\analysis\costed_margins.csv' (HEADER, DELIMITER ',');

COPY (
    SELECT calendar_year, prod_category, channel_desc, COUNT(*) AS costed_rows,
           SUM(amount_sold) AS costed_sales, SUM(profit) AS profit,
           100.0 * SUM(profit) / NULLIF(SUM(amount_sold), 0) AS margin_pct
    FROM sales_enriched WHERE profit IS NOT NULL
    GROUP BY calendar_year, prod_category, channel_desc
    ORDER BY calendar_year, prod_category, channel_desc
) TO 'deck\analysis\costed_margins_detail.csv' (HEADER, DELIMITER ',');

COPY (
    SELECT CASE WHEN promo_id = 999 THEN 'No promotion' ELSE 'Promotion' END AS promotion,
           COUNT(*) AS sales_rows, AVG(amount_sold) AS average_sale_per_row,
           COUNT(*) FILTER (WHERE profit IS NOT NULL) AS costed_rows,
           SUM(amount_sold) FILTER (WHERE profit IS NOT NULL) AS costed_sales,
           SUM(profit) AS profit,
           100.0 * SUM(profit) / NULLIF(SUM(amount_sold) FILTER (WHERE profit IS NOT NULL), 0)
               AS costed_margin_pct
    FROM sales_enriched GROUP BY promotion ORDER BY promotion
) TO 'deck\analysis\promotion_comparison.csv' (HEADER, DELIMITER ',');

COPY (
    SELECT c.channel_desc, COUNT(s.channel_id) AS sales_rows,
           COUNT(s.channel_id) FILTER (WHERE s.amount_sold = 0) AS zero_amount_rows,
           COALESCE(SUM(s.amount_sold), 0) AS total_sales
    FROM channels c LEFT JOIN sales_enriched s ON c.channel_id = s.channel_id
    WHERE c.channel_desc = 'Catalog' GROUP BY c.channel_desc
) TO 'deck\analysis\catalog.csv' (HEADER, DELIMITER ',');

COPY (
    WITH counts AS (
        SELECT (SELECT COUNT(*) FROM customers_clean) AS customers,
               (SELECT COUNT(DISTINCT cust_id) FROM sales_enriched) AS buyers
    )
    SELECT customers, buyers, customers - buyers AS nonbuyers,
           100.0 * (customers - buyers) / customers AS nonbuyer_pct
    FROM counts
) TO 'deck\analysis\customers.csv' (HEADER, DELIMITER ',');

-- This exactly mirrors experienced\02_sql_analysis.py:48-59, including
-- ordering by customer ID to break ties and the order of the CASE branches.
COPY (
    WITH rfm AS (
        SELECT cust_id, MAX(time_id) AS last_buy, COUNT(*) AS freq, SUM(amount_sold) AS spend
        FROM sales_enriched GROUP BY cust_id
    ), scored AS (
        SELECT *, NTILE(4) OVER (ORDER BY last_buy, cust_id) AS r,
                  NTILE(4) OVER (ORDER BY freq, cust_id) AS f,
                  NTILE(4) OVER (ORDER BY spend, cust_id) AS m
        FROM rfm
    ), segmented AS (
        SELECT *, CASE WHEN r + f + m >= 10 THEN 'Champions'
                       WHEN r + f + m >= 7 THEN 'Loyal'
                       WHEN r >= 3 THEN 'Promising' ELSE 'At risk' END AS segment
        FROM scored
    ), totals AS (
        SELECT segment, COUNT(*) AS customers, SUM(spend) AS sales
        FROM segmented GROUP BY segment
    )
    SELECT segment, customers, sales, 100.0 * sales / SUM(sales) OVER () AS revenue_share_pct,
           CASE segment
             WHEN 'Champions' THEN 'r+f+m >= 10'
             WHEN 'Loyal' THEN '7 <= r+f+m < 10'
             WHEN 'Promising' THEN 'r+f+m < 7 and r >= 3'
             ELSE 'r+f+m < 7 and r < 3'
           END AS definition
    FROM totals ORDER BY sales DESC
) TO 'deck\analysis\rfm_segments.csv' (HEADER, DELIMITER ',');

COPY (
    WITH revenue AS (
        SELECT 'country' AS dimension, country_name AS name, SUM(amount_sold) AS sales
        FROM sales_enriched GROUP BY country_name
        UNION ALL
        SELECT 'product', prod_name, SUM(amount_sold)
        FROM sales_enriched GROUP BY prod_name
    ), ranked AS (
        SELECT *, ROW_NUMBER() OVER (PARTITION BY dimension ORDER BY sales DESC, name) AS rank,
               SUM(sales) OVER (PARTITION BY dimension) AS total_sales
        FROM revenue
    )
    SELECT dimension, COUNT(*) AS top_n, SUM(sales) AS top_sales,
           MAX(total_sales) AS total_sales, 100.0 * SUM(sales) / MAX(total_sales) AS share_pct
    FROM ranked WHERE (dimension = 'country' AND rank <= 5)
                   OR (dimension = 'product' AND rank <= 10)
    GROUP BY dimension ORDER BY dimension
) TO 'deck\analysis\top_shares.csv' (HEADER, DELIMITER ',');
