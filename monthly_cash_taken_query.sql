-- Monthly cash taken (Gym New Sales): one row per month in the date range.
-- cash_taken = sum of credit from fin_pandl where category = 'Gym New Sales'.
-- Same date and gym filters as the single-row cash_taken query. Use with dateRangePicker1 and gymLocationFilter.
-- Retool query name: monthlyCashTakenQuery.

WITH months AS (
  SELECT date_trunc('month', d)::date AS month
  FROM generate_series(
    {{ dateRangePicker1.value.start }}::date,
    {{ dateRangePicker1.value.end }}::date,
    '1 month'::interval
  ) AS d
),
cash_taken_by_month AS (
  SELECT
    date_trunc('month', "date")::date AS month,
    COALESCE(SUM(credit), 0) AS cash_taken
  FROM public."fin_pandl"
  WHERE category = 'Gym New Sales'
    AND (
      {{ !dateRangePicker1.value?.start }}
      OR "date" >= {{ dateRangePicker1.value.start }}::date
    )
    AND (
      {{ !dateRangePicker1.value?.end }}
      OR "date" <= {{ dateRangePicker1.value.end }}::date
    )
    AND (
      COALESCE({{ gymLocationFilter.value }}, '') = ''
      OR gym = {{ gymLocationFilter.value }}
    )
  GROUP BY date_trunc('month', "date")
)
SELECT
  m.month,
  COALESCE(c.cash_taken, 0) AS cash_taken
FROM months m
LEFT JOIN cash_taken_by_month c ON c.month = m.month
ORDER BY m.month;
