-- Independent reference queries for questions_100.csv.
-- Execute against the project outputs\sh.duckdb database, using sales_enriched.
-- Each query returns the answer to the corresponding SQL question.

-- SQL01
SELECT SUM(amount_sold) AS total_sales FROM sales_enriched;

-- SQL02
SELECT COUNT(*) AS sale_rows FROM sales_enriched;

-- SQL03
SELECT COUNT(DISTINCT cust_id) AS buyers FROM sales_enriched;

-- SQL04
SELECT COUNT(DISTINCT channel_desc) AS channels FROM sales_enriched;

-- SQL05
SELECT MIN(calendar_year) AS earliest_year FROM sales_enriched;

-- SQL06
SELECT MAX(calendar_year) AS latest_year FROM sales_enriched;

-- SQL07
SELECT COUNT(DISTINCT country_name) AS countries FROM sales_enriched;

-- SQL08
SELECT SUM(quantity_sold) AS units FROM sales_enriched;

-- SQL09
SELECT calendar_year, SUM(amount_sold) AS sales FROM sales_enriched GROUP BY calendar_year ORDER BY sales DESC LIMIT 1;

-- SQL10
SELECT prod_category, SUM(amount_sold) AS sales FROM sales_enriched GROUP BY prod_category ORDER BY sales DESC LIMIT 1;

-- SQL11
SELECT channel_desc, SUM(amount_sold) AS sales FROM sales_enriched GROUP BY channel_desc ORDER BY sales DESC LIMIT 1;

-- SQL12
SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE promo_id = 999) / COUNT(*), 1) AS no_promotion_pct FROM sales_enriched;

-- SQL13
SELECT SUM(amount_sold) AS sales FROM sales_enriched WHERE calendar_year = 2022;

-- SQL14
SELECT SUM(amount_sold) AS sales FROM sales_enriched WHERE country_name = 'Germany' AND calendar_year = 2021;

-- SQL15
SELECT channel_desc, SUM(amount_sold) AS sales FROM sales_enriched WHERE country_name = 'Germany' AND calendar_year = 2022 GROUP BY channel_desc ORDER BY sales DESC LIMIT 1;

-- SQL16
SELECT SUM(quantity_sold) AS units FROM sales_enriched WHERE prod_category = 'Tennis' AND calendar_year = 2020;

-- SQL17
SELECT country_name, COUNT(DISTINCT cust_id) AS buyers FROM sales_enriched WHERE calendar_year = 2021 GROUP BY country_name ORDER BY buyers DESC LIMIT 1;

-- SQL18
SELECT prod_name, SUM(amount_sold) AS sales FROM sales_enriched WHERE country_name = 'Canada' AND calendar_year = 2022 GROUP BY prod_name ORDER BY sales DESC LIMIT 1;

-- SQL19
SELECT ROUND(AVG(amount_sold), 2) AS average_amount FROM sales_enriched WHERE calendar_year = 2022;

-- SQL20
SELECT channel_desc, SUM(amount_sold) AS sales FROM sales_enriched WHERE calendar_year = 2022 AND channel_desc IN ('Direct Sales', 'Internet') GROUP BY channel_desc ORDER BY sales DESC;

-- SQL21
SELECT prod_category, SUM(amount_sold) AS sales FROM sales_enriched WHERE channel_desc = 'Internet' GROUP BY prod_category ORDER BY sales DESC LIMIT 1;

-- SQL22
SELECT COUNT(DISTINCT cust_id) AS buyers FROM sales_enriched WHERE country_name = 'Japan' AND calendar_year = 2020;

-- SQL23
SELECT calendar_year, SUM(amount_sold) AS sales FROM sales_enriched WHERE country_name = 'France' GROUP BY calendar_year ORDER BY sales DESC LIMIT 1;

-- SQL24
SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE promo_id <> 999) / COUNT(*), 1) AS promoted_rows_pct FROM sales_enriched WHERE calendar_year = 2022;

-- SQL25
WITH annual AS (SELECT calendar_year, SUM(amount_sold) AS sales FROM sales_enriched GROUP BY calendar_year),
changes AS (SELECT calendar_year, sales - LAG(sales) OVER (ORDER BY calendar_year) AS increase FROM annual)
SELECT calendar_year, increase FROM changes WHERE increase IS NOT NULL ORDER BY increase DESC LIMIT 1;

-- SQL26
WITH country_sales AS (SELECT country_name, SUM(amount_sold) AS sales FROM sales_enriched WHERE calendar_year = 2022 GROUP BY country_name)
SELECT country_name, sales FROM country_sales ORDER BY sales DESC LIMIT 2;

-- SQL27
WITH annual AS (SELECT calendar_year, SUM(amount_sold) AS sales FROM sales_enriched WHERE prod_category = 'Golf' GROUP BY calendar_year)
SELECT ROUND(100.0 * (MAX(sales) FILTER (WHERE calendar_year = 2022) - MAX(sales) FILTER (WHERE calendar_year = 2021)) / MAX(sales) FILTER (WHERE calendar_year = 2021), 1) AS pct_change FROM annual;

-- SQL28
SELECT prod_category, SUM(amount_sold) AS sales FROM sales_enriched WHERE country_name = 'Germany' AND calendar_year IN (2021, 2022) GROUP BY prod_category ORDER BY sales DESC LIMIT 1;

-- SQL29
SELECT channel_desc, ROUND(100.0 * SUM(amount_sold) / SUM(SUM(amount_sold)) OVER (), 1) AS revenue_share_pct FROM sales_enriched WHERE calendar_year = 2022 GROUP BY channel_desc ORDER BY revenue_share_pct DESC LIMIT 1;

-- SQL30
WITH annual AS (SELECT calendar_year, COUNT(DISTINCT cust_id) AS buyers FROM sales_enriched WHERE country_name = 'Canada' GROUP BY calendar_year)
SELECT calendar_year, buyers FROM annual ORDER BY buyers DESC LIMIT 1;

-- SQL31
WITH category_sales AS (SELECT prod_category, calendar_year, SUM(amount_sold) AS sales FROM sales_enriched WHERE calendar_year IN (2021, 2022) GROUP BY prod_category, calendar_year),
changes AS (SELECT prod_category, MAX(sales) FILTER (WHERE calendar_year = 2022) - MAX(sales) FILTER (WHERE calendar_year = 2021) AS increase FROM category_sales GROUP BY prod_category)
SELECT prod_category, increase FROM changes ORDER BY increase DESC LIMIT 1;

-- SQL32
SELECT country_name, COUNT(DISTINCT cust_id) AS buyers FROM sales_enriched WHERE calendar_year = 2022 AND channel_desc = 'Internet' GROUP BY country_name ORDER BY buyers DESC LIMIT 1;

-- SQL33
SELECT ROUND(100.0 * SUM(amount_sold) FILTER (WHERE promo_id <> 999) / SUM(amount_sold), 2) AS promoted_revenue_pct FROM sales_enriched WHERE calendar_year = 2022;

-- SQL34
WITH totals AS (SELECT calendar_year, SUM(amount_sold) AS sales FROM sales_enriched WHERE country_name IN ('France', 'Germany') GROUP BY calendar_year)
SELECT calendar_year, sales FROM totals ORDER BY sales DESC LIMIT 1;

-- SQL35
WITH customer_sales AS (SELECT cust_id, SUM(amount_sold) AS sales FROM sales_enriched WHERE calendar_year = 2022 GROUP BY cust_id)
SELECT ROUND(AVG(sales), 2) AS average_revenue_per_buyer FROM customer_sales;
