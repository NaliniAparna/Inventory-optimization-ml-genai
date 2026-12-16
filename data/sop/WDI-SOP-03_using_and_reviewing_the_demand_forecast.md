# WDI-SOP-03: Using and reviewing the demand forecast

**Version:** 1.0 | **Owner:** Data analyst | **Based on data week ending:** 2026-04-19 | **Source:** WDI project, Modules 1 to 7

## Purpose
Explains what the weekly forecast is, how accurate it is, and when a planner should question it.

## Scope
The next-week forecast for each product and category.

## Roles
Data analyst produces and monitors the forecast. Planner reviews it for products they know well.

## Procedure
1. Use the final hybrid forecast: the category total is the average of the naive forecast and the sum of the LightGBM product forecasts; the product split comes from LightGBM.
2. Check the forecast against last week's sales for the largest categories.
3. For a product that has just sold out, use the in-stock sales rate of the last 4 weeks if it is higher than the forecast (WDI-SOP-05).
4. Record any manual change and the reason.

## Decision rules
Sales understate demand when a product is out of stock (censored demand), so the forecast learns that products without stock do not sell. On the test weeks the hybrid forecast had a weighted error (WAPE) of 16.9% for the whole network (naive: 20.7%), 24.3% at category level (naive: 25.9%) and 71.7% for single products. Network bias was -12.8% (it under-forecast). Stock at the end of the previous week drives 46% of the model's explanation (SHAP) and demand history 32%. The model reacts late at turning points such as the weeks after Christmas, so review the forecast closely after a peak. These are associations, not causes.

## Records
Keep weekly forecast error by category and any manual changes.

## Evidence
outputs/metrics/03_hybrid_validation_test.csv; outputs/metrics/04_shap_by_feature_group.csv; Module 4 error analysis.

## Related SOPs
WDI-SOP-01, WDI-SOP-05.
