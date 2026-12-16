# WDI-SOP-05: Calculating order quantities

**Version:** 1.0 | **Owner:** Planner | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Sets how the recommended order quantity is calculated for products that need stock.

## Scope
Products in Critical, High and Medium only.

## Roles
The system calculates. The planner checks and approves (WDI-SOP-07).

## Procedure
1. Demand rate = the higher of the next-week forecast and the in-stock sales rate of the last 4 weeks.
2. Sigma = the product's out-of-sample forecast error.
3. Safety stock = z x sigma x square root of (lead time + review period).
4. Reorder point = demand rate x lead time + z x sigma x square root of lead time.
5. Order-up-to level = demand rate x (lead time + review period) + safety stock.
6. Recommended quantity = order-up-to level minus units on hand, rounded up.

## Decision rules
Service levels: A items 95%, B items 90%, C items 85%, products with no ABC class 90%. Review period 1 week. Lead times are supplier-specific, from 1 to 4 weeks (average 2.2); they are SYNTHETIC values (Module 6), not measured. If a supplier has no lead time, use 2 weeks. Stock already on order is not in the data, so check open orders before approving.

## Records
Keep the recommended quantity, the inputs used and the planner decision.

## Evidence
outputs/tables/05_risk_parameters.csv; data/processed/05_reorder_recommendations.csv; data/synthetic/supplier_lead_times.csv.

## Related SOPs
WDI-SOP-04, WDI-SOP-06, WDI-SOP-07.
