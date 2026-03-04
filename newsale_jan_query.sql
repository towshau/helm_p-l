-- New sales Jan 2026: one row per sale (member + start_date), memberships combined
--
-- How base_membership_value and price_paid are generated:
--   Per membership we take: COALESCE(member_newsale_metadata.value, view.price).
--   When picking which view row (multiple per membership), we prefer one that has
--   a non-null value so you get a number when newsale_metadata has no row for that line.
--   Sale-level values are the SUM of all memberships in that sale.
--
-- Inner: one row per membership (DISTINCT ON mm.id), preferring rows with non-blank price/base.
SELECT
  start_date,
  end_date,
  client_name,
  membership_selected,
  base_membership_value,
  price_paid
FROM (
  SELECT
    one.start_date,
    MAX(one.end_date) AS end_date,
    MAX(one.client_name) AS client_name,
    array_to_string(array_agg(DISTINCT one.membership_selected), '; ') AS membership_selected,
    SUM(COALESCE(one.base_membership_value::numeric, 0)) AS base_membership_value,
    SUM(COALESCE(one.price_paid::numeric, 0)) AS price_paid
  FROM (
    SELECT DISTINCT ON (mm.id)
           mm.member_id,
           mm.start_date,
           mm.end_date,
           COALESCE(mnm.membership_selected, v.membership_name) AS membership_selected,
           v.member_name AS client_name,
           COALESCE(mnm.base_membership_value, v.price) AS base_membership_value,
           COALESCE(mnm.price_paid, v.price) AS price_paid
    FROM public.member_memberships mm
    JOIN view_member_membership_full_details v ON v.member_membership_id = mm.id
    LEFT JOIN public.member_newsale_metadata mnm
      ON mnm.membership_type_id = mm.membership_type_id
      AND (mnm.cohort_start_date::date) = mm.start_date
      AND (mnm.member_id = mm.member_id OR (mnm.member_id IS NULL AND NOT EXISTS (
            SELECT 1 FROM public.member_newsale_metadata m2
            WHERE m2.membership_type_id = mm.membership_type_id
              AND (m2.cohort_start_date::date) = mm.start_date
              AND m2.member_id = mm.member_id
          )))
    WHERE mm.membership_stage = 'newsale'
      AND mm.start_date >= '2026-01-01'
      AND mm.start_date < '2026-02-01'
    ORDER BY mm.id,
             (mnm.id IS NOT NULL) DESC,
             (COALESCE(mnm.base_membership_value, v.price) IS NOT NULL) DESC
  ) AS one
  GROUP BY one.member_id, one.start_date
) AS by_sale
ORDER BY start_date DESC;
