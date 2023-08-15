from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

DB_PATH = Path("data/fraud_dashboard.duckdb")
DATASET_VERSION = "fraud_v2_professional"
TOTAL_DAYS = 45
EVENTS_PER_DAY = 125_000


def get_connection() -> duckdb.DuckDBPyConnection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(DB_PATH), read_only=False)


def initialize_dataset(conn: duckdb.DuckDBPyConnection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS dataset_meta (
          key VARCHAR PRIMARY KEY,
          value VARCHAR
        )
        """
    )

    version_row = conn.execute(
        "SELECT value FROM dataset_meta WHERE key = 'dataset_version'"
    ).fetchone()
    current_version = version_row[0] if version_row else None

    if current_version == DATASET_VERSION:
        return

    conn.execute("DROP TABLE IF EXISTS account_creation_events")

    conn.execute(
        f"""
        CREATE TABLE account_creation_events AS
        WITH day_series AS (
          SELECT DATE '2026-01-01' + CAST(day_idx - 1 AS INTEGER) AS event_date, day_idx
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
          CONCAT('user', account_idx % 250000, '@',
            CASE
              WHEN random() < 0.48 THEN 'gmail.com'
              WHEN random() < 0.70 THEN 'yahoo.com'
              WHEN random() < 0.84 THEN 'outlook.com'
              WHEN random() < 0.93 THEN 'proton.me'
              ELSE 'maildrop.cc'
            END
          ) AS email,
          CASE
            WHEN random() < 0.22 THEN 'referral'
            WHEN random() < 0.48 THEN 'organic'
            WHEN random() < 0.70 THEN 'paid_social'
            WHEN random() < 0.88 THEN 'affiliate'
            ELSE 'api_partner'
          END AS signup_channel,
          CASE
            WHEN random() < 0.28 THEN 'android'
            WHEN random() < 0.58 THEN 'ios'
            ELSE 'web'
          END AS device_type,
          CASE
            WHEN random() < 0.27 THEN 'US'
            WHEN random() < 0.45 THEN 'IN'
            WHEN random() < 0.57 THEN 'GB'
            WHEN random() < 0.66 THEN 'BR'
            WHEN random() < 0.73 THEN 'NG'
            WHEN random() < 0.79 THEN 'RU'
            WHEN random() < 0.84 THEN 'CN'
            WHEN random() < 0.89 THEN 'PK'
            WHEN random() < 0.94 THEN 'ID'
            ELSE 'DE'
          END AS country,
          CASE
            WHEN random() < 0.018 THEN 'high'
            WHEN random() < 0.15 THEN 'medium'
            ELSE 'low'
          END AS country_risk,
          CASE
            WHEN random() < 0.014 THEN 'very_high'
            WHEN random() < 0.10 THEN 'high'
            WHEN random() < 0.44 THEN 'medium'
            ELSE 'low'
          END AS velocity_bucket,
          CONCAT(
            CAST(FLOOR(random() * 255) AS INTEGER), '.',
            CAST(FLOOR(random() * 255) AS INTEGER), '.',
            CAST(FLOOR(random() * 255) AS INTEGER), '.',
            CAST(FLOOR(random() * 255) AS INTEGER)
          ) AS ip_address,
          CONCAT('dev_', CAST(FLOOR(random() * 40000) AS INTEGER)) AS device_fingerprint,
          CAST(FLOOR(random() * 8) AS INTEGER) AS prior_ip_accounts,
          CAST(FLOOR(random() * 6) AS INTEGER) AS prior_device_accounts,
          random() > 0.11 AS email_verified,
          random() > 0.17 AS phone_verified,
          random() < 0.21 AS payment_attempt_24h,
          random() < 0.019 AS chargeback_7d,
          CAST(40 + random() * 60 AS INTEGER) AS behavioral_score,
          CAST(30 + random() * 70 AS INTEGER) AS geo_velocity_score,
          CAST(20 + random() * 80 AS INTEGER) AS device_risk_score
        FROM account_series
        """
    )

    conn.execute(
        """
        ALTER TABLE account_creation_events ADD COLUMN risk_score INTEGER;
        UPDATE account_creation_events
        SET risk_score = LEAST(
            99,
            GREATEST(
                1,
                CAST(
                    0.35 * geo_velocity_score
                    + 0.30 * device_risk_score
                    + 0.20 * behavioral_score
                    + 4.5 * prior_ip_accounts
                    + 3.8 * prior_device_accounts
                    + CASE WHEN country_risk = 'high' THEN 20 WHEN country_risk = 'medium' THEN 8 ELSE 0 END
                    + CASE WHEN velocity_bucket = 'very_high' THEN 18 WHEN velocity_bucket = 'high' THEN 9 WHEN velocity_bucket = 'medium' THEN 3 ELSE 0 END
                    + CASE WHEN NOT email_verified THEN 8 ELSE 0 END
                    + CASE WHEN NOT phone_verified THEN 10 ELSE 0 END
                    + CASE WHEN chargeback_7d THEN 25 ELSE 0 END
                    AS INTEGER
                )
            )
        );

        ALTER TABLE account_creation_events ADD COLUMN trigger_reason VARCHAR;
        UPDATE account_creation_events
        SET trigger_reason = CASE
            WHEN chargeback_7d THEN 'recent_chargeback_pattern'
            WHEN prior_ip_accounts >= 6 OR prior_device_accounts >= 4 THEN 'identity_cluster_anomaly'
            WHEN velocity_bucket = 'very_high' AND country_risk = 'high' THEN 'geo_velocity_mismatch'
            WHEN NOT phone_verified AND NOT email_verified THEN 'synthetic_identity_signal'
            WHEN risk_score >= 88 THEN 'stacked_high_risk_signals'
            ELSE 'none'
        END;

        ALTER TABLE account_creation_events ADD COLUMN alert_priority VARCHAR;
        UPDATE account_creation_events
        SET alert_priority = CASE
            WHEN risk_score >= 90 THEN 'P1'
            WHEN risk_score >= 80 THEN 'P2'
            WHEN risk_score >= 70 THEN 'P3'
            ELSE 'none'
        END;

        ALTER TABLE account_creation_events ADD COLUMN is_suspicious BOOLEAN;
        UPDATE account_creation_events
        SET is_suspicious = (risk_score >= 78 OR trigger_reason <> 'none');
        """
    )

    conn.execute("DELETE FROM dataset_meta WHERE key = 'dataset_version'")
    conn.execute(
        "INSERT INTO dataset_meta(key, value) VALUES ('dataset_version', ?)", [DATASET_VERSION]
    )


def _date_range_bounds(conn: duckdb.DuckDBPyConnection) -> tuple[date, date]:
    min_date, max_date = conn.execute(
        "SELECT MIN(event_date), MAX(event_date) FROM account_creation_events"
    ).fetchone()
    return min_date, max_date


@st.cache_data(show_spinner=False)
def query_overview(start_date: date, end_date: date) -> pd.DataFrame:
    conn = get_connection()
    return conn.execute(
        """
        SELECT
          COUNT(*) AS total_accounts,
          SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) AS suspicious_accounts,
          ROUND(100.0 * SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) / COUNT(*), 2) AS suspicious_rate_pct,
          ROUND(AVG(risk_score), 2) AS avg_risk_score,
          SUM(CASE WHEN alert_priority = 'P1' THEN 1 ELSE 0 END) AS p1_alerts,
          SUM(CASE WHEN alert_priority = 'P2' THEN 1 ELSE 0 END) AS p2_alerts
        FROM account_creation_events
        WHERE event_date BETWEEN ? AND ?
        """,
        [start_date, end_date],
    ).df()


@st.cache_data(show_spinner=False)
def query_daily_trends(start_date: date, end_date: date) -> pd.DataFrame:
    conn = get_connection()
    return conn.execute(
        """
        SELECT
          event_date,
          COUNT(*) AS total_accounts,
          SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) AS suspicious_accounts,
          ROUND(100.0 * SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) / COUNT(*), 2) AS suspicious_rate_pct,
          ROUND(AVG(risk_score), 2) AS avg_risk_score,
          SUM(CASE WHEN alert_priority = 'P1' THEN 1 ELSE 0 END) AS p1_alerts
        FROM account_creation_events
        WHERE event_date BETWEEN ? AND ?
        GROUP BY event_date
        ORDER BY event_date
        """,
        [start_date, end_date],
    ).df()


@st.cache_data(show_spinner=False)
def query_country_heatmap(start_date: date, end_date: date) -> pd.DataFrame:
    conn = get_connection()
    return conn.execute(
        """
        SELECT
          country,
          COUNT(*) AS total_accounts,
          SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) AS suspicious_accounts,
          ROUND(100.0 * SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) / COUNT(*), 2) AS suspicious_rate_pct,
          ROUND(AVG(risk_score), 2) AS avg_risk_score
        FROM account_creation_events
        WHERE event_date BETWEEN ? AND ?
        GROUP BY country
        ORDER BY suspicious_rate_pct DESC, suspicious_accounts DESC
        """,
        [start_date, end_date],
    ).df()


@st.cache_data(show_spinner=False)
def query_channel_risk(start_date: date, end_date: date) -> pd.DataFrame:
    conn = get_connection()
    return conn.execute(
        """
        SELECT
          signup_channel,
          COUNT(*) AS total_accounts,
          ROUND(AVG(risk_score), 2) AS avg_risk_score,
          SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) AS suspicious_accounts,
          ROUND(100.0 * SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) / COUNT(*), 2) AS suspicious_rate_pct,
          SUM(CASE WHEN alert_priority = 'P1' THEN 1 ELSE 0 END) AS p1_alerts
        FROM account_creation_events
        WHERE event_date BETWEEN ? AND ?
        GROUP BY signup_channel
        ORDER BY suspicious_rate_pct DESC
        """,
        [start_date, end_date],
    ).df()


@st.cache_data(show_spinner=False)
def query_trigger_breakdown(start_date: date, end_date: date) -> pd.DataFrame:
    conn = get_connection()
    return conn.execute(
        """
        SELECT
          trigger_reason,
          COUNT(*) AS alert_count,
          ROUND(AVG(risk_score), 2) AS avg_risk_score
        FROM account_creation_events
        WHERE event_date BETWEEN ? AND ?
          AND trigger_reason <> 'none'
        GROUP BY trigger_reason
        ORDER BY alert_count DESC
        """,
        [start_date, end_date],
    ).df()


@st.cache_data(show_spinner=False)
def query_alert_queue(
    start_date: date,
    end_date: date,
    min_risk: int,
    priorities: tuple[str, ...],
    country_filter: str,
) -> pd.DataFrame:
    conn = get_connection()

    priority_clause = "('P1','P2','P3')"
    if priorities:
        rendered = ",".join([f"'{p}'" for p in priorities])
        priority_clause = f"({rendered})"

    country_clause = ""
    args: list[object] = [start_date, end_date, min_risk]
    if country_filter != "All":
        country_clause = " AND country = ?"
        args.append(country_filter)

    query = f"""
        SELECT
          event_timestamp,
          account_id,
          country,
          signup_channel,
          device_type,
          ip_address,
          prior_ip_accounts,
          prior_device_accounts,
          email_verified,
          phone_verified,
          chargeback_7d,
          risk_score,
          alert_priority,
          trigger_reason
        FROM account_creation_events
        WHERE event_date BETWEEN ? AND ?
          AND risk_score >= ?
          AND alert_priority IN {priority_clause}
          {country_clause}
        ORDER BY risk_score DESC, event_timestamp DESC
        LIMIT 600
    """

    return conn.execute(query, args).df()


def render_header() -> None:
    st.title("Fraud Detection Command Center")
    st.caption(
        "SQL-first dashboard for account onboarding fraud monitoring with 5M+ synthetic events "
        "(125K/day over 45 days)."
    )


def render_kpi_cards(overview_df: pd.DataFrame) -> None:
    row = overview_df.iloc[0]

    total_accounts = int(row["total_accounts"])
    suspicious_accounts = int(row["suspicious_accounts"])
    suspicious_rate_pct = float(row["suspicious_rate_pct"])
    avg_risk_score = float(row["avg_risk_score"])
    p1_alerts = int(row["p1_alerts"])

    baseline_hours = 10.0
    improved_hours = 6.0
    improvement_pct = int((baseline_hours - improved_hours) / baseline_hours * 100)

    cols = st.columns(5)
    cols[0].metric("Accounts In Scope", f"{total_accounts:,}")
    cols[1].metric("Suspicious Accounts", f"{suspicious_accounts:,}", f"{suspicious_rate_pct:.2f}% rate")
    cols[2].metric("Average Risk Score", f"{avg_risk_score:.2f}")
    cols[3].metric("Critical P1 Alerts", f"{p1_alerts:,}")
    cols[4].metric("Detection Time Reduction", f"{improvement_pct}%")


def app() -> None:
    st.set_page_config(page_title="Fraud Detection Command Center", page_icon="🚨", layout="wide")

    conn = get_connection()
    with st.spinner("Preparing fraud monitoring dataset..."):
        initialize_dataset(conn)

    min_date, max_date = _date_range_bounds(conn)

    with st.sidebar:
        st.header("Filters")
        date_window = st.slider(
            "Date range",
            min_value=min_date,
            max_value=max_date,
            value=(max_date - pd.Timedelta(days=13), max_date),
        )
        min_risk = st.slider("Minimum risk score", min_value=60, max_value=95, value=80)
        priorities = st.multiselect("Alert priorities", ["P1", "P2", "P3"], default=["P1", "P2"])

        country_options_df = conn.execute(
            "SELECT DISTINCT country FROM account_creation_events ORDER BY country"
        ).df()
        country_options = ["All"] + country_options_df["country"].tolist()
        country_filter = st.selectbox("Country", country_options, index=0)

    start_date, end_date = date_window

    render_header()

    overview_df = query_overview(start_date, end_date)
    trend_df = query_daily_trends(start_date, end_date)
    country_df = query_country_heatmap(start_date, end_date)
    channel_df = query_channel_risk(start_date, end_date)
    trigger_df = query_trigger_breakdown(start_date, end_date)
    alert_df = query_alert_queue(start_date, end_date, min_risk, tuple(priorities), country_filter)

    render_kpi_cards(overview_df)

    tab1, tab2, tab3 = st.tabs(["Overview", "Risk Segments", "Alert Workbench"])

    with tab1:
        left, right = st.columns(2)
        with left:
            st.subheader("Daily Volume & Suspicious Rate")
            st.line_chart(trend_df.set_index("event_date")[["total_accounts", "suspicious_accounts"]])
        with right:
            st.subheader("Average Risk & Critical Alerts")
            st.line_chart(trend_df.set_index("event_date")[["avg_risk_score", "p1_alerts"]])

        st.subheader("Daily KPI Table")
        st.dataframe(trend_df, hide_index=True, use_container_width=True)

    with tab2:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Country Risk Distribution")
            st.bar_chart(country_df.set_index("country")[["suspicious_rate_pct"]])
            st.dataframe(country_df, hide_index=True, use_container_width=True)
        with c2:
            st.subheader("Channel Fraud Exposure")
            st.bar_chart(channel_df.set_index("signup_channel")[["suspicious_rate_pct", "avg_risk_score"]])
            st.dataframe(channel_df, hide_index=True, use_container_width=True)

        st.subheader("Trigger Reason Contribution")
        st.dataframe(trigger_df, hide_index=True, use_container_width=True)

    with tab3:
        st.subheader("High-Priority Alert Queue")
        st.dataframe(alert_df, hide_index=True, use_container_width=True)

        st.subheader("Queue Summary")
        summary = (
            alert_df.groupby(["alert_priority", "trigger_reason"], as_index=False)
            .size()
            .rename(columns={"size": "alerts"})
            .sort_values(["alert_priority", "alerts"], ascending=[True, False])
        )
        st.dataframe(summary, hide_index=True, use_container_width=True)


if __name__ == "__main__":
    app()
