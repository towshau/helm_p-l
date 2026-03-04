# Line Charts (Time-Series) in Retool – Plan

## Goal

Show your dashboard metrics as **line graphs** over time (e.g. by month) in Retool using **Plotly** (Chart component with line type). Metrics include: cost of sales, payroll, ad spend, cash taken (Gym New Sales), new sale count, total contract value, other/ancillary revenue.

---

## How to get points for a line

For **flow** metrics (revenue, spend, counts), each point on the line should be the **total for that period** (e.g. sum for January, sum for February), not an “end position” or closing balance. So:

- **Use monthly sums** (or weekly if you prefer): one row per month with the metric value.
- **No need for a separate “snapshot” table** unless you want to pre-store and lock history. You can get the same result by querying `fin_pandl` / `member_memberships` with a **GROUP BY month** and the same filters you use today.

---

## Two approaches

### Option A – Query time series directly (recommended to start)

Run one or more SQL queries that return **one row per month** (and optionally per gym), with one column per metric or one row per metric.

**Example: monthly cost of sales and other revenue from `fin_pandl`**

```sql
SELECT
  date_trunc('month', date)::date AS month,
  SUM(CASE WHEN <COS category conditions> AND (recharge_to_gym IS NULL) AND (category NOT ILIKE '%Recharge%' AND COALESCE(description, '') NOT ILIKE '%Recharge%') THEN debit ELSE 0 END) AS cost_of_sales,
  SUM(CASE WHEN <same conditions> THEN credit ELSE 0 END) AS other_revenue
FROM public.fin_pandl
WHERE date >= {{ dateRangePicker1.value.start }}::date
  AND date <= {{ dateRangePicker1.value.end }}::date
GROUP BY date_trunc('month', date)
ORDER BY month;
```

You’d add similar logic for payroll, ad spend, cash taken (from `fin_pandl`), and run separate queries (or a single wide query) for new sale count and total contract value from `member_memberships`. Each query returns `(month, metric1, metric2, ...)`.

**Pros:** No new tables, always live from source.  
**Cons:** Several queries or one heavier query; date range is “last N months” or picker-driven.

### Option B – Monthly snapshot table

Create a table, e.g. `public.monthly_metrics`, with columns such as: `month` (date), `gym` (optional), `cost_of_sales`, `payroll`, `ad_spend`, `cash_taken`, `new_sale_count`, `total_contract_value`, `other_revenue`. Each month you (or a job) **append one row per month** with the summed values for that month.

**Pros:** One simple query for the chart; can store history and keep chart queries fast.  
**Cons:** You must refresh the table (manual run, cron, or Retool workflow); not live from source.

---

## Recommendation

- **Start with Option A:** one (or a few) SQL queries that return **monthly** totals for each metric over the chart’s date range. No snapshot table yet.
- **Add a snapshot table (Option B)** later if you need frozen history, faster charts, or fewer/lighter queries.

---

## Retool + Plotly line chart

1. **Data shape:** Your query should return an array of objects, e.g.  
   `[{ month: '2026-01', cost_of_sales: 1000, payroll: 5000 }, { month: '2026-02', ... }]`.
2. **Chart component:** Add a **Chart** component; set type to **Line** (or use custom Plotly config).
3. **Plotly-style data:** For multiple lines, Plotly often wants:
   - `data`: array of traces, each trace = `{ x: array of months, y: array of values, name: 'Cost of sales' }`.
   - Or a table with columns `month`, `cost_of_sales`, `payroll`, … and map each column to a trace.
4. **Transform in Retool:** In the Chart’s **Data** binding, reference your query result and (if needed) transform to Plotly format, e.g.:
   - `x`: `monthlyMetricsQuery.data.map(r => r.month)` (or format month as label).
   - One trace per metric: e.g. `{ x: months, y: monthlyMetricsQuery.data.map(r => r.cost_of_sales), name: 'Cost of sales' }`, and same for payroll, ad spend, etc.
5. **Date range:** Use the same `dateRangePicker1` as the rest of the dashboard so the chart shows only the selected period (e.g. last 12 months).

So: **no need to “take end position”**; use **monthly sums**. Option A = queries that GROUP BY month; Option B = optional snapshot table. In Retool, bind the Chart to the query result and map columns to Plotly `x` and one `y` (trace) per metric.

---

## Concrete steps (Option A)

1. **Define chart date range** – e.g. last 12 months from picker: `dateRangePicker1.value.start` / `dateRangePicker1.value.end`.
2. **Build “monthly metrics” query(es):**
   - One query for **fin_pandl** metrics: GROUP BY `date_trunc('month', date)`, with SUMs for cost of sales (debits, exclude recharges), other revenue (credits, exclude recharges), ad spend (debit − credit, exclude recharges), payroll (debit − credit for Wages/Super/Annual Leave). Same category and recharge rules as your existing queries.
   - One query for **member_memberships** metrics: GROUP BY month of `start_date`, with COUNT(DISTINCT (member_id, start_date)) for new sale count, and SUM(price_paid) (or your existing total contract value logic) per month.
3. **Combine if needed** – Either join the two result sets on `month` in SQL (e.g. with a months CTE) or in Retool (e.g. merge two query results on `month`).
4. **Add Chart component** – Line chart; data = result of monthly query (or merged result); x = month; one line per metric (cost of sales, payroll, ad spend, cash taken, new sale count, total contract value, other revenue). Use Plotly trace format as above.
5. **Optional:** Add gym filter so each line can be “bridge” vs “bligh” (e.g. two lines per metric) by including `gym` in the query and in the trace grouping.

---

## Summary

| Question | Answer |
|----------|--------|
| Snapshots per month? | Optional (Option B). You can start with live monthly sums (Option A). |
| End position or sum? | **Sum per month** for each metric (not end position). |
| Where to build the chart? | Retool Chart component with Plotly (line). |
| Data shape | Query returns `(month, metric1, metric2, ...)`; map to Plotly `x` + one trace per metric. |

If you want, next step can be a single “monthly metrics” SQL query that returns one row per month and columns for all the metrics you care about, ready to plug into the Chart.
