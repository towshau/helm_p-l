-- Average active clients: average number of distinct members active per day over the date range.
-- Use when you need a stable, comparable "typical headcount" that does not grow with range length.
-- Same member/journey/status rules as active_clients_query.sql (Option A).
--
-- For very long ranges (e.g. > 365 days), consider sampling days (e.g. one per week) to reduce
-- join size: change the days CTE to generate_series(..., '7 days'::interval) and document
-- that the result is an approximation.

WITH days AS (
  SELECT generate_series(
    {{ dateRangePicker1.value.start }}::date,
    {{ dateRangePicker1.value.end }}::date,
    '1 day'::interval
  )::date AS day
),
daily_counts AS (
  SELECT
    d.day,
    COUNT(DISTINCT mm.member_id) AS active_count
  FROM days d
  LEFT JOIN public.member_memberships mm
    ON mm.start_date <= d.day
    AND mm.end_date >= d.day
    AND (mm.journey_stage IS NULL OR mm.journey_stage != 'no_sale')
    AND (mm.status IS NULL OR LOWER(TRIM(mm.status)) != 'f&f')
    -- Optional gym filter: uncomment and add your Retool bindings for gymLocationFilter when needed.
  GROUP BY d.day
)
SELECT
  ROUND(AVG(active_count)::numeric, 2) AS avg_active_clients,
  MIN(active_count) AS min_active_clients,
  MAX(active_count) AS max_active_clients
FROM daily_counts;
