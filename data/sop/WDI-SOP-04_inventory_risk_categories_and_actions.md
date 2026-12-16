# WDI-SOP-04: Inventory risk categories and actions

**Version:** 1.0 | **Owner:** Planner | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Defines the eight risk categories and the action expected for each.

## Scope
Every product, assessed each week at network level (all 40 stores together).

## Roles
Planner acts on Critical, High, Medium and Excess Inventory. Inventory control and store operations act on Data Quality Review and Unknown Stock.

## Procedure
1. Read the risk table for the week.
2. Work through categories in this order: Critical, High, Data Quality Review, Unknown Stock, Medium, Excess Inventory, No Forecast Demand.
3. Read the reason given for each product before acting.
4. Send order decisions to WDI-SOP-05 and WDI-SOP-07.

## Decision rules
The rules are applied in a fixed order and the first that applies wins:
- Critical: Units on hand below expected demand over the lead time. Meaning: Will run out before a new order can arrive. Action: Expedite or reallocate stock between stores; order now. Decided by: Planner approves order and expediting.
- High: Below reorder point (lead-time demand plus safety stock). Meaning: Service level at risk. Action: Place the recommended order this week. Decided by: Planner approves order.
- Medium: Below order-up-to level. Meaning: Will need an order at the next review. Action: Review next week or order now if supplier minimums apply. Decided by: Planner decides timing.
- Low: Between order-up-to level and the excess threshold. Meaning: Healthy. Action: No action. Decided by: no one (no action needed).
- Excess Inventory: More than 13 weeks of cover, or stock with demand below 0.1/week. Meaning: Capital tied up; markdown risk. Action: Stop ordering; consider markdown, promotion or transfer. Decided by: Planner and merchandising.
- No Forecast Demand: No units on hand and demand below 0.1/week. Meaning: Likely inactive or discontinued. Action: Confirm status; do not reorder automatically. Decided by: Planner confirms.
- Unknown Stock: Stock unknown in more than 50% of the product's stores. Meaning: Position cannot be judged. Action: Request a stock count or record check. Decided by: Store operations.
- Data Quality Review: Negative stock in at least 20% of stores with a record. Meaning: Records are wrong; risk may be hidden. Action: Correct records, then re-assess. Decided by: Inventory control.

## Validation
The labels were tested on 4 earlier weeks. The share of store-days out of stock one week later was Critical 93%, High 83%, Medium 74%, Low 55% and Excess Inventory 42%, in the intended order.

## Current position
Week ending 2026-04-19: Critical 104, High 138, Medium 85, Low 328, Excess Inventory 1034, No Forecast Demand 284, Unknown Stock 190, Data Quality Review 163 products.

## Records
Keep the weekly risk table with the reason for each product.

## Evidence
outputs/tables/05_risk_category_explanations.csv; outputs/metrics/05_risk_backtest.csv; data/processed/05_inventory_risk_product.csv.

## Related SOPs
WDI-SOP-02, WDI-SOP-05, WDI-SOP-08.
