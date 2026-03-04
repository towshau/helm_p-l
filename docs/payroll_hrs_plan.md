# Payroll hours: Excel consolidation and cumulative query

## Goal

1. **Consolidate** the payroll Excel sheet into a simple row format: **name(s), date(s), pay item type, pay item, units**.
2. **Store** that data in a new table `fin_payroll_hrs` as the source of truth for payroll hours.
3. **Query** cumulative payroll hours over a selected date range (driven by the same date selectors used elsewhere, e.g. `dateRangePicker1`).

---

## 1. Date and range

Keep it simple: use the **date** column from the export as-is. The cumulative query filters by that column with **inclusive** start and end: `date >= start AND date <= end` (same as your other dashboard queries).

---

## 2. Recommended approach: Python script first, then table

**Recommendation:** Use a **Python script** to:

1. Read the Excel file (e.g. `openpyxl` or `pandas`).
2. Normalize into rows with columns: **name** (or names if multiple), **date**, **pay_item_type**, **pay_item**, **units**.
3. Output either:
   - **CSV** for loading via `COPY` or a DB import, or  
   - **Direct inserts** into the database (e.g. Supabase/Postgres client).

Then create the table once and run the script whenever you have a new or updated Excel export.

**Why Python:** Excel layout is often irregular (merged cells, multiple headers, several sheets). A script gives full control over mapping columns and handling duplicates or blanks. Alternatives (e.g. Retool “Import from Excel” or manual copy/paste) are possible but less repeatable if the Excel format changes.

---

## 3. New table: `fin_payroll_hrs`

Create a table to hold one row per payroll-hours line (one name, one date, one pay item, units).

**Suggested columns:**

| Column          | Type         | Notes                                                |
|-----------------|--------------|------------------------------------------------------|
| `id`            | serial / uuid| Primary key (optional; can use identity).             |
| `name`          | text         | Person name (or split into first/last if you prefer). |
| `date`          | date         | Date from the export (filtered by this in the query). |
| `pay_item_type` | text         | Category of pay item.                                |
| `pay_item`      | text         | Specific pay item name/code.                         |
| `units`         | numeric      | Hours (or quantity) for that line.                   |
| `created_at`    | timestamptz  | Optional; when the row was imported.                |

Optional: add **gym** or **source_file** if you need to filter by location or track which export the row came from.

---

## 4. Consolidation script (outline)

- **Input:** Path to the Excel file (or folder of files).
- **Logic:**  
  - Open workbook; loop sheets/rows as needed.  
  - Map Excel columns to `name`, `date`, `pay_item_type`, `pay_item`, `units` (and any extras you add).  
  - Normalize dates and numbers; skip empty or header rows.  
  - Deduplicate if the same line can appear multiple times (optional).  
- **Output:**  
  - Insert into `fin_payroll_hrs` (e.g. via `psycopg2` or Supabase), or  
  - Write CSV and load with `COPY fin_payroll_hrs (...) FROM STDIN WITH CSV HEADER`.

If you share a sample of the Excel (structure/headers and 1–2 rows), the script can be tailored to it.

---

## 5. Cumulative payroll hours query

Once data is in `fin_payroll_hrs`, a query for **cumulative payroll hours** in the selected range. Filter on the **date** column with **inclusive** start and end (same as the rest of the dashboard).

- **Filter:** `date >= {{ dateRangePicker1.value.start }}::date AND date <= {{ dateRangePicker1.value.end }}::date`
- **Aggregate:** `SUM(units) AS total_payroll_hours` (and optionally `COUNT(*)` or breakdown by `pay_item_type` / `name`).

Example (single total):

```sql
SELECT COALESCE(SUM(units), 0) AS total_payroll_hours
FROM public.fin_payroll_hrs
WHERE date >= {{ dateRangePicker1.value.start }}::date
  AND date <= {{ dateRangePicker1.value.end }}::date;
```

Optional: add filters (e.g. by `name`, `pay_item_type`, or gym) to match the rest of your dashboard.

---

## 6. Steps summary

| Step | Action |
|------|--------|
| 1 | Create table `fin_payroll_hrs` with columns above (and any extras). |
| 2 | Write Python script to read Excel/CSV → normalize to name, date, pay_item_type, pay_item, units → insert (or CSV). |
| 3 | Run script for existing export; confirm row counts and sample rows. |
| 4 | Add SQL query for cumulative hours: filter on date column, inclusive start/end; wire into Retool with `dateRangePicker1`. |

When you have a sample of the Excel layout (sheet names, header row, and 1–2 data rows), the script can be drafted to match it and the table can be adjusted if needed.
