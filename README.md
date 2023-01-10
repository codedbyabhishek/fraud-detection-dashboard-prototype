# Fraud Detection Dashboard Prototype

SQL-powered dashboard prototype for monitoring **100K+ daily account creation events**, tracking suspicious behavior trends, and surfacing early-stage alerts.

## What this prototype demonstrates
- SQL-based KPI reporting over high-volume account events.
- Trends in suspicious behavior for cross-functional visibility.
- Early-stage alert queue to reduce detection time of potential bad actors.

## Tech stack
- `Streamlit` for dashboard UI
- `DuckDB` for local SQL analytics
- `Pandas` for tabular data display

## Project structure
- `app.py` - dashboard app and data seeding logic
- `sql/dashboard_queries.sql` - core SQL queries for KPIs and alert candidates
- `data/` - local DuckDB file (created on first run)

## Run locally
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit (usually `http://localhost:8501`).

## Prototype metrics included
- Daily account volume: `120,000+` events/day
- Suspicious rate and average risk score
- High-risk geography and high-velocity signup counts
- Early-stage alert queue (risk score + behavioral triggers)
- Detection-time improvement KPI (example target: `40%`)
