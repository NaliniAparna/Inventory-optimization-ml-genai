# WDI-SOP-01: Reading stock records and stock states

**Version:** 1.0 | **Owner:** Data analyst | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Explains how to read the stock records, because a missing record does not mean zero stock.

## Scope
Stock on hand for every product in every store, from the inventory records (start date, end date, quantity on hand).

## Roles
Data analyst applies the rules. Planner uses the stock states when reading risk.

## Procedure
1. Treat quantity on hand as the end-of-day stock for each day a record is valid.
2. Give every product, store and day one of three stock states: known, inferred zero, or unknown.
3. Known: a valid record exists (positive, zero or negative).
4. Inferred zero: the last units sold out and no zero record followed, or a zero or negative record was closed.
5. Unknown: before the first record for that store, or no evidence after a positive record.
6. When adding stock across stores, count negative stock as 0 and flag it for WDI-SOP-02.
7. Use only the stock at the end of the previous week as an input to forecasting, never the stock of the week being forecast.

## Decision rules
Never assume missing stock is zero. In the project data, store-days were 47% known, 18% inferred zero and 35% unknown. Of all store-days, 15% were sell-outs with no zero record and 30% were before the first stock record. Known negative stock was 0.27% of store-days.

## Records
Keep the stock state table (stock_state_intervals) with the reason for each state.

## Evidence
outputs/tables/02_stock_state_summary.csv; Module 1 stock evidence analysis.

## Related SOPs
WDI-SOP-02 (data quality), WDI-SOP-03 (forecast inputs).
