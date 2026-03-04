# Average active client count

**Retool:** The query in this repo is intended to match the Retool resource name `avg_active_clients_query` (same as the file `avg_active_clients_query.sql`).

## What it is

**Average active clients** = average number of distinct members who had an active membership on each day over the selected date range. Same member/journey/status rules as the existing "Active clients" (overlap) query.

- **Stable across range length** – e.g. 3 months vs 12 months gives a comparable "typical headcount."
- **Use when** you need "true" or "typical" client count for the period, not "how many unique members ever touched the period."

The existing **Active clients** query (distinct members overlapping the period) is still useful for "reach" or "unique members in period"; use **Average active clients** when you need average load or headcount.

## Query

- **[../avg_active_clients_query.sql](../avg_active_clients_query.sql)** – returns `avg_active_clients`, `min_active_clients`, `max_active_clients` for the date range. Optional gym filter: in the `daily_counts` JOIN, add: `AND ({{ !gymLocationFilter.value || gymLocationFilter.value === '' }} OR LOWER(mm.gym) = LOWER({{ gymLocationFilter.value }}))` (adds 2 bind params).

## Retool wiring

1. Create a **SQL query** resource (e.g. `avgActiveClientsQuery`) and paste the contents of `avg_active_clients_query.sql`. Use the same `dateRangePicker1` (and `gymLocationFilter` if you uncomment the gym filter).
2. Trigger the query when the app loads and when `dateRangePicker1` (and gym filter) change.
3. Add a **KPI** or **Text** component and set its value to `{{ avgActiveClientsQuery.data[0].avg_active_clients }}` (or the first row’s column name as returned by your database, e.g. `avg_active_clients`). Optionally show `min_active_clients` and `max_active_clients` for context.
4. Label the KPI e.g. "Average active clients" and keep the existing "Active clients" KPI as "Distinct active clients in period" if you use both.

## Long date ranges

For very long ranges (e.g. > 365 days), the query joins one row per day; if it becomes slow, use a sampled version: in the `days` CTE, change the series step to `'7 days'::interval` (or `'1 month'::interval`) and note in the UI that the result is an approximation. See the comment at the top of `avg_active_clients_query.sql`.
