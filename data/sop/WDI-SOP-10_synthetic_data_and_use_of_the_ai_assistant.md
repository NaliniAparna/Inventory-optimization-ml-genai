# WDI-SOP-10: Synthetic data and use of the AI assistant

**Version:** 1.0 | **Owner:** Inventory planning lead | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Makes clear which values are real and which are assumptions, and how the AI assistant must behave.

## Scope
All WDI outputs, and every answer given by the AI planning assistant.

## Roles
Data analyst keeps the synthetic data labelled. Planner checks assistant answers before acting.

## Procedure
1. Treat sales, stock, unit cost and selling price as real data.
2. Treat supplier lead times, reliability, order minimums, order costs, case packs, unit volumes, capacity limits and the new policy values as SYNTHETIC (Module 6, fixed seed 42, column data_origin).
3. When the assistant answers, check that it names its SOP and source table.
4. Report any answer that seems to invent data.

## Decision rules
The assistant answers only from the SOPs and the WDI output tables. It cites the SOP ID for every statement. If the information is not in the SOPs or the data (for example stock in transit or on order, which the data does not contain), it says so and does not invent a figure. It says when a value is synthetic. It never approves or places an order (WDI-SOP-07). Base capacity: budget 92,000 and 2,000 units a week; Tight 46,000 and 1,000; Severe 23,000 and 500; all SYNTHETIC.

## Records
Keep the question, the answer, the sources cited and the planner action.

## Evidence
data/synthetic/README_SYNTHETIC.md; data/synthetic/synthetic_data_card.json; outputs/tables/06_real_vs_synthetic_boundary.csv.

## Related SOPs
WDI-SOP-07.
