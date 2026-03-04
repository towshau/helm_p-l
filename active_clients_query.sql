-- Active clients: 1 per member, exclude journey_stage = 'no_sale', exclude status = 'f&f'.
--
-- Option A – Active *during* the period (membership overlaps the date range).
--   Use when you want "how many distinct members had an active membership at some point in this period".
--
-- Option B – Started *in* the period (start_date in range).
--   Use when you want "how many distinct members started a membership in this period" (simpler, one field).

-- Option A: Active during period (overlap)
SELECT COUNT(DISTINCT member_id) AS active_clients
FROM public.member_memberships
WHERE (journey_stage IS NULL OR journey_stage != 'no_sale')
  AND (status IS NULL OR LOWER(TRIM(status)) != 'f&f')
  AND start_date <= {{ dateRangePicker1.value.end }}::date
  AND end_date >= {{ dateRangePicker1.value.start }}::date;

-- Option B: Started in period (start_date only)
-- SELECT COUNT(DISTINCT member_id) AS active_clients
-- FROM public.member_memberships
-- WHERE (journey_stage IS NULL OR journey_stage != 'no_sale')
--   AND (status IS NULL OR LOWER(TRIM(status)) != 'f&f')
--   AND start_date >= {{ dateRangePicker1.value.start }}::date
--   AND start_date <= {{ dateRangePicker1.value.end }}::date;

-- Optional gym filter (case-insensitive):
--   AND (
--     {{ !gymLocationFilter.value || gymLocationFilter.value === '' }}
--     OR LOWER(gym) = LOWER({{ gymLocationFilter.value }})
--   );
