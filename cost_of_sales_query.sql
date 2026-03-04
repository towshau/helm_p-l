-- Cost of Sales (Cost of Goods Sold): direct costs only.
-- Sum debits in COS categories; exclude recharge rows (allocations) so we see actual spend only.
-- Use in Retool with dateRangePicker1; add gym filter below if needed.

SELECT COALESCE(SUM(debit), 0) AS cost_of_sales
FROM public.fin_pandl
WHERE date >= {{ dateRangePicker1.value.start }}::date
  AND date <= {{ dateRangePicker1.value.end }}::date
  AND (
    category ILIKE 'Cost of Sales - Gym Other'
    OR category ILIKE 'Gym Other'
    OR category ILIKE 'Gym Other - %'
    OR category IN ('Merchant Fee', 'Stripe Fees', 'Stripe Fees (no GST)')
  )
  AND (recharge_to_gym IS NULL)
  AND (category NOT ILIKE '%Recharge%' AND COALESCE(description, '') NOT ILIKE '%Recharge%');

-- Optional: add gym filter (case-insensitive) for COS by location:
--   AND (
--     {{ !gymLocationFilter.value || gymLocationFilter.value === '' }}
--     OR LOWER(gym) = LOWER({{ gymLocationFilter.value }})
--   );

-- Supplementary revenue: sum of credits in same categories (Gym Other, etc.), same date range, excluding recharges.
SELECT COALESCE(SUM(credit), 0) AS supplementary_revenue
FROM public.fin_pandl
WHERE date >= {{ dateRangePicker1.value.start }}::date
  AND date <= {{ dateRangePicker1.value.end }}::date
  AND (
    category ILIKE 'Cost of Sales - Gym Other'
    OR category ILIKE 'Gym Other'
    OR category ILIKE 'Gym Other - %'
    OR category IN ('Merchant Fee', 'Stripe Fees', 'Stripe Fees (no GST)')
  )
  AND (recharge_to_gym IS NULL)
  AND (category NOT ILIKE '%Recharge%' AND COALESCE(description, '') NOT ILIKE '%Recharge%');
