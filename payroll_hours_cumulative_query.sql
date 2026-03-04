-- Cumulative payroll hours and FTE for the selected date range.
-- pr_hours = sum of units where date is in range (inclusive).
-- weeks_in_range = (end - start + 1) days / 7 (fractional weeks).
-- fte = full-time equivalent = pr_hours / (38 * weeks_in_range); 38 = full-time hours per week.
-- Use with dateRangePicker1 in Retool.

SELECT
  COALESCE(SUM(units), 0) AS pr_hours,
  (({{ dateRangePicker1.value.end }}::date - {{ dateRangePicker1.value.start }}::date + 1) / 7.0) AS weeks_in_range,
  CASE
    WHEN (({{ dateRangePicker1.value.end }}::date - {{ dateRangePicker1.value.start }}::date + 1) / 7.0) > 0
    THEN COALESCE(SUM(units), 0) / (38.0 * (({{ dateRangePicker1.value.end }}::date - {{ dateRangePicker1.value.start }}::date + 1) / 7.0))
    ELSE NULL
  END AS fte
FROM public.fin_payroll_hrs
WHERE date >= {{ dateRangePicker1.value.start }}::date
  AND date <= {{ dateRangePicker1.value.end }}::date;
