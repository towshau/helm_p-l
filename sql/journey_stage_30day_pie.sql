-- 30-day rolling dataset: memberships by journey stage (for pie chart with %).
-- Uses end_date in the window [today - 30 days, today]. Excludes null journey_stage and 'no_sale'.
-- Use in Retool with Supabase; for "today" you can use CURRENT_DATE or {{ moment().format('YYYY-MM-DD') }}.

-- Detail query: one row per membership (member name + journey_stage). Use this if your pie chart
-- aggregates in Retool or you need member names for tooltips/drill-down.
-- Member name comes from public.member_database (id = member_id).
SELECT
  mm.id AS membership_id,
  mm.member_id,
  COALESCE(md.member_name, '') AS member_name,
  mm.journey_stage,
  mm.end_date::date AS end_date
FROM public.member_memberships mm
LEFT JOIN public.member_database md ON md.id = mm.member_id
WHERE (mm.end_date::date >= (CURRENT_DATE - INTERVAL '30 days'))
  AND (mm.end_date::date <= CURRENT_DATE)
  AND mm.journey_stage IS NOT NULL
  AND TRIM(mm.journey_stage) <> ''
  AND LOWER(TRIM(mm.journey_stage)) <> 'no_sale'
  AND LOWER(TRIM(mm.journey_stage)) <> 'no sale'
ORDER BY mm.end_date DESC, mm.id;

-- Optional: pre-aggregated by journey_stage (count + percentage). Use this as the direct
-- data source for a Retool pie chart so you don’t need to aggregate in the UI.
-- Uncomment and run this instead if you only need slices and percentages.
/*
WITH base AS (
  SELECT
    mm.id,
    mm.journey_stage
  FROM public.member_memberships mm
  WHERE (mm.end_date::date >= (CURRENT_DATE - INTERVAL '30 days'))
    AND (mm.end_date::date <= CURRENT_DATE)
    AND mm.journey_stage IS NOT NULL
    AND TRIM(mm.journey_stage) <> ''
    AND LOWER(TRIM(mm.journey_stage)) NOT IN ('no_sale', 'no sale')
),
totals AS (
  SELECT COUNT(*)::numeric AS total FROM base
)
SELECT
  b.journey_stage,
  COUNT(*) AS count,
  ROUND(100.0 * COUNT(*) / NULLIF(t.total, 0), 2) AS percentage
FROM base b
CROSS JOIN totals t
GROUP BY b.journey_stage, t.total
ORDER BY count DESC;
*/
