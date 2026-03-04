-- Total operating revenue: Gym New Sales + Gym Renewal + Gym Membership + Gym Corporate Account only.
-- (Supplementary / other revenue is separate and includes Gym Other, Gym Upgrade, etc.)

SELECT COALESCE(SUM(credit), 0) AS total_revenue
FROM public.fin_pandl
WHERE date >= {{ dateRangePicker1.value.start }}::date
  AND date <= {{ dateRangePicker1.value.end }}::date
  AND category IN ('Gym New Sales', 'Gym Renewal', 'Gym Membership', 'Gym Corporate Account')
  AND (recharge_to_gym IS NULL)
  AND (category NOT ILIKE '%Recharge%' AND COALESCE(description, '') NOT ILIKE '%Recharge%');

-- Optional gym filter (case-insensitive):
--   AND (
--     {{ !gymLocationFilter.value || gymLocationFilter.value === '' }}
--     OR LOWER(gym) = LOWER({{ gymLocationFilter.value }})
--   );
