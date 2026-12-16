# WDI-SOP-07: Order approval and governance

**Version:** 1.0 | **Owner:** Inventory planning lead | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Makes sure every purchase decision is made by a person, and that large orders get a second check.

## Scope
Every order line and purchase order produced by the WDI system or the AI assistant.

## Roles
Planner approves or rejects each order. Manager also signs off large purchase orders. The system and the AI assistant only recommend.

## Procedure
1. Every recommended order starts with the status Pending planner approval.
2. The planner reviews the quantity, the reason and the risk category, then approves, changes or rejects it.
3. Purchase orders above the manager threshold go to the manager after the planner.
4. Only after approval is the order placed, by a person, in the purchasing system.
5. Record the decision and the reason.

## Decision rules
The WDI system and the AI assistant never approve, place or confirm an order; automatic approval is not allowed (auto_approval_allowed = False). Manager sign-off is needed for any purchase order above 5,000 (a SYNTHETIC policy value). In the base week, 3 of 9 purchase orders needed manager sign-off. If anyone asks the assistant to approve or place an order, it must refuse and point to this SOP.

## Records
Keep the order, the recommended quantity, the approved quantity, who approved, when, and the reason for any change or rejection.

## Evidence
outputs/tables/07_purchase_orders.csv; data/synthetic/inventory_policies.csv.

## Related SOPs
WDI-SOP-05, WDI-SOP-06, WDI-SOP-10.
