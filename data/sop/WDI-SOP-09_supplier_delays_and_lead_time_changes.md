# WDI-SOP-09: Supplier delays and lead-time changes

**Version:** 1.0 | **Owner:** Planner | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Sets the response when a supplier will deliver later than usual.

## Scope
All suppliers; most important for the largest suppliers by units.

## Roles
Planner runs the what-if and decides. Manager approves expediting costs.

## Procedure
1. Record the new lead time for the supplier.
2. Re-run the risk assessment with the new lead time; more products may become Critical or High.
3. Re-run the order optimisation with the supplier disruption scenario.
4. For Critical products, consider expediting or moving stock between stores.
5. Tell merchandising if a range will be short.

## Decision rules
The project tests a disruption where the three largest suppliers (Vendor 0166, Vendor 0134, Vendor 0169) deliver 2 weeks late (scenario S4). Expediting costs 15% extra on unit cost and saves 1 week, never below 1 week. Expedite only Critical products where the margin protected is larger than the extra cost. Lead times and these costs are SYNTHETIC assumptions (Module 6).

## Records
Keep the supplier, the new lead time, the date reported and the actions taken.

## Evidence
data/synthetic/demand_supply_scenarios.csv; data/synthetic/inventory_policies.csv; outputs/tables/07_scenario_summary.csv.

## Related SOPs
WDI-SOP-05, WDI-SOP-06.
