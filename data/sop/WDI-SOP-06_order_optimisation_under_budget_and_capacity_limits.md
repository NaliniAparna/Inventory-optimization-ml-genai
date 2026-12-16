# WDI-SOP-06: Order optimisation under budget and capacity limits

**Version:** 1.0 | **Owner:** Planner | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Decides which orders to place when money, receiving space or order lines are limited, so that the budget protects the most margin.

## Scope
All recommended orders of the week (WDI-SOP-05).

## Roles
The system runs the optimisation with Google OR-Tools. The planner reviews the plan and the reasons, and may override.

## Procedure
1. Load the recommended orders, the weekly limits and the supplier rules.
2. Run the optimisation. It chooses whole case packs per product to maximise expected margin protected from stock-outs, minus holding cost and order cost.
3. Check that the solver status is OPTIMAL.
4. Read the reason for every product that is not ordered or only partly ordered.
5. Send the plan for approval (WDI-SOP-07).

## Decision rules
Limits: weekly purchase budget, receiving units, receiving volume, order lines, whole case packs, supplier minimum order (order nothing or at least the minimum), never above the recommended quantity, and never above 13 weeks of cover after the order. Products selling at or below unit cost (markdown) are not ordered by the optimiser; the planner decides on them (56 products this week). Slow sellers where one pack would exceed 13 weeks of cover are not ordered (64 products). Holding cost is 25% of unit cost a year.

## Results
Base week: the optimiser orders 882 units for 35,992 with expected net value 11,518, against 10,621 for the simple rule (Critical first, then High, then Medium). Under Severe limits it earns 10,188 against 5,228. About 32,500 of weekly budget gives 99% of the maximum value under base demand.

## Records
Keep the solver status, the order lines with reasons, and the purchase orders.

## Evidence
outputs/tables/07_scenario_summary.csv; outputs/tables/07_not_ordered_reasons_S0.csv; outputs/tables/07_budget_sensitivity.csv; outputs/metrics/07_solver_check.csv.

## Related SOPs
WDI-SOP-05, WDI-SOP-07, WDI-SOP-09.
