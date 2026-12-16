# WDI-SOP-08: Handling excess inventory

**Version:** 1.0 | **Owner:** Planner and merchandising | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Reduces money tied up in stock that will not sell soon.

## Scope
Products in the Excess Inventory category.

## Roles
Planner stops orders. Merchandising decides on markdown, promotion or transfer.

## Procedure
1. Stop all orders for Excess Inventory products.
2. Sort them by excess value at cost, largest first.
3. For each, choose: transfer to stores that sell it, promotion, markdown, or return to supplier if allowed.
4. Re-check the product next week.

## Decision rules
Excess Inventory = more than 13 weeks of cover, or stock with demand below 0.1 units a week. This week: 1034 products, excess value at cost 1,175,179. The whole network holds 16.4 weeks of cover. Changing the threshold changes the number of products but not the conclusion that stock sits in the wrong products.

## Records
Keep the action chosen per product and the result.

## Evidence
outputs/tables/05_excess_inventory_summary.csv; outputs/tables/05_excess_threshold_sensitivity.csv.

## Related SOPs
WDI-SOP-04, WDI-SOP-06.
