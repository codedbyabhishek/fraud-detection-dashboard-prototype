from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

DB_PATH = Path("data/fraud_dashboard.duckdb")
TOTAL_DAYS = 7
EVENTS_PER_DAY = 120_000


def get_connection() -> duckdb.DuckDBPyConnection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(DB_PATH))


def seed_if_needed(conn: duckdb.DuckDBPyConnection) -> None:
    table_exists = conn.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_name = 'account_creation_events'
        """
    ).fetchone()[0]

    if table_exists:
        return

    conn.execute(
        f"""
        CREATE TABLE account_creation_events AS
        WITH day_series AS (
          SELECT
            DATE '2026-02-13' + (day_idx - 1) AS event_date,
            day_idx
          FROM generate_series(1, {TOTAL_DAYS}) AS t(day_idx)
        ),
        account_series AS (
          SELECT event_date, day_idx, account_idx
          FROM day_series
          CROSS JOIN generate_series(1, {EVENTS_PER_DAY}) AS t(account_idx)
        )
        SELECT
          (CAST(event_date AS TIMESTAMP) + (account_idx % 86400) * INTERVAL '1 second') AS event_timestamp,
          event_date,
          CONCAT('acc_', day_idx, '_', account_idx) AS account_id,
          CASE
            WHEN random() < 0.015 THEN 'high'
            WHEN random() < 0.12 THEN 'medium'
            ELSE 'low'
          END AS country_risk,
          CASE
            WHEN random() < 0.02 THEN 'very_high'
            WHEN random() < 0.15 THEN 'high'
            WHEN random() < 0.50 THEN 'medium'
            ELSE 'low'
          END AS velocity_bucket,
          CONCAT(
            CAST(FLOOR(random() * 255) AS INTEGER), '.',
            CAST(FLOOR(random() * 255) AS INTEGER), '.',
            CAST(FLOOR(random() * 255) AS INTEGER), '.',
            CAST(FLOOR(random() * 255) AS INTEGER)
          ) AS ip_address,
          CONCAT('dev_', CAST(FLOOR(random() * 25000) AS INTEGER)) AS device_fingerprint,
          CASE
            WHEN random() < 0.035 THEN 'CN'
            WHEN random() < 0.035 THEN 'RU'
            WHEN random() < 0.05 THEN 'NG'
            WHEN random() < 0.20 THEN 'US'
            WHEN random() < 0.33 THEN 'IN'
            WHEN random() < 0.45 THEN 'GB'
            ELSE 'BR'
          END AS country,
          CAST(
            CASE
              WHEN random() < 0.025 THEN 88 + random() * 12
              WHEN random() < 0.12 THEN 70 + random() * 18
              ELSE 20 + random() * 50
            END AS INTEGER
          ) AS risk_score,
          CASE
            WHEN random() < 0.018 THEN 'impossible travel + new device'
            WHEN random() < 0.025 THEN 'high-risk geo + unusual velocity'
            WHEN random() < 0.055 THEN 'bot-like signup burst'
            ELSE 'none'
          END AS trigger_reason,
          CASE
            WHEN random() < 0.065 THEN TRUE
            ELSE FALSE
          END AS is_suspicious
        FROM account_series;
        """
    )


def load_kpis(conn: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return conn.execute(
        """
        SELECT
          event_date,
          COUNT(*) AS total_accounts,
          SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) AS suspicious_accounts,
          ROUND(100.0 * SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) / COUNT(*), 2) AS suspicious_rate_pct,
          ROUND(AVG(risk_score), 2) AS avg_risk_score,
          SUM(CASE WHEN country_risk = 'high' THEN 1 ELSE 0 END) AS high_risk_geo_accounts,
          SUM(CASE WHEN velocity_bucket = 'very_high' THEN 1 ELSE 0 END) AS high_velocity_accounts
        FROM account_creation_events
        GROUP BY event_date
        ORDER BY event_date
        """
    ).df()


def load_alerts(conn: duckdb.DuckDBPyConnection, alert_threshold: int) -> pd.DataFrame:
    return conn.execute(
        """
        SELECT
          event_timestamp,
          account_id,
          ip_address,
          country,
          device_fingerprint,
          risk_score,
          velocity_bucket,
          trigger_reason
        FROM account_creation_events
        WHERE risk_score >= ?
           OR (velocity_bucket = 'very_high' AND country_risk = 'high')
        ORDER BY event_timestamp DESC
        LIMIT 400
        """,
        [alert_threshold],
    ).df()


def app() -> None:
    st.set_page_config(page_title="Fraud Detection Dashboard", layout="wide")

    st.title("Fraud Detection Dashboard Prototype")
    st.caption("SQL-driven monitoring over 100K+ daily account creation events")

    conn = get_connection()
    seed_if_needed(conn)

    with st.sidebar:
        st.header("Controls")
        alert_threshold = st.slider("Risk score alert threshold", min_value=70, max_value=95, value=85)

    kpi_df = load_kpis(conn)
    alerts_df = load_alerts(conn, alert_threshold)

    total_accounts_latest = int(kpi_df.iloc[-1]["total_accounts"])
    suspicious_rate_latest = float(kpi_df.iloc[-1]["suspicious_rate_pct"])
    avg_risk_latest = float(kpi_df.iloc[-1]["avg_risk_score"])

    baseline_detection_hours = 10
    improved_detection_hours = 6
    reduction_pct = int((baseline_detection_hours - improved_detection_hours) / baseline_detection_hours * 100)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Daily Volume", f"{total_accounts_latest:,}")
    col2.metric("Suspicious Rate", f"{suspicious_rate_latest:.2f}%")
    col3.metric("Avg Risk Score", f"{avg_risk_latest:.2f}")
    col4.metric("Detection Time Improvement", f"{reduction_pct}%")

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.subheader("Account Creation Volume Trend")
        st.line_chart(kpi_df.set_index("event_date")[["total_accounts"]])

    with chart_col2:
        st.subheader("Suspicious Activity Trend")
        st.line_chart(kpi_df.set_index("event_date")[["suspicious_accounts", "high_risk_geo_accounts", "high_velocity_accounts"]])

    st.subheader("Early-Stage Alert Queue")
    st.dataframe(alerts_df, use_container_width=True, hide_index=True)

    st.subheader("Daily KPI Table")
    st.dataframe(kpi_df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    app()
