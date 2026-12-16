# WDI Planner: Warehouse Decision Intelligence dashboard

Decision-support dashboard from the M.Tech capstone "AI-Powered Warehouse Decision Intelligence (WDI) Framework Using Machine Learning, Generative AI, Agentic AI and Constrained Optimization" (RV University).

The app recommends; a person decides. A planner approves, changes, rejects or denies each order line with a comment, and purchase orders above 5,000 need a final decision by a different person (the manager). The app never sends orders to suppliers.

## Run on Streamlit Community Cloud (free)
1. Put this folder in a GitHub repository.
2. Sign in at https://share.streamlit.io with GitHub and click "Create app".
3. Choose the repository and branch, and set the main file path to `app/app.py`.
4. Optional, for the Assistant page: in Advanced settings, add the secret
   `GEMINI_API_KEY = "your-key"`. Never put the key in the repository.
5. Click Deploy.

## Run on your own computer
    pip install -r requirements.txt
    streamlit run app/app.py

Or with Docker:

    docker build -t wdi-planner .
    docker run -p 8501:8501 -e GEMINI_API_KEY=your-key wdi-planner

Then open http://localhost:8501.

## Notes
- Decisions are saved to `outputs/logs/`. On Streamlit Community Cloud this storage is temporary and is cleared when the app restarts or goes to sleep.
- The app has no login, so names are typed, not verified.
- Lead times, supplier data, capacity, budgets and the 5,000 threshold are SYNTHETIC (generated in Module 6 with fixed seeds).
- Money values are in the currency units of the source dataset, which does not state a currency.

## Data source
Smith, J. (2026). Retail Transactions and Stocks Data (Version 1) [Data set]. Mendeley Data. https://doi.org/10.17632/27x8mjm8k4.1. Licence: CC BY 4.0.
This repository contains processed outputs derived from that dataset, not the raw files.
