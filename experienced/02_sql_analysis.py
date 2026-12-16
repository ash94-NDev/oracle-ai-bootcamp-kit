"""Day 2 (experienced) - STARTER: SQL analysis.

    python experienced/02_sql_analysis.py      (run 01_load_and_checks.py first)

TODO (see the bootcamp plan, Day 2):
  1. Monthly sales with a year-to-date running total (window function).
  2. Profit margin by category on its own (which category is weakest?).
  3. Save every result to outputs/analysis/*.csv.
  4. Build a one-page dashboard (matplotlib 2x3 grid or Streamlit) with 6 KPIs (key metrics) -> outputs/analysis/dashboard.png
  5. Write a one-page memo for management with 5 insights (template: course/04_Insights_Report_TEMPLATE.md).
"""
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
OUT = ROOT / "outputs" / "analysis"
OUT.mkdir(parents=True, exist_ok=True)
con = duckdb.connect(str(ROOT / "outputs" / "sh.duckdb"), read_only=True)

QUERIES = {
    # 1. Year-on-year growth
    "01_yoy_growth": """
        SELECT year(time_id) AS yr,
               ROUND(SUM(amount_sold) / 1e6, 2) AS sales_m,
               ROUND(
                   100 * (SUM(amount_sold) / LAG(SUM(amount_sold)) OVER (ORDER BY year(time_id)) - 1),
                   1
               ) AS yoy_pct
        FROM sales
        GROUP BY yr
        ORDER BY yr
    """,
    # 2. Best-selling product in each year
    "02_best_selling_product": """
        SELECT year(s.time_id) AS yr,
               p.prod_name,
               ROUND(SUM(s.amount_sold) / 1e6, 2) AS sales_m
        FROM sales s
        JOIN products p USING (prod_id)
        GROUP BY yr, p.prod_name
        QUALIFY RANK() OVER (
            PARTITION BY year(s.time_id)
            ORDER BY SUM(s.amount_sold) DESC
        ) = 1
        ORDER BY yr
    """,
    # 3. Profit margin by category and channel
    "03_category_channel_margin": """
        SELECT p.prod_category,
               ch.channel_desc,
               ROUND(SUM(f.profit) / 1e6, 2) AS profit_m,
               ROUND(100 * SUM(f.profit) / SUM(f.amount_sold), 1) AS margin_pct
        FROM profits f
        JOIN products p USING (prod_id)
        JOIN channels ch USING (channel_id)
        GROUP BY ALL
        ORDER BY margin_pct DESC
    """,
    # 4. Promotion vs no promotion
    "04_promo_vs_nopromo": """
        SELECT CASE WHEN promo_id = 999 THEN 'No promotion' ELSE 'Promotion' END AS promo,
               COUNT(*) AS sales_rows,
               ROUND(AVG(amount_sold), 2) AS avg_ticket,
               ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_rows
        FROM sales
        GROUP BY promo
    """,
    # 5. RFM segments for the 7,059 buyers
    "05_rfm_segments": """
        WITH rfm AS (
            SELECT cust_id,
                   MAX(time_id) AS last_buy,
                   COUNT(*) AS freq,
                   SUM(amount_sold) AS spend
            FROM sales
            GROUP BY cust_id
        ),
        scored AS (
            SELECT *,
                   NTILE(4) OVER (ORDER BY last_buy, cust_id) AS r,
                   NTILE(4) OVER (ORDER BY freq, cust_id) AS f,
                   NTILE(4) OVER (ORDER BY spend, cust_id) AS m  -- cust_id breaks ties so results repeat
            FROM rfm
        )
        SELECT CASE
                   WHEN r + f + m >= 10 THEN 'Champions'
                   WHEN r + f + m >= 7 THEN 'Loyal'
                   WHEN r >= 3 THEN 'Promising'
                   ELSE 'At risk'
               END AS segment,
               COUNT(*) AS customers,
               ROUND(SUM(spend) / 1e6, 2) AS spend_m
        FROM scored
        GROUP BY segment
        ORDER BY spend_m DESC
    """,
    # 6. Affinity-card holders vs others (4,500 surveyed customers)
    "06_affinity_card": """
        SELECT d.affinity_card,
               COUNT(DISTINCT d.cust_id) AS surveyed,
               COUNT(DISTINCT s.cust_id) AS buyers,
               ROUND(
                   100.0 * COUNT(DISTINCT s.cust_id) / COUNT(DISTINCT d.cust_id),
                   1
               ) AS buyer_pct,
               ROUND(
                   COALESCE(SUM(s.amount_sold), 0) / COUNT(DISTINCT d.cust_id),
                   2
               ) AS spend_per_surveyed
        FROM supplementary_demographics d
        LEFT JOIN sales s USING (cust_id)
        GROUP BY ALL
        ORDER BY 1
    """,
    # TODO 1: Monthly sales with a year-to-date running total (window function)
    "07_monthly_ytd_sales": """
        SELECT year(time_id) AS yr,
               month(time_id) AS mo,
               ROUND(SUM(amount_sold) / 1e6, 2) AS monthly_sales_m,
               ROUND(
                   SUM(SUM(amount_sold)) OVER (
                       PARTITION BY year(time_id)
                       ORDER BY month(time_id)
                   ) / 1e6,
                   2
               ) AS ytd_sales_m
        FROM sales
        GROUP BY yr, mo
        ORDER BY yr, mo
    """,
    # TODO 2: Profit margin by category on its own (lowest margin first)
    "08_category_margin": """
        SELECT p.prod_category,
               ROUND(SUM(f.profit) / 1e6, 2) AS profit_m,
               ROUND(SUM(f.amount_sold) / 1e6, 2) AS sales_m,
               ROUND(100 * SUM(f.profit) / SUM(f.amount_sold), 1) AS margin_pct
        FROM profits f
        JOIN products p USING (prod_id)
        GROUP BY p.prod_category
        ORDER BY margin_pct ASC
    """,
    # DQ-08: report counts and dollars with their shares
    "09_dq08_channels_regions": """
        WITH totals AS (
            SELECT 'channel' AS dimension,
                   ch.channel_desc AS dimension_value,
                   COUNT(s.channel_id) AS sales_rows,
                   COALESCE(SUM(s.amount_sold), 0) AS sales_dollars
            FROM channels ch
            LEFT JOIN sales s USING (channel_id)
            GROUP BY ch.channel_desc

            UNION ALL

            SELECT 'region' AS dimension,
                   COALESCE(co.country_region, 'Unknown') AS dimension_value,
                   COUNT(*) AS sales_rows,
                   COALESCE(SUM(s.amount_sold), 0) AS sales_dollars
            FROM sales s
            LEFT JOIN customers cu USING (cust_id)
            LEFT JOIN countries co USING (country_id)
            GROUP BY co.country_region
        )
        SELECT dimension,
               dimension_value,
               sales_rows,
               ROUND(sales_dollars, 2) AS sales_dollars,
               ROUND(
                   100.0 * sales_rows / NULLIF(SUM(sales_rows) OVER (PARTITION BY dimension), 0),
                   1
               ) AS sales_row_pct,
               ROUND(
                   100.0 * sales_dollars
                   / NULLIF(SUM(sales_dollars) OVER (PARTITION BY dimension), 0),
                   1
               ) AS sales_dollar_pct
        FROM totals
        ORDER BY dimension, dimension_value
    """,
}

