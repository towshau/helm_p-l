-- Monthly avg active clients + monthly FTE + FTE per client. One row per month in the date range.
-- Retool query name: monthly_fte.
-- avg_active_clients = same as avg_ac_month (avg daily distinct members in that month within range).
-- monthly_fte = (pr_hours / weeks_in_month) / 38 = weekly FTE, then * 4.25 to express as "monthly actual FTE" (weeks per month).
-- fte_per_client = avg_active_clients / monthly_fte (clients per FTE; null when monthly_fte = 0).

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
),
monthly_ac AS (
  SELECT
    month,
    ROUND(AVG(active_count)::numeric, 2) AS avg_active_clients
  FROM daily_counts
  GROUP BY month
),
-- Per month: pr_hours = sum of payroll units in that month (within range); weeks_in_range = days in that month within range / 7 (one value per month, not for the whole range).
monthly_payroll AS (
  SELECT
    md.month,
    COALESCE(SUM(ph.units), 0) AS pr_hours,
    COUNT(*)::numeric / 7.0 AS weeks_in_range
  FROM month_days md
  LEFT JOIN public.fin_payroll_hrs ph ON ph.date = md.day
  GROUP BY md.month
)
SELECT
  m.month,
  ac.avg_active_clients,
  CASE
    WHEN mp.weeks_in_range > 0 THEN ROUND((mp.pr_hours / (38.0 * mp.weeks_in_range) * 4.25)::numeric, 4)
    ELSE NULL
  END AS monthly_fte,
  CASE
    WHEN mp.weeks_in_range > 0 AND (mp.pr_hours / (38.0 * mp.weeks_in_range)) > 0
    THEN ROUND((ac.avg_active_clients / (mp.pr_hours / (38.0 * mp.weeks_in_range) * 4.25))::numeric, 4)
    ELSE NULL
  END AS fte_per_client
FROM months m
JOIN monthly_ac ac ON ac.month = m.month
JOIN monthly_payroll mp ON mp.month = m.month
ORDER BY m.month;
