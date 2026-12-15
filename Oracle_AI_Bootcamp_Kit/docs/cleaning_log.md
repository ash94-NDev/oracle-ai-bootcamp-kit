# Data Cleaning & Quirks Log — Oracle Sales History (Fresher Track)

**Control Totals Verified:** `918,843` rows · `$98,205,831.21` (`$98.21M`) total sales

| # | Quirk / Finding | Observed Detail | Impact on Analysis | Decision |
|---|---|---|---|---|
| 1 | Constant `QUANTITY_SOLD = 1` | Every row in `sales.csv` has `QUANTITY_SOLD` equal to `1` | `AMOUNT_SOLD` already reflects line revenue without multiplying by a varying unit count; quantity-based unit trends cannot be analyzed | Keep rows as-is; treat `AMOUNT_SOLD` as line-item revenue and note constant quantity in findings |
| 2 | Non-promo sentinel `PROMO_ID == 999` | `96.23%` of revenue (`$94.50M` of `$98.21M`) and `96.63%` of transactions use `PROMO_ID == 999` | Treating `999` as an active campaign would overstate promotional performance | Keep rows in `df`, flag `999` as non-promotional, and exclude `999` when evaluating actual promotions |
| 3 | Low active customer rate (`12.72%`) | Only `7,059` out of `55,500` registered customers appear as buyers (`48,441` have no purchases) | Inner-joining `sales` to `customers` retains the `918,843` sales rows while showing most registered profiles are inactive | Keep inner join for sales analysis; report active buyer share (`12.72%`) and keep inactive profiles for customer-base checks |
| 4 | `Catalog` channel inactivity | `Catalog` (`CHANNEL_ID == 5`) has `$0.00M` and zero transactions in `sales.csv` | Channel breakdowns only show active channels (`Direct Sales`, `Partners`, `Internet`, `Tele Sales`) | Do not drop channel metadata; flag `Catalog` as inactive/zero-sale and verify with the data owner |
| 5 | Empty customer columns (`CUST_SRC_ID`, `CUST_EFF_TO`) | Two columns in `customers.csv` are completely null/empty | Cannot use those fields for source-system lineage or effective-end filtering | Leave raw files untouched; omit empty columns from `df` merges and document in the log |