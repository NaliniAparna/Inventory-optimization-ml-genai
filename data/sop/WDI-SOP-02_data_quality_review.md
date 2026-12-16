# WDI-SOP-02: Data quality review

**Version:** 1.0 | **Owner:** Inventory control | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Stops decisions being made on stock records that are wrong or missing.

## Scope
Products in the risk categories Data Quality Review and Unknown Stock, and any cost or price values that look wrong.

## Roles
Inventory control corrects records. Store operations do stock counts. Planner waits for the result before ordering.

## Procedure
1. Each week, list products in Data Quality Review and Unknown Stock.
2. For Data Quality Review: check the stores with negative stock, find the cause (for example sales recorded before the delivery was booked) and correct the record.
3. For Unknown Stock: request a stock count in the stores with no stock evidence.
4. Re-run the risk assessment for those products after correction.
5. Do not order for these products until step 4 is done.

## Decision rules
Data Quality Review: negative stock in at least 20% of the stores that have a stock record. Unknown Stock: stock unknown in more than 50% of the stores that range the product. A unit cost of 0 on a zero-stock record is a missing value, not a real cost; use the latest non-zero cost. This week: 163 products in Data Quality Review and 190 in Unknown Stock.

## Records
Record the product, stores checked, cause found, correction made and date.

## Evidence
outputs/tables/05_risk_category_explanations.csv; data/processed/05_inventory_risk_product.csv; Module 1 disguised missing value checks.

## Related SOPs
WDI-SOP-01, WDI-SOP-04.
