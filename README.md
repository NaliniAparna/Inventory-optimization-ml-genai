# WDI Planner: AI-Powered Warehouse Decision Intelligence

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![LightGBM](https://img.shields.io/badge/LightGBM-4.6-2E8B57)
![OR-Tools](https://img.shields.io/badge/Google%20OR--Tools-9.15-4285F4?logo=google&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-agent%20%2B%20RAG-8E75B2?logo=googlegemini&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.68-FF4B4B?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/tests-82%20passed-brightgreen)
![License](https://img.shields.io/badge/license-MIT-blue)

<!-- LIVE DEMO: after deploying on Streamlit Community Cloud, add a line here, for example: **Live demo:** https://wdi-planner.streamlit.app -->

An end-to-end decision-support system for retail warehouse replenishment. It forecasts next-week demand, flags products at risk of stock-out or overstock, builds the best purchase plan within budget and warehouse limits, and explains it through an AI assistant. **A person always makes the final decision:** planners approve, change, reject or deny each order line with a comment, and large purchase orders need a second approval by a manager.

Built as an M.Tech Data Science capstone at RV University, on **410,000+ real retail records** (125,751 sales rows and 284,755 stock records; 2,326 products, 40 stores, 30 suppliers).

---

## The business problem

Every week a stock planner must decide what to order, how much and from which supplier. Two things go wrong at the same time: popular products run out while slow products tie up money on the shelves. In this dataset, products with more than 13 weeks of stock hold **78% of all units** but only **45% of weekly demand**, worth **1.18 million** at cost. WDI turns this weekly guesswork into a traceable, data-driven process.

## Key results

| Area | Result |
|---|---|
| Demand forecast (network level) | WAPE **16.9%** with the hybrid model vs **20.7%** for the naive baseline (test weeks) |
| Product-level forecast | WAPE **71.7%** (LightGBM) vs **86.3%** (naive) on sparse, intermittent demand |
| Risk labels (backtest) | Share of store-days out of stock the following week: Critical **93%** > High **83%** > Medium **74%** > Low **55%** |
| Order optimisation | Expected net value **10,188 vs 5,228** for a priority rule under severe capacity limits, and 11,518 vs 10,621 in a normal week |
| Solver check | SCIP and CBC reach the same proven optimum in **8 of 8** scenario runs |
| RAG over procedures | Keyword search Hit@5 **100%**; Gemini answers cite the correct SOP in **100%** of 32 questions and refuse **100%** of out-of-scope questions |
| AI agent | **100%** on all 7 checks (correct facts, governance, grounded numbers, never approves orders); Gemini without tools: **12%** |
| Explainability (SHAP) | Last week's stock **46%** and demand history **32%** of the model's attributions |
| Quality | **82 of 82** automated tests pass; raw data verified unchanged by MD5 checksums |

## How it works

```mermaid
flowchart LR
    A[Raw sales and stock data] --> B[Data quality and preprocessing]
    B --> C[Demand forecasting<br/>naive + LightGBM hybrid]
    C --> D[Inventory risk<br/>safety stock, reorder point]
    S[Synthetic supply data<br/>lead times, costs, capacity] --> D
    D --> E[Order optimisation<br/>Google OR-Tools MILP]
    E --> F[Streamlit dashboard]
    G[SOPs + RAG search] --> F
    H[Gemini agent<br/>8 read-only tools] --> F
    F --> I[Planner decision]
    I --> J[Manager approval]
    J --> K[(Audit log)]
```

| Stage | What it does | Main techniques |
|---|---|---|
| 1. Data quality | Profiles 410K records; never changes or silently drops raw data | pandas, MD5 checksums |
| 2. Preprocessing | Weekly panels; stock states (known, inferred zero, unknown); leakage tests; 30/8/8-week time split | pandas, PyArrow |
| 3. Forecasting | Baselines vs Random Forest, XGBoost, LightGBM; hybrid category-product forecast chosen by rolling backtest | LightGBM (Tweedie), XGBoost, scikit-learn |
| 4. Explainability | Which features drive the forecast | SHAP |
| 5. Inventory risk | 8 risk categories from safety stock, reorder point and order-up-to level | Periodic-review inventory model, SciPy |
| 6. Synthetic supply data | Lead times, costs, capacity and budgets the data lacks; fixed seeds, clearly labelled | NumPy |
| 7. Optimisation | Which packs to order under budget, receiving capacity, volume, supplier minimums and a 13-week cover cap | Google OR-Tools MILP (SCIP, CBC), normal loss function |
| 8. SOPs and RAG | 11 standard operating procedures, searchable and quoted in answers | BM25, MiniLM embeddings + FAISS, reciprocal rank fusion, Gemini |
| 9. AI agent | Answers questions from live project data with sources; guards against invented numbers and approvals | Gemini function calling |
| 10. Dashboard | 8 pages: overview, risk, product insights, scenarios, order review, manager approval, procedures, AI assistant | Streamlit, Altair |
| 11. Testing | 82 tests across data, forecast, risk, optimisation, RAG, agent, app and governance | pytest, Streamlit AppTest |

## Human in the loop

- The system **recommends**; it never places an order.
- **Planner review:** approve, change the quantity, reject or deny each line, with a comment where needed. Every changed quantity is checked again against case packs, the 13-week cover limit, the approval limit and the weekly budget.
- **Exceptions are visible:** products the optimiser left out (for example, priced at or below cost) are listed for the planner to decide, with the reason.
- **Manager approval:** escalated purchase orders need a final decision by a different person (separation of duties enforced in code).
- Every decision is logged with name, time and comment.

## Tech stack

| Area | Tools (versions used) |
|---|---|
| Language and data | Python 3.13, pandas 2.2.3, NumPy 2.4.6, SciPy 1.16.3, PyArrow 23.0.1 |
| Machine learning | LightGBM 4.6.0, XGBoost 3.4.1, scikit-learn 1.6.1, SHAP 0.54.1 |
| Optimisation | Google OR-Tools 9.15 (SCIP and CBC solvers) |
| Generative AI | Google Gemini (gemini-3.1-flash-lite) via google-genai 2.34.0, function calling |
| Retrieval | rank_bm25 0.2.2, sentence-transformers 5.7.0 (MiniLM), FAISS |
| App and charts | Streamlit 1.68.0, Altair 6.3.0, Matplotlib 3.10.0 |
| Testing | pytest 9.2.0, Streamlit AppTest, Playwright |
| Environment | Google Colab, Google Drive, Docker, Streamlit Community Cloud |

## Repository contents

This repository holds the **dashboard and the processed outputs** it needs. The full pipeline (14 Colab notebooks) produced these files.

```
app/app.py             Streamlit dashboard (8 pages)
src/                   Shared engines: OR-Tools optimiser, SOP search, Gemini agent
data/processed/        Forecasts, risk table, optimised order lines and purchase orders
data/synthetic/        Clearly labelled synthetic supply data and policies
data/sop/              11 standard operating procedures
vector_db/             Search index over the SOPs
outputs/               Evaluation metrics shown in the app
Dockerfile, requirements.txt
```

## Run it

**Online:** deploy on [Streamlit Community Cloud](https://share.streamlit.io) with main file `app/app.py` (Python 3.12 or newer). To enable the AI Assistant, add the secret `GEMINI_API_KEY`; never commit a key.

**On your computer:**

```bash
pip install -r requirements.txt
streamlit run app/app.py
```

**With Docker:**

```bash
docker build -t wdi-planner .
docker run -p 8501:8501 -e GEMINI_API_KEY=your-key wdi-planner
```

Then open https://wdi-planner.streamlit.app/

## Limitations

- Lead times, costs, capacity, budgets and the 5,000 approval limit are **synthetic** (the dataset has no supplier data); optimisation values are model estimates, not measured profit.
- Product-level demand is sparse, so product forecasts are uncertain; planning relies on category totals and safety stock.
- The app has no login; names are typed. On free hosting, recorded decisions are cleared when the app restarts.
- The source dataset does not state a currency.

## Data source

Smith, J. (2026). *Retail Transactions and Stocks Data* (Version 1) [Data set]. Mendeley Data. https://doi.org/10.17632/27x8mjm8k4.1. Licence: CC BY 4.0. This repository contains processed outputs derived from that dataset, not the raw files.

## Author

**Nalini DN**, M.Tech Data Science,  PES University, Bengaluru. Capstone project: *AI-Powered Warehouse Decision Intelligence (WDI) Framework Using Machine Learning, Generative AI, Agentic AI and Constrained Optimization.*

Code is released under the MIT License.
