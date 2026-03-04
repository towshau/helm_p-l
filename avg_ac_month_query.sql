-- Monthly average active clients: one row per month in the date range.
-- For each month, avg_active_clients = average of daily distinct-member counts over days in that month that fall within the range.
-- Same member/journey/status rules as avg_active_clients_query.sql. Use with dateRangePicker1.
-- Retool query name: avg_ac_month (or avgAcMonth).

WITH params AS (
  SELECT
    {{ dateRangePicker1.value.start }}::date AS range_start,
    {{ dateRangePicker1.value.end }}::date AS range_end
),
months AS (
  SELECT date_trunc('month', d)::date AS month
  FROM params p,
       generate_series(
         date_trunc('month', p.range_start)::date,
         date_trunc('month', p.range_end)::date,
         '1 month'::interval
       ) AS d
),
month_days AS (
  SELECT
    m.month,
    (d)::date AS day
  FROM months m
  CROSS JOIN params p
  CROSS JOIN LATERAL generate_series(
    GREATEST(m.month, p.range_start),
    LEAST((m.month + interval '1 month' - interval '1 day')::date, p.range_end),
    '1 day'::interval
  ) AS d
),
daily_counts AS (
  SELECT
    md.month,
    md.day,
    COUNT(DISTINCT mm.member_id) AS active_count
  FROM month_days md
  LEFT JOIN public.member_memberships mm
    ON mm.start_date <= md.day
    AND mm.end_date >= md.day
    AND (mm.journey_stage IS NULL OR mm.journey_stage != 'no_sale')
    AND (mm.status IS NULL OR LOWER(TRIM(mm.status)) != 'f&f')
  GROUP BY md.month, md.day
)
SELECT
  dc.month,
  ROUND(AVG(dc.active_count)::numeric, 2) AS avg_active_clients
FROM daily_counts dc
GROUP BY dc.month
ORDER BY dc.month;
