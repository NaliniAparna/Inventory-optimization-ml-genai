# AI-Powered Warehouse Decision Intelligence (WDI) Framework

M.Tech Data Science capstone. A modular, human-in-the-loop decision-support framework for retail
warehouse planners: data quality and EDA, demand forecasting, explainability, inventory risk,
synthetic business data, constrained replenishment optimization, RAG over SOPs and agentic orchestration.

The system recommends and explains. It never approves or places purchase orders automatically.

## Folder structure
- data/raw/          original CSVs (never modified; see outputs/logs/raw_data_manifest.csv)
- data/processed/    cleaned and feature-engineered data
- data/synthetic/    clearly labelled synthetic business data (suppliers, capacity, policies)
- data/sop/          warehouse SOP documents for RAG
- notebooks/         one notebook per module (00, 01, 02, ...)
- models/            trained models and preprocessing objects
- outputs/tables, outputs/figures, outputs/metrics, outputs/logs
- vector_db/         embeddings index for RAG
- app/, src/, tests/ application code, reusable modules, tests
- reports/           written findings per module and the final report

## Raw datasets
- retail_sales_ml_apl.csv      daily sales lines per product, store and price type
- retail_inventory_ml_apl.csv  stock-on-hand records valid between Start Date and End Date
