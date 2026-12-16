# SH Sales, Margin & Customer Performance (2019–2022)

**To:** SH leadership · **From:** Experienced Analytics Track · **Period:** 2019–2022

## Headline

Sales rebounded to $28.14M in 2022, while category margins and buyer spending remain uneven.

## Key numbers

| Metric | Value |
|---|---|
| Total sales | $98.21M; 918,843 sales rows; 7,059 active buyers |
| Best year | 2022: $28.14M, up 18.4% year on year |
| Largest channel | Direct Sales: $57.88M, 58.9% of sales |
| Largest category | Baseball: $30.82M in cost-matched sales |
| Profit and margin | $20.12M on $97.84M cost-matched sales; 20.6% margin |

## Five insights

1. **Sales rebounded after 2020:** Sales fell 7.7% in 2020, then rose 7.0% in 2021 and 18.4% in 2022 to $28.14M; 11 of 12 months in 2022 exceeded their 2021 counterparts. This broad recovery informs capacity planning, but does not guarantee future growth. Track monthly demand and margins when planning capacity.

2. **A single product led annual sales:** `Lithium Electric Golf Caddy` ranked first in each year from 2019 through 2022, generating $15.01M in total. This concentration creates supply and demand exposure. Review supplier and inventory risk, and test secondary SKUs.

3. **Category margins diverged:** Across cost-matched sales, `Soccer / Football` earned 25.3% versus 14.9% for `Tennis`; in Direct Sales, the margins were 26.9% and 14.2%, respectively. These gaps affect profit per dollar sold. Audit `Tennis` pricing and unit costs before shifting budget.

4. **Promotional rows had a higher average value:** Promotional rows (`promo_id != 999`) accounted for 31,006 rows (3.4%) and averaged $119.37 per sale row versus $106.44 for other rows, a $12.93 difference. This observational comparison does not prove promotions caused the difference. Run controlled tests measuring incremental margin.

5. **Buyer spending was concentrated:** Among 2019–2022 active buyers, `Champions` and `Loyal` spent approximately $89.27M versus $8.93M for `At risk` and `Promising`; surveyed buyer rates were 20.8% for affinity card holders and 20.9% for non-holders. Concentrated spending and similar observed rates warrant attention, but do not establish card effects or permanent churn. Test targeted retention and offers against a holdout control over 90 days, tracking repeat purchase rate and incremental gross margin.

## Charts

![Executive sales and customer KPI dashboard](../outputs/analysis/dashboard.png)

## Limitations

Profit is sales less matched unit costs across 916,039 cost-matched rows, not net profit; it excludes 2,804 unmatched rows ($366,554.96), including all 2,074 Tele Sales rows. RFM covers the 7,059 buyers observed in this period, not all 55,500 customers. Affinity figures cover 4,500 surveyed customers and are observational. Catalog has zero sales rows ($0.00); Middle East has seven rows ($903.83), representing less than 0.1% of both rows and sales dollars. Promotion 999 denotes no promotion; its placeholder dates are excluded from date analysis.
