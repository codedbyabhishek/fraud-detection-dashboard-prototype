# Fraud Detection Command Center

Production-style fraud monitoring prototype built with SQL-first analytics on top of **5M+ synthetic account-creation events**.

Repository: [codedbyabhishek/fraud-detection-dashboard-prototype](https://github.com/codedbyabhishek/fraud-detection-dashboard-prototype)

## Business outcomes simulated
- Monitors `125,000+` daily account creations across channels, countries, and device types.
- Tracks suspicious behavior trends and alert drivers for fraud, risk, and operations teams.
- Includes early-stage alerting model designed to reflect a `40%` faster detection cycle.

## Dashboard capabilities
- Executive KPI cards: volume, suspicious rate, average risk, P1 alerts, detection-time reduction.
- Trend monitoring: daily suspicious activity, risk shifts, and critical alert spikes.
- Segmentation analytics: country-level risk distribution and acquisition-channel fraud exposure.
- Alert workbench: filterable queue by risk score, priority (`P1/P2/P3`), and geography.
- Trigger attribution: identity cluster anomalies, geo-velocity mismatches, synthetic identity signals, chargeback-linked patterns.

## Data model
Main table: `account_creation_events`

Selected columns:
- `event_timestamp`, `event_date`, `account_id`, `email`
- `signup_channel`, `device_type`, `country`, `country_risk`, `velocity_bucket`
- `prior_ip_accounts`, `prior_device_accounts`, `email_verified`, `phone_verified`
- `payment_attempt_24h`, `chargeback_7d`, `behavioral_score`, `geo_velocity_score`, `device_risk_score`
- `risk_score`, `trigger_reason`, `alert_priority`, `is_suspicious`

## Architecture
- `Streamlit` for the application UI
- `DuckDB` for in-process SQL analytics and storage
- `Pandas` for tabular shaping
- SQL patterns documented in `sql/dashboard_queries.sql`

## Project structure
- `app.py`: end-to-end dashboard app, synthetic data generation, and analytics queries
- `sql/dashboard_queries.sql`: reusable SQL templates
- `scripts/generate_preview_assets.py`: generates preview charts into `assets/`
- `assets/dashboard_preview.png`: snapshot chart for README/demo

## Local run
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Generate preview asset
Run after the app has initialized the database:
```bash
python scripts/generate_preview_assets.py
```

## Dashboard preview
![Fraud Dashboard Preview](assets/dashboard_preview.png)

## Deploy to Streamlit Community Cloud
1. Push this repository to GitHub.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/).
3. Click **New app** and select:
   - Repository: `codedbyabhishek/fraud-detection-dashboard-prototype`
   - Branch: `main`
   - Main file path: `app.py`
4. Deploy.

## SQL examples
See `sql/dashboard_queries.sql` for:
- Overview KPI aggregation
- Daily trend analysis
- High-priority alert queue extraction