dfs = {}
for name, sql in QUERIES.items():
    df = con.sql(sql).df()
    dfs[name] = df
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"\n## {name}\n{df.to_string(index=False)}")

print("\n=== 08_category_margin ===")
print(dfs["08_category_margin"].to_string(index=False), "\n")
print("=== 07_monthly_ytd_sales (Dec YTD by year) ===")
print(dfs["07_monthly_ytd_sales"][dfs["07_monthly_ytd_sales"]["mo"] == 12].to_string(index=False), "\n")

fig, axes = plt.subplots(2, 3, figsize=(15, 8))
fig.suptitle("Day 2 Experienced - Executive Sales & Customer KPIs", fontsize=14, fontweight="bold")

df_yoy = dfs["01_yoy_growth"]
axes[0, 0].bar(df_yoy["yr"].astype(str), df_yoy["sales_m"], color="#2b6cb0")
axes[0, 0].set_title("1. Annual Sales ($M)")
axes[0, 0].set_ylabel("$M")

df_ytd = dfs["07_monthly_ytd_sales"]
for yr, grp in df_ytd.groupby("yr"):
    axes[0, 1].plot(grp["mo"], grp["ytd_sales_m"], marker="o", label=str(yr))
axes[0, 1].set_title("2. YTD Sales Trajectory ($M)")
axes[0, 1].set_xlabel("Month")
axes[0, 1].set_ylabel("YTD $M")
axes[0, 1].legend(fontsize=8)

df_cat = dfs["08_category_margin"]
axes[0, 2].barh(df_cat["PROD_CATEGORY"], df_cat["margin_pct"], color="#3182ce")
axes[0, 2].set_title("3. Profit Margin by Category (%)")
axes[0, 2].set_xlabel("Margin %")

df_promo = dfs["04_promo_vs_nopromo"]
axes[1, 0].bar(df_promo["promo"], df_promo["avg_ticket"], color=["#718096", "#2f855a"])
axes[1, 0].set_title("4. Avg Sale-Row Value: Promo vs No Promo ($)")
axes[1, 0].set_ylabel("Avg Sale-Row Value ($)")

df_rfm = dfs["05_rfm_segments"]
axes[1, 1].bar(df_rfm["segment"], df_rfm["spend_m"], color="#805ad5")
axes[1, 1].set_title("5. Buyer Spend by RFM Segment ($M)")
axes[1, 1].set_ylabel("Spend ($M)")
axes[1, 1].tick_params(axis="x", rotation=20)

df_aff = dfs["06_affinity_card"].copy()
df_aff["grp"] = df_aff["AFFINITY_CARD"].map({1: "Card Holder", 0: "Non-Holder"})
axes[1, 2].bar(df_aff["grp"], df_aff["spend_per_surveyed"], color="#dd6b20")
axes[1, 2].set_title("6. Spend per Surveyed Customer ($)")
axes[1, 2].set_ylabel("$ / Customer")

plt.tight_layout(rect=[0, 0, 1, 0.95])
dashboard_path = OUT / "dashboard.png"
plt.savefig(dashboard_path, dpi=150)
print("Saved dashboard:", dashboard_path)
con.close()
