-- Overview KPI query (parameterized by date)
SELECT
  COUNT(*) AS total_accounts,
  SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) AS suspicious_accounts,
  ROUND(100.0 * SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) / COUNT(*), 2) AS suspicious_rate_pct,
  ROUND(AVG(risk_score), 2) AS avg_risk_score,
  SUM(CASE WHEN alert_priority = 'P1' THEN 1 ELSE 0 END) AS p1_alerts,
  SUM(CASE WHEN alert_priority = 'P2' THEN 1 ELSE 0 END) AS p2_alerts
FROM account_creation_events
WHERE event_date BETWEEN ? AND ?;

-- Daily trend query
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
ORDER BY event_date;

-- High-priority alert queue
SELECT
  event_timestamp,
  account_id,
  country,
  signup_channel,
  device_type,
  risk_score,
  alert_priority,
  trigger_reason
FROM account_creation_events
WHERE event_date BETWEEN ? AND ?
  AND risk_score >= ?
  AND alert_priority IN ('P1', 'P2', 'P3')
ORDER BY risk_score DESC, event_timestamp DESC
LIMIT 600;
