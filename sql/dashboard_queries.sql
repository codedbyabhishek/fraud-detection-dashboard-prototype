-- Daily KPI aggregation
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
ORDER BY event_date;

-- Early-stage alert candidates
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
WHERE risk_score >= 85
   OR (velocity_bucket = 'very_high' AND country_risk = 'high')
ORDER BY event_timestamp DESC
LIMIT 250;
