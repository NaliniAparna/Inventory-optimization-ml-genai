# data/synthetic: SYNTHETIC DATA

Everything in this folder is synthetic (generated in notebook 06 with master seed 42) or a written policy assumption. It never replaces real data. Every table has a `data_origin` column.

| File | Rows | Contents |
|---|---|---|
| supplier_master.csv | 30 | One row per real supplier. Region, lead time, variability, on-time rate, fill rate, order minimum, order cost, payment terms. |
| supplier_lead_times.csv | 30 | Subset of supplier_master read by Module 5 (columns supplier, lead_time_weeks). |
| product_ordering_params.csv | 2,326 | One row per real product. Case pack and unit volume. No cost or price: those stay real. |
| warehouse_capacity_scenarios.csv | 3 | Base / Tight / Severe weekly receiving units, volume, purchase budget and PO lines. Base sized from real weekly sales (25th percentile). |
| inventory_policies.csv | 16 | Policy values. data_origin POLICY = choice already made in Module 5; SYNTHETIC = new assumption. |
| demand_supply_scenarios.csv | 7 | Deterministic what-if rules for demand multipliers, lead-time delays and capacity scenario. |
| test_cases.csv | 28 | Risk-rule cases with exact expected answers; optimisation properties; governance and agent behaviours. |
